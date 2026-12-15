"""乒乓球模块：计划规则、内容完整性、比分/计时/打卡与页面交互。"""
import os
import tempfile
import unittest
from dataclasses import asdict
from datetime import date
from pathlib import Path
from unittest.mock import patch

from coach.domain import Profile
from coach.pingpong import (EQUIPMENT, GLOSSARY, KNOWLEDGE, LEVELS, MINUTE_CHOICES, READY_MADE, SOURCES,
                            TECHNIQUES, completed_sets, drill_timeline, focus_winrates, match_result,
                            match_stats, parse_games, phase_at, practice_heatmap, practice_stats,
                            technique_totals, video_search, weekly_plan)
from coach.storage import Store


class PlanRules(unittest.TestCase):
    def test_blocks_fill_the_budget_exactly(self):
        for level in LEVELS:
            for days in range(1, 6):
                for minutes in MINUTE_CHOICES:
                    plan = weekly_plan(level, days, minutes)
                    self.assertEqual(len(plan["sessions"]), days)
                    for session in plan["sessions"]:
                        self.assertEqual(sum(b["minutes"] for b in session["blocks"]), minutes,
                                         (level, days, minutes, session["title"]))

    def test_sessions_rotate_focus(self):
        plan = weekly_plan("初级", 5, 60)
        titles = [s["title"] for s in plan["sessions"]]
        self.assertEqual(len(set(titles)), len(titles))
        self.assertEqual(plan["total_minutes"], 300)

    def test_short_session_keeps_all_blocks(self):
        names = [b["name"] for b in weekly_plan("入门", 1, 30)["sessions"][0]["blocks"]]
        self.assertEqual(names, ["热身与挥拍", "多球练习", "对练 / 组合", "专项体能", "放松"])

    def test_invalid_inputs_rejected(self):
        for level, days, minutes in [("高手", 2, 60), ("入门", 0, 60), ("入门", 7, 60), ("入门", 2, 50)]:
            with self.assertRaises(ValueError):
                weekly_plan(level, days, minutes)


class Content(unittest.TestCase):
    def test_techniques_are_complete(self):
        self.assertEqual(len({t["id"] for t in TECHNIQUES}), len(TECHNIQUES))
        for item in TECHNIQUES:
            self.assertIn(item["level"], LEVELS)
            self.assertTrue(item["points"] and item["errors"] and item["drills"] and item["video"])
            self.assertTrue(video_search(item["video"]).startswith("https://search.bilibili.com/all?keyword="))

    def test_equipment_entries_are_complete(self):
        for group in EQUIPMENT:
            self.assertTrue(group["items"])
            for item in group["items"]:
                self.assertTrue(item["name"] and item["price"] and item["fit"] and item["note"])

    def test_equipment_is_split_into_three_categories(self):
        self.assertEqual([group["id"] for group in EQUIPMENT], ["blade", "rubber", "accessory"])
        self.assertEqual([group["group"] for group in EQUIPMENT], ["底板", "胶皮", "配件"])

    def test_blade_list_keeps_only_two_options(self):
        blade = next(group for group in EQUIPMENT if group.get("id") == "blade")
        self.assertEqual([item["name"] for item in blade["items"]], ["银河 U2", "Butterfly Vis / 樊 A / 本 A"])
        self.assertIn("90", blade["items"][0]["price"])
        self.assertIn("700", blade["items"][1]["price"])

    def test_rubber_order_sides_and_naming(self):
        rubber = next(group for group in EQUIPMENT if group.get("id") == "rubber")
        self.assertTrue(rubber.get("hint"))
        names = [item["name"] for item in rubber["items"]]
        self.assertTrue(names[0].startswith("Butterfly Dignics 09C"))
        self.assertIn("高水准粘性和弹性兼备", names[0])
        self.assertIn("旋转性能出色", next(n for n in names if "Tenergy 05 " in n))
        self.assertIn("速度性能出色", next(n for n in names if "Tenergy 64" in n))
        sides = {item["name"]: item["fit"] for item in rubber["items"]}
        self.assertEqual(sides["Nittaku Fastarc G1"], "正手")
        self.assertEqual(sides["Nittaku Fastarc S1"], "反手")
        self.assertEqual(sides["Xiom 蓝 V-DF / Tibhar 龙吟"], "反手")
        weighed = [item for item in rubber["items"] if "克" in item["note"]]
        self.assertGreaterEqual(len(weighed), 4)

    def test_no_ready_made_and_brand_naming(self):
        everything = " ".join(item["name"] for group in EQUIPMENT for item in group["items"])
        self.assertNotIn("成品拍", everything)
        self.assertNotIn("蝴蝶", everything)
        self.assertGreaterEqual(len(READY_MADE["reasons"]), 5)
        self.assertIn("底板", READY_MADE["alternative"])
        equipment = next(item for item in KNOWLEDGE if item["id"] == "equipment")
        for point in equipment["points"]:
            if "成品拍" in point:
                self.assertIn("不推荐", point)

    def test_glossary_and_sources(self):
        self.assertGreaterEqual(len(GLOSSARY), 10)
        self.assertTrue(all(term and meaning for term, meaning in GLOSSARY))
        for source in SOURCES:
            self.assertTrue(source["url"].startswith("http"))


