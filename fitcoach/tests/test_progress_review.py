"""趋势仅来自已保存的训练、确认完整的饮食日和实测体重。"""
from datetime import date
import unittest
from unittest.mock import patch

from coach.exercises import CATALOG
from coach.progress_review import progress_snapshot, local_progress_note, ai_progress_note


class ProgressReviewTests(unittest.TestCase):
    def test_four_week_windows_deduplicate_and_exclude_unconfirmed_food(self):
        exercise_id = next(key for key, exercise in CATALOG.items() if not exercise["timed"])
        logs = [
            {"day": "2026-10-17", "session_id": "w1", "minutes": 40},
            {"day": "2026-10-17", "session_id": "w1", "minutes": 40},
            {"day": "2026-10-10", "minutes": 25},
        ]
        workouts = [{"id": "w1", "status": "completed", "completed_on": "2026-10-17",
                     "items": [{"exercise_id": exercise_id,
                                "sets": [{"status": "checked"}, {"status": "pending"}]}]}]
        weights = [{"day": day, "weight": value} for day, value in [
            ("2026-10-06", 70.2), ("2026-10-08", 70.0), ("2026-10-10", 70.1),
            ("2026-10-14", 69.8), ("2026-10-16", 69.9), ("2026-10-18", 69.7)]]
        snapshot = progress_snapshot(logs, workouts, weights,
                                     [{"day": "2026-10-17"}, {"day": "2026-10-16"}],
                                     ["2026-10-17"], date(2026, 10, 18))
        self.assertEqual([week["sessions"] for week in snapshot["weeks"]], [0, 0, 1, 1])
        self.assertEqual(snapshot["totals"], {"sessions": 2, "minutes": 65,
                                               "strength_sets": 1, "complete_food_days": 1})
        self.assertTrue(snapshot["weight"]["ready"])
        self.assertIn("1次训练", local_progress_note(snapshot))

    def test_ai_receives_only_aggregates_and_rejects_incomplete_output(self):
        snapshot = progress_snapshot([], [], [], [], [], date(2026, 10, 18))
        with patch("coach.progress_review.structured_coach", return_value=(
            {"observation": "暂无训练记录。", "next_step": "完成并记录一次训练。", "caution": "无法判断趋势。"}, "成功")) as request:
            reply, _ = ai_progress_note(snapshot, "增肌")
        self.assertEqual(reply["observation"], "暂无训练记录。")
        context = request.call_args.args[1]
        self.assertEqual(set(context), {"goal", "weeks", "weight", "totals", "limits"})
        with patch("coach.progress_review.structured_coach", return_value=({"observation": "好"}, "成功")):
            self.assertIsNone(ai_progress_note(snapshot, "增肌")[0])
