"""目标差异、恢复、时间、真实表现进阶及旧计划迁移的回归测试。"""
from copy import deepcopy
from dataclasses import asdict
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from coach.domain import Profile, make_plan, validate_plan, local_today
from coach.exercises import available, CATALOG
from coach.programming import session_blueprint, estimate_specs
from coach.training import draft, validate_ai_plan, start, mutate
from coach.journey import create_program, upgrade_program, adjust_session
from coach.storage import Store

TODAY = date(2026, 10, 19)


def recorded(eid="chair_squat", target=8, actual=8, rir=3, weight=0, days_ago=1, fatigue=5):
    return {"status": "completed", "completed_on": (TODAY-timedelta(days=days_ago)).isoformat(),
            "started_at": 1, "fatigue": fatigue, "pain": False, "session_type": "strength",
            "items": [{"exercise_id": eid, "sets": [{"status": "done", "target": target, "actual": actual, "rir": rir, "weight": weight}]}]}


class ProgrammingV5Tests(unittest.TestCase):
    def test_goal_changes_frequency_volume_and_cardio(self):
        plans = {goal: make_plan(Profile(goal=goal, equipment="健身房"), today=TODAY) for goal in ["减脂", "增肌", "维持"]}
        fat, muscle, keep = [plans[g]["weekly_summary"] for g in ["减脂", "增肌", "维持"]]
        self.assertEqual([fat["strength_sessions"], muscle["strength_sessions"], keep["strength_sessions"]], [2, 3, 2])
        self.assertGreater(fat["cardio_minutes"], keep["cardio_minutes"])
        self.assertGreater(keep["cardio_minutes"], muscle["cardio_minutes"])
        self.assertGreater(sum(muscle["pattern_sets"].values()), sum(fat["pattern_sets"].values()))
        signatures = [tuple((s["kind"], tuple((x["exercise_id"],x["sets"],x["target"],x["rest"]) for x in s["planned_specs"])) for s in plan["sessions"]) for plan in plans.values()]
        self.assertEqual(len(set(signatures)), 3)

    def test_every_calendar_goal_experience_equipment_and_budget(self):
        for count in range(1, 7):
            for days in combinations(range(7), count):
                for goal in ["减脂", "增肌", "维持", "不确定"]:
                    for experience in ["新手", "有经验"]:
                        for equipment in ["徒手", "哑铃", "健身房"]:
                            for minutes in [15, 30, 60]:
                                p = Profile(days=list(days), goal=goal, experience=experience, equipment=equipment, minutes=minutes)
                                plan = validate_plan(make_plan(p, today=TODAY), p)
                                self.assertEqual(plan["weekly_minutes"], count * minutes)
                                for session in plan["sessions"]:
                                    self.assertLessEqual(estimate_specs(session["planned_specs"]), minutes)
                                    self.assertTrue(all(x["exercise_id"] in available(equipment) for x in session["planned_specs"]))
                                strength = [s for s in plan["sessions"] if s["kind"] == "通用·力量"]
                                for a, b in combinations(strength, 2):
                                    if a["focus"] == b["focus"] or "full" in (a["focus"], b["focus"]):
                                        gap = abs(a["day_index"] - b["day_index"])
                                        self.assertGreaterEqual(min(gap, 7-gap), 2)

    def test_experienced_split_and_novice_full_body(self):
        p = Profile(goal="增肌", equipment="健身房", experience="有经验", days=[0,1,3,4], minutes=60)
        plan = make_plan(p, today=TODAY)
        self.assertEqual([s["focus"] for s in plan["sessions"]], ["upper", "lower", "upper", "lower"])
        self.assertEqual(plan["weekly_summary"]["strength_sessions"], 4)
        for s in plan["sessions"]:
            patterns = {CATALOG[x["exercise_id"]]["pattern"] for x in s["planned_specs"]}
            self.assertTrue({"推", "拉"} <= patterns if s["focus"] == "upper" else {"蹲", "髋伸"} <= patterns)
        p.experience = "新手"
        new = make_plan(p, today=TODAY)
        self.assertTrue(all(s["focus"] == "full" for s in new["sessions"]))
        self.assertLessEqual(new["weekly_summary"]["strength_sessions"], 3)

    def test_recent_training_prevents_same_part_and_sunday_wrap(self):
        p = Profile(goal="增肌", days=[0,2,4])
        logs = [{"day": "2026-10-18", "type": "strength", "focus": "full", "fatigue": 5}]
        plan = make_plan(p, logs, today=TODAY)
        self.assertEqual(plan["sessions"][0]["kind"], "通用·轻松有氧")
        self.assertIn("过近", plan["sessions"][0]["recovery_note"])

    def test_two_comparable_completed_records_with_rir_progress(self):
        p = Profile()
        s = {"kind": "通用·力量", "minutes": 40}
        rows = [recorded(days_ago=1), recorded(days_ago=4)]
        spec = session_blueprint(p, s, rows, TODAY)["specs"][0]
        self.assertEqual(spec["target"], 9)
        self.assertEqual(spec["sets"], 2)
        rows[0]["items"][0]["sets"][0]["rir"] = None
        self.assertEqual(session_blueprint(p, s, rows, TODAY)["specs"][0]["target"], 8)

    def test_shortfall_and_failure_deload_not_increase(self):
        for row in [recorded(actual=6), recorded(rir=0), recorded(fatigue=8)]:
            spec = session_blueprint(Profile(), {"kind": "通用·力量", "minutes": 40}, [row], TODAY)["specs"][0]
            self.assertEqual(spec["sets"], 1)
            self.assertEqual(spec["target"], 8)

    def test_load_changes_and_unfilled_weight_do_not_trigger_progress(self):
        p = Profile(equipment="哑铃")
        session = {"kind": "通用·力量", "minutes": 60}
        for weights in [(0,0), (5,10)]:
            rows = [recorded("db_squat", weight=weights[0]), recorded("db_squat", weight=weights[1],days_ago=4)]
            self.assertEqual(session_blueprint(p, session, rows, TODAY)["specs"][0]["target"], 8)
        rows = [recorded("db_squat", weight=5), recorded("db_squat", weight=5,days_ago=4)]
        self.assertEqual(session_blueprint(p, session, rows, TODAY)["specs"][0]["target"], 9)

    def test_cardio_progress_requires_two_complete_comfortable_sessions(self):
        p = Profile(goal="减脂",minutes=60)
        s = {"kind": "通用·轻松有氧", "minutes": 60}
        rows = [recorded("walk",target=1200,actual=1200),recorded("walk",target=1200,actual=1200,days_ago=4)]
        for w in rows: w["session_type"] = "cardio"
        self.assertEqual(session_blueprint(p,s,rows,TODAY)["cardio_minutes"],25)
        rows[0]["fatigue"]=8
        self.assertEqual(session_blueprint(p,s,rows,TODAY)["cardio_minutes"],20)

    def test_ai_cannot_flatten_or_delete_goal_cardio(self):
        p = Profile(goal="减脂",equipment="健身房")
        base = draft(p,{"id":"x","kind":"通用·力量","minutes":40})
        result = {"items": [{"exercise_id": i["exercise_id"], "sets": len(i["sets"]), "target": i["sets"][0]["target"], "rest": i["sets"][0]["rest"]} for i in base["items"]]}
        self.assertEqual(validate_ai_plan(result,base)["cardio_minutes"],base["cardio_minutes"])
        for mutation in ["drop", "rest", "volume", "pattern", "cardio"]:
            bad=deepcopy(result)
            if mutation=="drop":bad["items"].pop()
            if mutation=="rest":bad["items"][0]["rest"]=60
            if mutation=="volume":bad["items"][0]["sets"]+=1
            if mutation=="pattern":bad["items"][0]["exercise_id"]="curl"
            if mutation=="cardio":bad["items"][-1]["target"]+=60
            with self.assertRaises(ValueError):validate_ai_plan(bad,base)

    def test_home_does_not_turn_cardio_into_strength(self):
        p=Profile(goal="减脂",equipment="健身房",days=[0,1,2])
        plan=create_program(p,[],TODAY)
        # 连续日期中间为有氧，仅改变器材不改变课型。
        middle=adjust_session(plan,p,"home",today=TODAY+timedelta(days=1))
        self.assertEqual(middle["sessions"][1]["kind"],"通用·轻松有氧")
        self.assertEqual([x["exercise_id"] for x in middle["sessions"][1]["planned_specs"]],["walk"])

    def test_start_rechecks_actual_recovery_after_plan_was_created(self):
        with TemporaryDirectory() as folder:
            store=Store(Path(folder)/"t.db")
            p=Profile(days=[local_today().weekday()])
            plan=create_program(p,[])
            base=draft(p,plan["sessions"][0]);base["source_revision"]=plan["revision"]
            store.save_profile("u",asdict(p));store.save_workspace("u",{"program":plan})
            store.save_log("u",{"day":(local_today()-timedelta(days=1)).isoformat(),"weight":70,
                                "minutes":30,"fatigue":5,"pain":False,"type":"strength","focus":"full"})
            with self.assertRaisesRegex(ValueError,"恢复日"):
                start(store,"u",base,p)
            self.assertEqual(store.workouts("u"),[])

    def test_migration_once_preserves_actual_records_and_waits_for_active(self):
        with TemporaryDirectory() as folder:
            store=Store(Path(folder)/"test.db")
            p=Profile(days=[local_today().weekday()])
            plan=create_program(p,[])
            base=draft(p,plan["sessions"][0]);base["source_revision"]=plan["revision"]
            store.save_profile("u",asdict(p))
            store.save_workspace("u",{"onboarded":True,"program":plan})
            w=start(store,"u",base,p)
            ws=store.workspace("u");ws["program"].pop("engine_version");store.save_workspace("u",ws)
            self.assertFalse(upgrade_program(store,"u",p))
            mutate(store,"u",w["id"],w["version"],"finish",minutes=0,fatigue=3)
            actual=store.workouts("u")
            self.assertTrue(upgrade_program(store,"u",p))
            self.assertFalse(upgrade_program(store,"u",p))
            self.assertEqual(store.workouts("u"),actual)
            self.assertEqual(len(store.reports("u")),1)


if __name__ == "__main__":
    unittest.main()