class MatchRules(unittest.TestCase):
    def test_parse_scores(self):
        games = parse_games("11-8, 9-11，11-6、12:10")
        self.assertEqual(games, [{"me": 11, "opp": 8}, {"me": 9, "opp": 11},
                                 {"me": 11, "opp": 6}, {"me": 12, "opp": 10}])

    def test_parse_rejects_invalid_scores(self):
        for text in ["", "11-8 x", "11-10", "5-3", "31-2", "11"]:
            with self.assertRaises(ValueError):
                parse_games(text)

    def test_match_result_and_stats(self):
        result = match_result([{"me": 11, "opp": 8}, {"me": 9, "opp": 11}, {"me": 11, "opp": 6}])
        self.assertEqual(result, {"won_games": 2, "lost_games": 1, "won": True})
        stats = match_stats([{"won": True}, {"won": False}])
        self.assertEqual((stats["played"], stats["won"]), (2, 1))
        self.assertAlmostEqual(stats["win_rate"], 0.5)


class DrillTimer(unittest.TestCase):
    def test_timeline_alternates(self):
        timeline = drill_timeline(3, 30, 2, 45)
        self.assertEqual([p["kind"] for p in timeline["phases"]], ["work", "rest", "work", "rest", "work"])
        self.assertEqual(timeline["total_seconds"], 60 * 3 + 45 * 2)

    def test_zero_rest_and_helpers(self):
        timeline = drill_timeline(2, 10, 1, 0)
        self.assertEqual(timeline["total_seconds"], 20)
        self.assertEqual(phase_at(timeline, 15)["kind"], "work")
        self.assertIsNone(phase_at(timeline, 25))
        self.assertEqual(completed_sets(timeline, 25), 2)

    def test_invalid_timer_inputs(self):
        for args in [(0, 30, 3, 45), (4, 4, 3, 45), (4, 30, 11, 45), (4, 30, 3, 400)]:
            with self.assertRaises(ValueError):
                drill_timeline(*args)


class PracticeStats(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 10, 17)
        self.drills = [{"day": "2026-10-17", "technique": "fh_drive", "minutes": 30},
                       {"day": "2026-10-12", "technique": "bh_drive", "minutes": 20},
                       {"day": "2026-09-25", "technique": "push", "minutes": 15}]

    def test_week_window(self):
        stats = practice_stats(self.drills, self.today)
        self.assertEqual((stats["week_count"], stats["week_minutes"]), (2, 50))

    def test_stale_lists(self):
        stale = {item["id"] for item in practice_stats(self.drills, self.today)["stale"]}
        self.assertIn("fh_loop", stale)
        self.assertIn("push", stale)
        self.assertNotIn("fh_drive", stale)


class Aggregates(unittest.TestCase):
    def test_heatmap_counts(self):
        columns = practice_heatmap([{"day": "2026-10-17"}, {"day": "2026-10-17"}], 4, date(2026, 10, 17))
        flat = [cell for column in columns for cell in column if cell]
        today_cell = next(cell for cell in flat if cell["day"] == "2026-10-17")
        self.assertEqual(today_cell["count"], 2)
        self.assertIsNone(columns[-1][6])

    def test_technique_totals(self):
        totals = technique_totals([{"technique": "fh_drive", "minutes": 30, "sets": 4},
                                   {"technique": "fh_drive", "minutes": 20, "sets": 2},
                                   {"technique": "push", "minutes": 10, "sets": 1}])
        self.assertEqual(totals[0]["id"], "fh_drive")
        self.assertEqual(totals[0]["minutes"], 50)
        self.assertEqual(totals[0]["name"], "正手攻球")

    def test_focus_winrates_ignore_empty_focus(self):
        rows = focus_winrates([{"focus": "fh_drive", "won": True}, {"focus": "fh_drive", "won": False},
                               {"focus": "", "won": True}])
        self.assertEqual(rows[0]["played"], 2)
        self.assertAlmostEqual(rows[0]["rate"], 0.5)


