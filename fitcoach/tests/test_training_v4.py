from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coach.domain import Profile
from coach.journey import create_program, next_session
from coach.storage import Store
from coach.training import active, active_seconds, adopt_draft, adjust_draft, draft, mutate, start


class TrainingV4Tests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / "t.db")
        self.profile = Profile(equipment="健身房", minutes=40)
        self.program = create_program(self.profile, [])
        session = next_session(self.program)
        session["kind"] = "通用·力量"
        self.base = draft(self.profile, session)
        self.base["source_revision"] = self.program["revision"]
        self.store.save_profile("u", asdict(self.profile))
        self.store.save_workspace("u", {"program": self.program, "training_draft": self.base})

    def test_preview_adoption_and_stale_rejection(self):
        updated = adjust_draft(self.base, minutes=20, equipment="徒手")
        self.assertEqual(self.store.workspace("u")["training_draft"], self.base)
        self.assertTrue(all("哑铃" not in i["name"] for i in updated["items"]))
        adopted = adopt_draft(self.store, "u", updated)
        self.assertEqual(adopted["equipment"], "徒手")
        self.assertEqual(next_session(self.store.workspace("u")["program"])["minutes"], 20)
        with self.assertRaises(ValueError):
            adopt_draft(self.store, "u", updated)
        w = start(self.store, "u", adopted, self.profile)
        self.assertEqual(w["budget"], 20)

    def test_warmup_pause_resume_and_elapsed(self):
        with patch("coach.training.time.time", return_value=100):
            w = start(self.store, "u", self.base, self.profile)
        i = w["items"][0]
        with self.assertRaises(ValueError):
            mutate(self.store, "u", w["id"], w["version"], "record", item_id=i["id"], set_id=i["sets"][0]["id"], actual=8)
        w = mutate(self.store, "u", w["id"], w["version"], "warmup")
        with patch("coach.training.time.time", return_value=120):
            w = mutate(self.store, "u", w["id"], w["version"], "pause")
        self.assertEqual(active(self.store, "u")["status"], "paused")
        with self.assertRaises(ValueError):
            mutate(self.store, "u", w["id"], w["version"], "record", item_id=i["id"], set_id=i["sets"][0]["id"], actual=8)
        with patch("coach.training.time.time", return_value=220):
            w = mutate(self.store, "u", w["id"], w["version"], "resume")
        with patch("coach.training.time.time", return_value=230):
            self.assertEqual(active_seconds(w), 30)

    def test_adjustments_cannot_rewrite_running_workout(self):
        updated = adjust_draft(self.base, minutes=20)
        w = start(self.store, "u", self.base, self.profile)
        with self.assertRaises(ValueError):
            adopt_draft(self.store, "u", updated)
        with self.assertRaises(ValueError):
            adjust_draft(w, minutes=20)
