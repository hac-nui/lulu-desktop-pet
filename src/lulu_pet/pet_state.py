from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum


class PetMood(str, Enum):
    IDLE = "idle"
    WAITING = "waiting"
    CRYING = "crying"
    ANGRY = "angry"
    CHASE = "chase"
    POKE = "poke"
    HAPPY = "happy"
    TALKING = "talking"
    THINKING = "thinking"
    FAILED = "failed"


@dataclass(frozen=True)
class PetState:
    mood: PetMood
    last_interaction_at: float
    last_chase_at: float | None = None
    chase_cooldown_seconds: float = 90.0
    chase_enabled: bool = True
    quiet_mode: bool = False
    paused: bool = False
    rest_until: float | None = None
    last_autonomous_action_at: float | None = None
    autonomous_cooldown_seconds: float = 45.0
    work_mode: bool = False

    @classmethod
    def new(cls, now: float) -> "PetState":
        return cls(mood=PetMood.IDLE, last_interaction_at=now)


def mood_for_inactivity(seconds: float) -> PetMood:
    if seconds >= 300.0:
        return PetMood.ANGRY
    if seconds >= 180.0:
        return PetMood.CRYING
    if seconds >= 60.0:
        return PetMood.WAITING
    return PetMood.IDLE


def advance_emotion(state: PetState, now: float) -> PetState:
    if state.paused:
        return state

    if state.rest_until is not None:
        if now < state.rest_until:
            return state
        state = replace(
            state,
            mood=PetMood.IDLE,
            last_interaction_at=now,
            rest_until=None,
        )

    if state.quiet_mode or state.work_mode:
        if state.mood == PetMood.IDLE:
            return state
        if state.mood in {
            PetMood.WAITING,
            PetMood.CRYING,
            PetMood.ANGRY,
            PetMood.HAPPY,
        }:
            return replace(state, mood=PetMood.IDLE)
        return state

    if state.mood in {
        PetMood.CHASE,
        PetMood.POKE,
        PetMood.TALKING,
        PetMood.THINKING,
        PetMood.FAILED,
    }:
        return state

    next_mood = mood_for_inactivity(now - state.last_interaction_at)
    if state.mood == next_mood:
        return state
    return replace(state, mood=next_mood)


def record_interaction(state: PetState, now: float) -> PetState:
    return replace(
        state,
        mood=PetMood.HAPPY,
        last_interaction_at=now,
        paused=False,
        rest_until=None,
    )


def set_chase_enabled(state: PetState, enabled: bool) -> PetState:
    next_mood = state.mood
    if not enabled and state.mood == PetMood.CHASE:
        next_mood = PetMood.ANGRY
    return replace(state, chase_enabled=enabled, mood=next_mood)


def set_quiet_mode(state: PetState, enabled: bool, now: float) -> PetState:
    next_mood = PetMood.IDLE if enabled else state.mood
    return replace(
        state,
        quiet_mode=enabled,
        mood=next_mood,
        last_interaction_at=now,
    )


def set_paused(state: PetState, paused: bool, now: float) -> PetState:
    if paused:
        return replace(state, paused=True)
    return replace(
        state,
        paused=False,
        mood=PetMood.HAPPY,
        last_interaction_at=now,
        rest_until=None,
    )


def is_resting(state: PetState, now: float) -> bool:
    return state.rest_until is not None and now < state.rest_until


def start_rest(state: PetState, now: float, duration_seconds: float) -> PetState:
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be positive")
    return replace(
        state,
        mood=PetMood.WAITING,
        last_interaction_at=now,
        rest_until=now + duration_seconds,
        paused=False,
    )


def should_start_autonomous_action(state: PetState, now: float) -> bool:
    if state.paused or state.quiet_mode or state.work_mode or is_resting(state, now):
        return False
    if state.mood != PetMood.IDLE:
        return False
    last_activity = state.last_interaction_at
    if state.last_autonomous_action_at is not None:
        last_activity = max(last_activity, state.last_autonomous_action_at)
    return now - last_activity >= state.autonomous_cooldown_seconds


def start_autonomous_action(state: PetState, now: float) -> PetState:
    if not should_start_autonomous_action(state, now):
        return state
    return replace(
        state,
        mood=PetMood.HAPPY,
        last_autonomous_action_at=now,
    )


def allows_chase(state: PetState, now: float) -> bool:
    return (state.chase_enabled and not state.quiet_mode and not state.work_mode
            and not state.paused and not is_resting(state, now))


def should_start_chase(state: PetState, now: float) -> bool:
    if state.mood != PetMood.ANGRY or not allows_chase(state, now):
        return False
    if state.last_chase_at is None:
        return True
    return now - state.last_chase_at >= state.chase_cooldown_seconds


def start_chase(state: PetState, now: float, *, manual: bool = False) -> PetState:
    if manual:
        if not allows_chase(state, now) or state.mood in {PetMood.CHASE, PetMood.POKE}:
            return state
        return replace(state, mood=PetMood.CHASE, last_interaction_at=now, last_chase_at=now)
    if not should_start_chase(state, now):
        return state
    return replace(state, mood=PetMood.CHASE, last_chase_at=now)


def start_poke(state: PetState) -> PetState:
    return replace(state, mood=PetMood.POKE)


def finish_poke(state: PetState, now: float) -> PetState:
    return replace(state, mood=PetMood.ANGRY, last_chase_at=now)
