"""用户安装依赖后会执行真正的LangGraph路径；缺依赖时明确跳过。"""
import importlib.util
import unittest
from dataclasses import asdict
from coach.domain import Profile
from coach.workflow import make_graph


@unittest.skipUnless(importlib.util.find_spec("langgraph"), "尚未安装LangGraph")
class GraphTests(unittest.TestCase):
    def test_graph_branches(self):
        graph = make_graph()
        for task in ["plan", "general", "feedback", "qa"]:
            state = {"task": task, "profile": asdict(Profile()), "question": "增肌蛋白质", "logs": [], "use_ai": False}
            result = graph.invoke(state)
            self.assertTrue(result["result"])
            self.assertIn("06 本地结果交付", result["trace"])
        result = graph.invoke({"task": "plan", "profile": asdict(Profile(risk=True)), "use_ai": False})
        self.assertTrue(result["blocked"])
