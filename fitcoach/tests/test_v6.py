"""v6回归：硬器材约束、肌群/恢复、卡片批量、热量账本、新档案及AI真实入口。"""
from copy import deepcopy
from dataclasses import asdict
from datetime import date,timedelta
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
import unittest

from coach.domain import Profile,make_plan,validate_plan,local_today
from coach.programming import estimate_specs,session_blueprint
from coach.programming_v6 import FOCUS_GROUPS,profile_signature
from coach.catalog_v6 import filter_catalog,MUSCLES
from coach.exercises import CATALOG
from coach.journey import create_program,upgrade_program,adjust_session
from coach.training import draft,start,mutate,active,validate_ai_plan,facts
from coach.storage import Store
from coach.calories import energy_budget,label_energy,intake_row,day_summary,weight_trend,estimate_meal
from coach.training_stats import muscle_comparison
from coach.trainer_agent import plan_graph

ROOT=Path(__file__).resolve().parents[1]
TODAY=date(2026,10,19)


class ProgrammingTests(unittest.TestCase):
    def test_every_calendar_goal_environment_experience_and_budget(self):
        for count in range(1,7):
            for days in combinations(range(7),count):
                for goal in ("减脂","增肌","维持","不确定"):
                    for equipment in ("徒手","哑铃","健身房"):
                        allowed=filter_catalog(CATALOG,equipment,copy_values=False)
                        for experience in ("新手","有经验"):
                            for minutes in (15,40,60):
                                p=Profile(days=list(days),goal=goal,equipment=equipment,experience=experience,minutes=minutes)
                                plan=validate_plan(make_plan(p,today=TODAY),p)
                                self.assertEqual(plan["weekly_minutes"],count*minutes)
                                for s in plan["sessions"]:
                                    self.assertLessEqual(estimate_specs(s["planned_specs"]),minutes)
                                    self.assertTrue(all(x["exercise_id"] in allowed for x in s["planned_specs"]))
                                strength=[s for s in plan["sessions"] if s["kind"]=="通用·力量"]
                                for a,b in combinations(strength,2):
                                    if FOCUS_GROUPS[a["focus"]]&FOCUS_GROUPS[b["focus"]]:
                                        gap=abs(a["day_index"]-b["day_index"])
                                        self.assertGreaterEqual(min(gap,7-gap),2)

    def test_gym_bodyweight_and_dumbbell_are_different(self):
        first={eq:make_plan(Profile(goal="增肌",equipment=eq,minutes=60),today=TODAY)["sessions"][0] for eq in ("徒手","哑铃","健身房")}
        signatures={eq:tuple(x["exercise_id"] for x in s["planned_specs"]) for eq,s in first.items()}
        self.assertEqual(len(set(signatures.values())),3)
        self.assertIn("chest_press",signatures["健身房"])
        self.assertIn("db_floor_press",signatures["哑铃"])
        self.assertTrue(all(CATALOG[e]["equipment"]=="徒手" for e in signatures["徒手"]))

    def test_real_inventory_is_hard_constraint(self):
        p=Profile(goal="增肌",equipment="健身房",gym_resources=["腿举","高位下拉"],minutes=60)
        plan=make_plan(p,today=TODAY)
        for s in plan["sessions"]:
            for x in s["planned_specs"]:self.assertTrue(set(CATALOG[x["exercise_id"]]["requirements"])<=set(p.gym_resources))
        ids={x["exercise_id"] for s in plan["sessions"] for x in s["planned_specs"]}
        self.assertNotIn("db_press",ids);self.assertNotIn("chest_press",ids)

    def test_major_muscles_and_subregions_are_present(self):
        p=Profile(goal="增肌",equipment="健身房",days=[0,2,4],minutes=60)
        plan=make_plan(p,today=TODAY)
        for m in MUSCLES[:6]:self.assertGreater(plan["weekly_summary"]["muscle_sets"][m],0)
        ids={x["exercise_id"] for s in plan["sessions"] for x in s["planned_specs"]}
        self.assertTrue({"lat_pulldown","seated_row","leg_curl","lateral_raise","machine_shoulder","reverse_fly"}<=ids)
        self.assertTrue(all(plan["weekly_summary"]["muscle_frequency"][m]>=2 for m in MUSCLES[:6]))

    def test_split_tracks_days_and_experience(self):
        p=Profile(goal="增肌",equipment="健身房",days=[0,1,2,3,4,5],minutes=60,experience="有经验")
        plan=make_plan(p,today=TODAY)
        self.assertEqual([s["focus"] for s in plan["sessions"]],["push","pull","legs","push","pull","legs"])
        p.experience="新手";plan=make_plan(p,today=TODAY)
        self.assertEqual(plan["weekly_summary"]["strength_sessions"],3)
        self.assertEqual(plan["prescription"]["split"],"全身")

    def test_goal_changes_balance_without_dropping_muscles(self):
        p=Profile(goal="减脂",equipment="健身房",days=[0,2,4],minutes=40)
        fat=make_plan(p,today=TODAY);p.goal="增肌";muscle=make_plan(p,today=TODAY)
        self.assertEqual(fat["weekly_summary"]["strength_sessions"],3)
        self.assertEqual(muscle["weekly_summary"]["strength_sessions"],3)
        self.assertGreater(fat["weekly_summary"]["cardio_minutes"],muscle["weekly_summary"]["cardio_minutes"])
        for m in MUSCLES[:6]:self.assertGreater(fat["weekly_summary"]["muscle_frequency"][m],0)

    def test_cardio_modality_and_intensity_are_specific(self):
        for preference,eid in [("单车","cycle"),("椭圆机","elliptical"),("快走","brisk_walk"),("慢跑","run_walk")]:
            p=Profile(equipment="健身房",cardio=preference)
            s=session_blueprint(p,{"kind":"通用·轻松有氧","minutes":45})
            self.assertEqual(s["specs"][0]["exercise_id"],eid)
            self.assertIn("不能唱歌",s["aerobic_intensity"])
        recovery=session_blueprint(Profile(),{"kind":"恢复·轻松活动","minutes":20})
        self.assertEqual(recovery["specs"][0]["exercise_id"],"walk")
        self.assertIn("不计入",recovery["aerobic_intensity"])

    def test_latest_two_cardio_records_required_for_progress(self):
        p=Profile(goal="减脂",cardio="快走",minutes=60)
        def record(n,fatigue=5):return {"status":"completed","completed_on":(TODAY-timedelta(days=n)).isoformat(),"session_type":"cardio","fatigue":fatigue,"items":[{"exercise_id":"brisk_walk","sets":[{"status":"done","target":1500,"actual":1500}]}]}
        s={"kind":"通用·轻松有氧","minutes":60}
        self.assertEqual(session_blueprint(p,s,[record(1),record(4)],TODAY)["cardio_minutes"],30)
        self.assertEqual(session_blueprint(p,s,[record(1,9),record(4),record(8)],TODAY)["cardio_minutes"],25)

    def test_recent_training_and_home_recovery(self):
        p=Profile(goal="增肌",days=[0,2,4],equipment="健身房")
        logs=[{"day":"2026-10-18","type":"strength","focus":"full","fatigue":5}]
        plan=make_plan(p,logs,today=TODAY)
        self.assertEqual(plan["sessions"][0]["kind"],"通用·轻松有氧")
        program=create_program(p,logs,TODAY)
        adjusted=adjust_session(program,p,"home",today=TODAY)
        self.assertEqual(adjusted["sessions"][0]["kind"],"通用·轻松有氧")

    def test_ai_cannot_break_inventory_quantity_or_mode(self):
        p=Profile(goal="减脂",equipment="健身房",minutes=60)
        base=draft(p,{"id":"x","kind":"通用·力量","minutes":60})
        candidate={"items":[{"exercise_id":i["exercise_id"],"sets":len(i["sets"]),"target":i["sets"][0]["target"],"rest":i["sets"][0]["rest"]} for i in base["items"]],"reason":"结合你的目标保持基础安排"}
        self.assertIn("AI",validate_ai_plan(candidate,base)["origin"])
        for field,value in [("sets",4),("rest",10),("exercise_id","curl")]:
            bad=deepcopy(candidate);bad["items"][0][field]=value
            with self.assertRaises(ValueError):validate_ai_plan(bad,base)
        with patch("coach.trainer_agent.structured_coach",return_value=(candidate,"模拟AI成功")) as call:
            result=plan_graph().invoke({"base":base,"profile":asdict(p),"question":"解释分化","weekly_summary":{"胸":4},"history":[]})
        self.assertIn("AI",result["result"]["origin"])
        payload=call.call_args.args[1];self.assertEqual(payload["question"],"解释分化");self.assertTrue(payload["evidence"])


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.store=Store(Path(tmp.name)/"t.db")
        self.p=Profile(goal="增肌",equipment="健身房",days=[local_today().weekday()],minutes=60)
        self.plan=create_program(self.p,[]);self.base=draft(self.p,self.plan["sessions"][0]);self.base["source_revision"]=self.plan["revision"]
        self.store.save_profile("u",asdict(self.p));self.store.save_workspace("u",{"onboarded":True,"program":self.plan})

    def warmed(self):
        w=start(self.store,"u",self.base,self.p)
        return mutate(self.store,"u",w["id"],w["version"],"warmup")

    def test_card_can_record_multiple_groups_atomically(self):
        w=self.warmed();i=w["items"][0]
        w=mutate(self.store,"u",w["id"],w["version"],"record_card",item_id=i["id"],actuals=[10,9],weight=20,rir=2)
        sets=w["items"][0]["sets"]
        self.assertEqual([s["actual"] for s in sets],[10,9]);self.assertIsNone(sets[0]["rir"]);self.assertEqual(sets[-1]["rir"],2)
        with self.assertRaises(ValueError):mutate(self.store,"u",w["id"],w["version"],"record_card",item_id=i["id"])

    def test_check_in_does_not_fabricate_reps_and_can_be_undone(self):
        w=self.warmed();i=w["items"][0]
        w=mutate(self.store,"u",w["id"],w["version"],"record_card",item_id=i["id"],actuals=[])
        self.assertTrue(all(s["status"]=="checked" and s["actual"] is None for s in w["items"][0]["sets"]))
        comparison=muscle_comparison(self.plan,[w])
        leg=next(r for r in comparison if r["肌群"]=="腿")
        self.assertEqual(leg["实际仅打卡组"],2);self.assertEqual(leg["实际有次数记录组"],0)
        w=mutate(self.store,"u",w["id"],w["version"],"undo_card",item_id=i["id"])
        self.assertTrue(all(s["status"]=="pending" for s in w["items"][0]["sets"]))

    def test_partial_invalid_batch_preserves_all_prior_records(self):
        w=self.warmed();i=w["items"][0]
        with self.assertRaises(ValueError):mutate(self.store,"u",w["id"],w["version"],"record_card",item_id=i["id"],actuals=[10,-1])
        self.assertTrue(all(s["status"]=="pending" for s in active(self.store,"u")["items"][0]["sets"]))
        with self.assertRaises(ValueError):mutate(self.store,"other",w["id"],w["version"],"record_card",item_id=i["id"])

    def test_recovery_and_profile_are_checked_again_at_start(self):
        changed=Profile(**{**asdict(self.p),"equipment":"徒手"});self.store.save_profile("u",asdict(changed))
        with self.assertRaisesRegex(ValueError,"档案"):start(self.store,"u",self.base,self.p)
        self.store.save_profile("u",asdict(self.p))
        self.store.save_log("u",{"day":(local_today()-timedelta(days=1)).isoformat(),"weight":70,"minutes":30,"fatigue":5,"pain":False,"type":"strength","focus":"full"})
        with self.assertRaisesRegex(ValueError,"恢复日"):start(self.store,"u",self.base,self.p)

    def test_upgrade_once_and_does_not_interrupt_workout(self):
        w=self.warmed();ws=self.store.workspace("u");ws["program"]["engine_version"]=5;self.store.save_workspace("u",ws)
        self.assertFalse(upgrade_program(self.store,"u",self.p))
        mutate(self.store,"u",w["id"],w["version"],"finish",minutes=0,fatigue=3)
        records=self.store.workouts("u")
        self.assertTrue(upgrade_program(self.store,"u",self.p));self.assertFalse(upgrade_program(self.store,"u",self.p))
        self.assertEqual(records,self.store.workouts("u"));self.assertEqual(len(self.store.reports("u")),1)


