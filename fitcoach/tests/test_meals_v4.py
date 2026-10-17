"""菜单必须具体、限制可验证；选择和实际吃过是两个独立状态。"""
from dataclasses import asdict
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from coach.domain import Profile
from coach.journey import create_program
from coach.meals import FOODS, MEALTIMES, SCENES, build_meals, choose_meal, meal_rationale, parse_restrictions
from coach.storage import Store

ROOT = Path(__file__).resolve().parents[1]


class MealTests(unittest.TestCase):
    def test_all_scenes_and_mealtimes_have_concrete_options_and_actions(self):
        for scene in SCENES:
            for meal in MEALTIMES:
                with self.subTest(scene=scene, meal=meal):
                    plan = build_meals(Profile(), scene, meal)
                    self.assertEqual(len(plan["options"]), 3)
                    self.assertEqual({s["id"] for s in plan["sources"]}, {"WHO-DIET", "ISSN-PROTEIN-2017"})
                    for option in plan["options"]:
                        self.assertGreaterEqual(len(option["food_ids"]), 3)
                        self.assertIn(FOODS[option["food_ids"][1]]["name"], option["first_step"])
                        self.assertEqual(len(option["steps"]), 3)
                        self.assertTrue(option["swaps"])
                        for food in option["foods"]:
                            self.assertTrue(food["portion"])
                            self.assertIn(food["name"], option["ordering"])
                    self.assertNotIn("kcal", str(plan["options"]))

    def test_known_allergies_filter_foods_and_every_substitution(self):
        profile = Profile(allergies="牛奶、鸡蛋、大豆、花生、坚果、小麦、鱼、虾蟹和芝麻过敏")
        tags = set(parse_restrictions(profile.allergies)["tags"])
        self.assertEqual(len(tags), 9)
        self.assertFalse(parse_restrictions(profile.allergies)["unknown"])
        for meal in MEALTIMES:
            plan = build_meals(profile, meal=meal)
            self.assertTrue(plan["options"])
            for option in plan["options"]:
                for food in option["foods"]:
                    self.assertFalse(set(food["tags"]) & tags)
                for swap in option["swaps"]:
                    for food in swap["options"]:
                        self.assertFalse(set(food["tags"]) & tags)
                self.assertIn("同锅同铲", option["ordering"])
        # 过滤一个常见过敏食材不会把其他所有蛋白质食物一起禁掉。
        egg_allergy = build_meals(Profile(allergies="鸡蛋过敏"))
        self.assertTrue(any("chicken" in row["food_ids"] for row in egg_allergy["options"]))

    def test_vegetarian_templates_and_substitutions_remain_vegetarian(self):
        for restriction in ["", "大豆过敏"]:
            for meal in MEALTIMES:
                plan = build_meals(Profile(diet="素食", allergies=restriction), meal=meal)
                self.assertEqual(len(plan["options"]), 3)
                for option in plan["options"]:
                    self.assertTrue(all(food["vegan"] for food in option["foods"]))
                    self.assertNotIn("bread", option["food_ids"])
                    for swap in option["swaps"]:
                        self.assertTrue(all(food["vegan"] for food in swap["options"]))
                    self.assertIn("不要加入肉汤", option["ordering"])

    def test_unknown_restriction_requires_detail_instead_of_guaranteeing_safety(self):
        plan = build_meals(Profile(allergies="鸡蛋和芒果过敏"))
        self.assertFalse(plan["options"])
        self.assertIn("芒果", plan["clarification"])
        self.assertEqual(parse_restrictions("无过敏")["tags"], [])
        with self.assertRaises(ValueError):
            build_meals(Profile(), scene="未知")
        with self.assertRaises(ValueError):
            build_meals(Profile(), budget=-1)

    def test_choice_does_not_mutate_original_or_claim_meal_was_eaten(self):
        plan = build_meals(Profile(), budget=15)
        original = {"messages": [{"role": "user", "content": "保留"}]}
        first = choose_meal(original, plan, plan["options"][0]["id"])
        self.assertNotIn("meal_choice", original)
        self.assertEqual(first["meal_choice"]["scene"], "食堂")
        self.assertEqual(first["meal_choice"]["option"]["foods"][1]["id"], "tofu")
        self.assertIn("尚未确认吃过", first["meal_notes"][0]["note"])
        second = choose_meal(first, plan, plan["options"][1]["id"])
        self.assertEqual(len(second["meal_notes"]), 1)
        self.assertEqual(second["messages"], original["messages"])
        with self.assertRaises(ValueError):
            choose_meal(first, plan, "nonexistent")

    def test_invalid_ai_does_not_introduce_foods_or_unverified_citations(self):
        plan = build_meals(Profile(allergies="鸡蛋过敏"))
        option = plan["options"][0]
        baseline = meal_rationale(option, plan["sources"])["text"]
        invalids = [None, {"reason_ids": ["new_food_egg"], "tip_id": "portion", "source_ids": ["WHO-DIET"]},
                    {"reason_ids": ["balanced"], "tip_id": "portion", "source_ids": ["UNKNOWN"]},
                    {"reason_ids": ["balanced"], "tip_id": "portion", "source_ids": ["ISSN-PROTEIN-2017"]},
                    {"reason_ids": ["balanced"], "tip_id": "portion", "source_ids": ["WHO-DIET"], "text": "加鸡蛋"}]
        for invalid in invalids:
            with patch("coach.meals.structured_coach", return_value=(invalid, "测试连接异常")):
                answer = meal_rationale(option, plan["sources"], "想换口味", use_ai=True)
                self.assertEqual(answer["text"], baseline)
                self.assertIn("本地", answer["origin"])
        with patch("coach.meals.structured_coach", return_value=(
                {"reason_ids": ["balanced"], "tip_id": "portion", "source_ids": ["WHO-DIET"]}, "AI 已返回")):
            answer = meal_rationale(option, plan["sources"], use_ai=True)
            self.assertIn("AI", answer["origin"])
            self.assertNotIn("鸡蛋", answer["text"])

    def test_ui_actual_energy_diary_replaces_recipe_cards(self):
        with tempfile.TemporaryDirectory() as folder:
            db=str(Path(folder)/"meals.db")
            with patch.dict(os.environ,{"FITCOACH_DB_PATH":db,"FITCOACH_AI_API_KEY":"","DEEPSEEK_API_KEY":""}):
                store=Store(db);p=Profile()
                store.save_profile("u",asdict(p));store.save_workspace("u",{"onboarded":True,"program":create_program(p,[])})
                app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30);app.query_params["profile"]="u"
                app.run().switch_page("app_pages/nutrition.py").run()
                self.assertFalse(app.exception)
                self.assertFalse(any(b.label=="选这份搭配" for b in app.button))
                app.text_input(key="intake_name").set_value("实际午餐")
                app.number_input(key="intake_low").set_value(600);app.number_input(key="intake_high").set_value(800)
                app.button(key="save_intake").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(store.intakes("u")[0]["kcal_low"],600)
                self.assertNotIn("meal_plan",store.workspace("u"))


if __name__ == "__main__":
    unittest.main()
