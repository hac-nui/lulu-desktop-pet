from pathlib import Path
import random
import unittest
import tempfile

from lulu_pet.action_director import ActionDirector
from lulu_pet.companion import Action


ASSETS=Path(__file__).resolve().parents[1]/"assets/lulu"


class ActionDirectorTests(unittest.TestCase):
    def test_weighted_choices_are_reproducible_and_avoid_recent_actions(self):
        a=ActionDirector(ASSETS,rng=random.Random(42))
        b=ActionDirector(ASSETS,rng=random.Random(42))
        seen=[]
        for index in range(30):
            now=index*35
            action=a.choose("idle",now)
            self.assertEqual(action,b.choose("idle",now))
            self.assertNotIn(action,seen[-2:])
            seen.append(action)
            a.remember(action,now)
            b.remember(action,now)
        self.assertTrue({Action.BAG,Action.HAT,Action.WAVE,Action.HIGHFIVE} <= set(seen))

    def test_post_game_context_selects_calm_followups_and_then_expires(self):
        director=ActionDirector(ASSETS,rng=random.Random(2))
        director.context("post-fetch",100)
        self.assertIn(director.choose("idle",110),{Action.BAG,Action.HAT,Action.WORK_BREATHE})
        self.assertEqual(director.context_at(200),"idle")

    def test_work_pool_never_invites_a_game(self):
        director=ActionDirector(ASSETS,rng=random.Random(5))
        for index in range(30):
            action=director.choose("work",index*75)
            self.assertIn(action,{Action.WORK_BREATHE,Action.WORK_NAP,Action.WORK_STRETCH})
            director.remember(action,index*75)

    def test_invalid_config_falls_back_to_local_defaults(self):
        director=ActionDirector(ASSETS,rng=random.Random(1))
        director.pools={"idle":{"feed":100,"wave":-1}}
        self.assertIn(director.choose("idle",1),{Action.BAG,Action.HAT,Action.WAVE,Action.HIGHFIVE})
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"behavior.json").write_text("[]",encoding="utf-8")
            director=ActionDirector(root)
            self.assertIn(director.choose("idle",1),{Action.BAG,Action.HAT,Action.WAVE,Action.HIGHFIVE})

    def test_story_and_work_tiers_are_slower_than_micro_habits(self):
        from lulu_pet.interaction_frequency import FREQUENCIES
        for name, frequency in FREQUENCIES.items():
            with self.subTest(name=name):
                self.assertGreater(frequency.story, frequency.habit)
                self.assertGreaterEqual(frequency.work, frequency.habit)