class Storage(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="fitcoach-pp-")
        self.store = Store(Path(self.folder.name) / "p.db")
        self.store.save_profile("a", asdict(Profile(name="球友")))

    def tearDown(self):
        self.folder.cleanup()

    def test_match_roundtrip(self):
        row = self.store.save_match("a", {"opponent": "小王", "games": parse_games("11-8 9-11 11-6")})
        self.assertTrue(row["won"])
        self.assertEqual(self.store.matches("a")[0]["opponent"], "小王")
        self.store.delete_match("a", row["id"])
        self.assertEqual(self.store.matches("a"), [])

    def test_drill_validation_and_roundtrip(self):
        row = self.store.save_drill("a", {"technique": "fh_drive", "sets": 4, "minutes": 20, "balls": 30})
        self.assertEqual(self.store.drills("a")[0]["technique"], "fh_drive")
        self.store.delete_drill("a", row["id"])
        with self.assertRaises(ValueError):
            self.store.save_drill("a", {"technique": "nope", "sets": 4, "minutes": 20})
        with self.assertRaises(ValueError):
            self.store.save_drill("a", {"technique": "fh_drive", "sets": 0, "minutes": 20})

    def test_gear_roundtrip_and_validation(self):
        row = self.store.save_gear("a", {"blade": "银河 U2", "forehand": "Tenergy 05"})
        self.assertEqual(self.store.gear("a")[0]["blade"], "银河 U2")
        self.store.delete_gear("a", row["id"])
        self.assertEqual(self.store.gear("a"), [])
        with self.assertRaises(ValueError):
            self.store.save_gear("a", {"blade": " ", "forehand": "", "backhand": ""})
        with self.assertRaises(ValueError):
            self.store.save_gear("a", {"blade": "U2", "day": "2999-01-01"})


class PingpongPage(unittest.TestCase):
    def setUp(self):
        from coach.journey import create_program
        self.folder = tempfile.TemporaryDirectory(prefix="fitcoach-pp-page-")
        env = patch.dict(os.environ, {"FITCOACH_DB_PATH": str(Path(self.folder.name) / "p.db"),
                                      "FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.folder.cleanup)
        self.store = Store(Path(self.folder.name) / "p.db")
        p = Profile(name="球友", goal="维持", equipment="徒手", days=[0, 2], minutes=45)
        self.store.save_profile("t", asdict(p))
        self.store.save_workspace("t", {"onboarded": True, "program": create_program(p, [])})

    def _app(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=90)
        app.query_params["profile"] = "t"
        return app.run()

    def test_page_loads_with_tabs(self):
        app = self._app()
        app.switch_page("app_pages/pingpong.py").run()
        self.assertFalse(app.exception, app.exception)
        labels = [str(tab.label) for tab in app.tabs]
        for expected in ("知识科普", "技术教学", "器材", "训练", "比赛记录", "技术打卡", "术语速查"):
            self.assertIn(expected, labels)
        for expected in ("底板", "胶皮", "配件"):
            self.assertIn(expected, labels)
        self.assertNotIn("动作检测", labels)

    def test_save_and_clear_plan(self):
        app = self._app()
        app.switch_page("app_pages/pingpong.py").run()
        next(b for b in app.button if b.key == "pp_save_plan").click().run()
        self.assertFalse(app.exception, app.exception)
        self.assertEqual(self.store.workspace("t")["pingpong_plan"]["level"], "入门")
        next(b for b in app.button if b.key == "pp_clear_plan").click().run()
        self.assertNotIn("pingpong_plan", self.store.workspace("t"))

    def test_timer_start(self):
        app = self._app()
        app.switch_page("app_pages/pingpong.py").run()
        next(b for b in app.button if b.key == "pp_timer_start").click().run()
        self.assertFalse(app.exception, app.exception)
        self.assertIn("pp_timer", app.session_state)

    def test_match_form_saves(self):
        app = self._app()
        app.switch_page("app_pages/pingpong.py").run()
        app.text_input(key="pp_match_score").set_value("11-8 11-9")
        submit = [b for b in app.button if "保存比赛" in str(b.label)]
        self.assertTrue(submit)
        submit[0].click().run()
        self.assertFalse(app.exception, app.exception)
        self.assertEqual(len(self.store.matches("t")), 1)

    def test_gear_form_saves(self):
        app = self._app()
        app.switch_page("app_pages/pingpong.py").run()
        app.text_input(key="pp_gear_blade").set_value("银河 U2")
        submit = [b for b in app.button if "记录配置" in str(b.label)]
        self.assertTrue(submit)
        submit[0].click().run()
        self.assertFalse(app.exception, app.exception)
        self.assertEqual(self.store.gear("t")[0]["blade"], "银河 U2")


if __name__ == "__main__":
    unittest.main()
