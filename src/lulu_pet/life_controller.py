"""Coordinate reminder timing, presentation, and explicit user responses."""

from dataclasses import replace
from datetime import datetime
import logging
import time
import tkinter as tk

from lulu_pet.companion import IDLE_PERFORMANCES, Action, begin, postpone_habits, sleep, wake
from lulu_pet.companion_policy import CompanionPolicy
from lulu_pet.life_reminders import CALENDAR_KINDS, INTERVAL_KINDS, ReminderScheduler
from lulu_pet.pet_state import PetMood, record_interaction
from lulu_pet.rest_session import RestPhase
from lulu_pet.session_presence import SessionPresence

LOGGER = logging.getLogger(__name__)


class LifeReminderController:
    def __init__(self, owner, now, wall, presence=None, *, clock=None):
        self.owner = owner
        self._clock = clock if clock is not None else lambda: time.monotonic()
        self.model = ReminderScheduler(now, wall, owner.preferences.life_reminders, owner.preferences.reminder_state,
                                       rest_minutes=owner.work_buddy.break_minutes, rest_enabled=owner.state.work_mode)
        self.presence = presence or SessionPresence()
        self.prompt = self.panel = None
        self.preview = None
        self.offering = False
        self.offer_action = None
        self.prepare_seconds = 0
        self.has_cup = False
        self.water_reply = None
        self.water_replies = 0
        self.away = self.away_settled = False
        self.next_checkpoint = now + 60
        self.saved_revision = self.model.revision
        self.ui_failed = False
        self.manual_until = now
        self.confirmation = None
        self.requested_rest = False
        self.requested_away = False

    def panel_visible(self):
        return bool(self.panel and self.panel.window.winfo_exists() and self.panel.window.winfo_viewable())

    def sync_rest(self, now):
        owner = self.owner
        minutes = owner.work_buddy.break_minutes
        enabled = owner.state.work_mode and not owner.rest_pause_var.get()
        changed = minutes != self.model.rest_minutes or enabled != self.model.rest_enabled
        due = owner.work_buddy.next_break_at
        self.model.configure(self.model.options, now, rest_minutes=minutes, rest_enabled=enabled)
        if changed and enabled:
            self.model.align_rest_deadline(due)

    def tick(self, now, wall=None, local=None):
        owner = self.owner
        wall = time.time() if wall is None else wall
        local = datetime.now().astimezone() if local is None else local
        self.sync_rest(now)
        paused = CompanionPolicy.reminder_clock_paused(
            paused=owner.state.paused, quiet_mode=owner.state.quiet_mode,
            hidden=owner.hidden, away=self.away, session_available=self.presence.available(now))
        own_action = self.offering and (owner.companion.action == self.offer_action or
                                      owner.companion.action == Action.WAKE and owner.companion.wake_into == self.offer_action)
        idle = (owner.companion.action in IDLE_PERFORMANCES or owner.companion.action == Action.NONE
                or owner.companion.action == Action.SLEEP and owner.companion.sleep_until is None)
        game_active = getattr(owner, "game_busy", owner.fetch_game is not None)
        blocked = CompanionPolicy.reminder_presentation_blocked(
            interacting=owner.drag_offset is not None or game_active or owner.pet_toss is not None,
            settings_visible=owner._settings_visible(), panel_visible=self.panel_visible(),
            menu_open=owner.menu.winfo_ismapped(), rest_idle=owner.rest_session.phase == RestPhase.IDLE,
            returning=owner.return_target is not None, manual_waiting=now < self.manual_until,
            action_available=idle or own_action)
        issued = self.model.advance(now, wall, local, blocked=blocked, paused=paused, game_active=game_active)
        if paused or self.model.pending or self._preview_busy(now):
            self.close_preview()
        if self.model.rest_enabled:
            owner.work_buddy = replace(owner.work_buddy, next_break_at=self.model.next_due("rest"))
        if self.offering and not self.model.pending:
            self._resolve_offer(now, interrupted=paused or blocked)
        if issued:
            self._start_offer(issued, now)
        if self.offering and not paused and not blocked:
            if self.offer_action is None or (owner.companion.action == self.offer_action
                                             and now-owner.companion.started_at >= self.prepare_seconds):
                self._show_prompt(now)
        if self.away and not self.away_settled and owner.companion.action == Action.NONE:
            self.away_settled = True
            if owner.nest_enabled and owner.nest_position is not None:
                owner._begin_nest_rest(now, None)
            else:
                owner.companion = sleep(owner.companion, now)
        self.refresh_panel(now, wall, local)
        if self.model.revision != self.saved_revision or now >= self.next_checkpoint:
            self.persist(now)

    def persist(self, now):
        self.owner._persist_preferences()
        self.saved_revision = self.model.revision
        self.next_checkpoint = now + 60

    def _start_offer(self, kinds, now):
        owner = self.owner
        self.water_reply = None
        self.requested_rest = self.requested_away = False
        offers = {
            "water": (Action.WATER_OFFER, 1.2),
            "move": (Action.TOILET_OFFER, 3.0),
            "toilet": (Action.TOILET_OFFER, 3.0),
            "look_far": (Action.LOOK_FAR_OFFER, 1.2),
            "rest": (Action.REST_OFFER, 5.4),
        }
        self.offer_action, self.prepare_seconds = next((offer for kind, offer in offers.items() if kind in kinds), (None, 0))
        self.has_cup = self.offer_action in {Action.WATER_OFFER, Action.REST_OFFER}
        self.offering = True
        if self.offer_action is None:
            return
        owner._show_interaction(now, keep_life=True, paint=False)
        owner.state = replace(record_interaction(owner.state, now), mood=PetMood.IDLE)
        owner.happy_until = 0
        owner.companion = wake(owner.companion, now, self.offer_action) if owner.companion.action == Action.SLEEP else begin(owner.companion, self.offer_action, now)

    def _show_prompt(self, now):
        if not self.model.pending or self.ui_failed:
            return
        if now >= self.model.expires_at:
            self.model.presented(now)
            return
        try:
            options = self.model.options
            if self.prompt is not None and (self.prompt.standard != options.standard_window
                                             or self.prompt.display_size != options.display_size
                                             or self.prompt.display_position != options.display_position):
                self.prompt.close()
                self.prompt = None
            if self.prompt is None:
                from lulu_pet.reminder_window import ReminderWindow
                self.prompt = ReminderWindow(self.owner.root, self.respond, standard=options.standard_window,
                                             display_size=options.display_size,
                                             display_position=options.display_position,
                                             asset_root=self.owner.asset_root)
            self.prompt.show(self.model.pending, self.model.offer_token,
                             self.owner.region.display(self.owner.display_id).work, self.model.options.private_toilet,
                             no_snooze=tuple(kind for kind in self.model.pending if not self.model.snooze_available(kind)))
            self.model.presented(now)
        except (OSError, tk.TclError) as error:
            self.ui_failed = True
            LOGGER.warning("Reminder prompt unavailable: %s", error)

    def _finish_offer(self, now, interrupted=False, after=()):
        owner = self.owner
        if self.prompt:
            self.prompt.hide()
        if self.offering:
            if owner.companion.action == self.offer_action:
                if self.has_cup and not interrupted and now-owner.companion.started_at >= self.prepare_seconds:
                    if self.water_reply:
                        owner.companion = begin(owner.companion, self.water_reply, now, (Action.REST_CLOSE, *after))
                    else:
                        owner.companion = begin(owner.companion, Action.REST_CLOSE, now, after)
                else:
                    if owner.animator:
                        owner.animator.finish_ground(now)
                    owner.companion = begin(owner.companion, after[0] if after else Action.NONE, now, after[1:])
            elif owner.companion.action == Action.WAKE and owner.companion.wake_into == self.offer_action:
                owner.companion = replace(owner.companion, wake_into=Action.NONE)
            owner.state = replace(record_interaction(owner.state, now), mood=PetMood.IDLE)
            owner.companion = replace(postpone_habits(owner.companion, now), settled_for=owner.state.last_interaction_at)
        self.offering = False
        self.water_reply = None
        self.requested_rest = self.requested_away = False

    def _resolve_offer(self, now, interrupted=False):
        owner = self.owner
        rest = self.requested_rest and not interrupted
        away = self.requested_away and not rest and not interrupted
        cup_ready = (self.has_cup and owner.companion.action == self.offer_action
                     and now-owner.companion.started_at >= self.prepare_seconds)
        self._finish_offer(now, interrupted, after=(Action.WAVE,) if away else ())
        if away:
            self.away, self.away_settled = True, False
        if rest and owner.rest_session.phase == RestPhase.IDLE:
            rest_due = self.model.next_due("rest")
            owner._start_rest_now()
            if rest_due is not None:
                self.model.align_rest_deadline(rest_due)
                owner.work_buddy = replace(owner.work_buddy, next_break_at=rest_due)
            if cup_ready:
                owner.companion = begin(owner.companion, Action.REST_START, now)
                owner.rest_session.settle_after = 3.9

    def on_manual_interaction(self, now):
        self.close_preview()
        self.model.interrupt()
        self._finish_offer(now, interrupted=True)
        if self.owner.companion.action in {Action.WATER_THANKS, Action.WATER_SIP, Action.REST_CLOSE}:
            if self.owner.animator:
                self.owner.animator.finish_ground(now)
            self.owner.companion = begin(self.owner.companion, Action.NONE, now)
        self.away = self.away_settled = False
        self.manual_until = now + 2
        if self.model.paused:
            wall = self.model.last_wall + max(0, now-self.model.last_tick)
            self.model.advance(now, wall, datetime.now().astimezone(), blocked=True,
                               paused=self.owner.state.quiet_mode or self.owner.hidden or not self.presence.available(now))

    def respond(self, kind, response, token):
        now = self._clock()
        if not self.model.respond(kind, response, now, token):
            return False
        if response == "done" and kind == "water":
            self.water_replies += 1
            self.water_reply = Action.WATER_SIP if self.water_replies % 3 == 0 else Action.WATER_THANKS
        if response == "done":
            self.requested_rest |= kind in {"move", "rest"}
            self.requested_away |= kind == "toilet"
        if not self.model.pending:
            self._resolve_offer(now)
        else:
            self._show_prompt(now)
        self.persist(now)
        if response == "done" and kind == "water":
            self.owner._speech_event("water_done", now, token=token)
        return True

    def respond_all(self, response):
        token = self.model.offer_token
        for kind in self.model.pending:
            if response != "later" or self.model.snooze_available(kind):
                self.respond(kind, response, token)

    def manual_done(self, kind):
        now = self._clock()
        if self.model.mark_done(kind, now):
            if self.offering and not self.model.pending:
                self._finish_offer(now, after=(Action.NOD,))
            self.confirmation = kind, now + 5
            self.persist(now)
            self.refresh_panel(now)

    def set_mute(self, value):
        now, wall = self._clock(), time.time()
        if value == "today":
            self.model.mute_today(wall, datetime.now().astimezone())
        elif value in (30, 60):
            self.model.mute_until(wall+value*60)
        elif value is None:
            self.model.mute_until(None)
        else:
            raise ValueError("Unknown mute duration")
        self._finish_offer(now)
        self.tick(now, wall)

    def return_from_away(self):
        now = self._clock()
        self.owner._show_interaction(now)
        self.owner.companion = wake(self.owner.companion, now) if self.owner.companion.action == Action.SLEEP else begin(self.owner.companion, Action.WAVE, now)
        self.refresh_panel(now)

    def open_panel(self):
        now = self._clock()
        self.close_preview()
        self.model.interrupt()
        self._finish_offer(now)
        self.owner._open_settings("reminders")
        self.refresh_panel(now)

    def _preview_busy(self, now):
        owner = self.owner
        idle = owner.companion.action == Action.NONE or (owner.companion.action == Action.SLEEP and owner.companion.sleep_until is None)
        return (owner.drag_offset is not None or getattr(owner, "game_busy", owner.fetch_game is not None)
                or owner.pet_toss is not None
                or owner.rest_session.phase != RestPhase.IDLE or owner.return_target is not None
                or now < self.manual_until or not idle)

    def open_preview(self):
        now = self._clock()
        owner = self.owner
        refused = (self.away or self.model.pending or owner.state.paused or owner.state.quiet_mode
                   or owner.hidden or not self.presence.available(now) or self._preview_busy(now))
        if self.panel_visible():
            self.panel.preview_status.set("当前状态暂不适合预览" if refused else "")
        if refused:
            return False
        self.close_preview()
        from lulu_pet.reminder_preview import ReminderPreview
        options = self.panel.preview_options() if self.panel_visible() else self.model.options
        extras = tuple(kind for kind in ("look_far", "move", *CALENDAR_KINDS) if getattr(options, kind+"_enabled"))
        self.preview = ReminderPreview(owner.root, owner.region.display(owner.display_id).work,
                                       options.private_toilet, options.display_size,
                                       options.display_position, owner.asset_root, ("water", "toilet", "rest", *extras))
        return True

    def close_preview(self):
        if self.preview:
            self.preview.close()
            self.preview = None

    def apply_options(self, options, interval, minutes):
        now = self._clock()
        wall = self.model.last_wall + max(0, now-self.model.last_tick)
        self.model.advance(now, wall, datetime.now().astimezone(), blocked=True,
                           paused=self.owner.state.paused or self.owner.state.quiet_mode or self.owner.hidden
                           or self.away or not self.presence.available(now))
        self.model.configure(options, now)
        if (interval, minutes) != (self.owner.work_buddy.break_minutes, self.owner.rest_minutes):
            self.owner._apply_rest_settings(interval, minutes)
        self.sync_rest(now)
        self.persist(now)
        self.refresh_panel(now)

    def refresh_panel(self, now, wall=None, local=None):
        if not self.panel_visible():
            return
        wall = time.time() if wall is None else wall
        local = datetime.now().astimezone() if local is None else local
        remaining = {}
        frozen = (self.away or self.owner.state.quiet_mode or self.owner.state.paused or self.owner.hidden
                  or not self.presence.value or self.model.paused)
        for kind in INTERVAL_KINDS:
            seconds = self.model.remaining(kind, now)
            remaining[kind] = "关闭" if seconds is None else "稍后提醒" if seconds <= 0 else f"{int(seconds)//60:02d}:{int(seconds)%60:02d}"
            if seconds is not None and seconds > 0 and not frozen:
                due = datetime.fromtimestamp(wall+seconds).strftime("%H:%M")
                remaining[kind] += " · 约 " + due
            if seconds is not None and self.model.muted_until and self.model.muted_until > wall:
                remaining[kind] = "免打扰中"
            elif seconds is not None and not self.model.options.is_active(local):
                remaining[kind] = "时段外"
        for kind in CALENDAR_KINDS:
            remaining[kind] = self.model.calendar_remaining(kind, local)
        if self.away:
            status = "噜噜在等你回来"
        elif self.owner.state.quiet_mode or self.owner.state.paused or self.owner.hidden:
            status = "提醒已暂停"
        elif self.model.muted_until and self.model.muted_until > wall:
            status = "免打扰至 " + datetime.fromtimestamp(self.model.muted_until).strftime("%H:%M")
        elif not self.model.options.is_active(local):
            status = "当前不在提醒时段"
        elif not self.presence.value:
            status = "会话不可用，计时已暂停"
        elif self.owner._settings_visible():
            status = "设置已打开，计时继续，到期后暂缓展示"
        elif self._preview_busy(now) or self.owner.menu.winfo_ismapped():
            status = "等待当前互动结束，计时继续"
        else:
            status = "提醒已开启"
        if self.confirmation:
            kind, until = self.confirmation
            if now >= until:
                self.confirmation = None
            elif status in {"提醒已开启", "设置已打开，计时继续，到期后暂缓展示", "等待当前互动结束，计时继续"}:
                status = "已记录" + {"water": "喝水", "toilet": "起身休息", "rest": "工作休息",
                                   "look_far": "远眺", "move": "起来活动"}[kind]
        self.panel.update_status(status, remaining, self.away)
        settings = self.owner.settings_window
        if settings and settings.window.winfo_exists():
            if settings.mode_status.get() != status:
                settings.mode_status.set(status)
            settings.sync_live(self.model.options, self.owner.work_buddy.break_minutes, self.owner.rest_minutes,
                               self.owner.interaction_frequency, self.owner._current_modes(), self.owner.preferences.behavior)

    def close(self):
        self.close_preview()
        if self.prompt:
            self.prompt.close()
        if self.panel:
            self.panel.close()