class CalorieTests(unittest.TestCase):
    def test_label_kilojoules_portions_and_invalid_values(self):
        self.assertEqual(label_energy(418.4,"kJ",100,250),250)
        self.assertEqual(label_energy(150,"kcal",100,200),300)
        for args in [(100,"kcal",0,100),(100,"bad",100,100),(float("nan"),"kcal",100,100)]:
            with self.assertRaises(ValueError):label_energy(*args)

    def test_budget_goals_and_activity_are_linked(self):
        for goal,sign in [("减脂",-1),("增肌",1),("维持",0)]:
            b=energy_budget(Profile(goal=goal));self.assertEqual((b["adjustment_kcal"]>0)-(b["adjustment_kcal"]<0),sign)
        self.assertGreater(energy_budget(Profile(activity="中度活动"))["tdee"],energy_budget(Profile(activity="久坐"))["tdee"])
        with self.assertRaises(ValueError):energy_budget(Profile(goal="减脂"),-.9)

    def test_incomplete_diary_cannot_claim_an_actual_gap(self):
        rows=[intake_row("午餐","食堂",600,900,"手动输入")]
        self.assertIsNone(day_summary(rows,2000,2300)["estimated_gap"])
        self.assertEqual(day_summary(rows,2000,2300,True)["estimated_gap"],[1400,1700])
        self.assertIsNone(day_summary([],2000,2300,True)["estimated_gap"])

    def test_entries_duplicate_guard_and_profile_isolation(self):
        with TemporaryDirectory() as folder:
            store=Store(Path(folder)/"t.db");row=intake_row("牛奶","包装食品",150,150,"营养标签")
            store.save_intake("a",row)
            with self.assertRaises(ValueError):store.save_intake("a",row)
            self.assertEqual(store.intakes("a"),[row]);self.assertFalse(store.intakes("b"))
            store.save_measurement("a",local_today().isoformat(),70)
            self.assertFalse(store.measurements("b"))

    def test_weight_trend_requires_two_valid_windows(self):
        self.assertFalse(weight_trend([{"day":TODAY.isoformat(),"weight":70}],TODAY)["ready"])
        rows=[{"day":(TODAY-timedelta(days=i)).isoformat(),"weight":70 if i<7 else 71} for i in (0,2,4,7,9,11)]
        self.assertEqual(weight_trend(rows,TODAY)["change"],-1)

    def test_ai_estimates_are_ranges_not_saved_facts(self):
        with patch("coach.llm.structured_coach",return_value=({"kcal_low":600,"kcal_high":900,"assumptions":["含用油估计"]},"模拟AI")):
            result,status=estimate_meal("鸡腿饭200g米饭","外卖")
        self.assertEqual(result["kcal_high"],900)
        with patch("coach.llm.structured_coach",return_value=({"kcal_low":900,"kcal_high":600,"assumptions":["不合法"]},"模拟AI")):
            self.assertIsNone(estimate_meal("鸡腿饭","外卖")[0])
