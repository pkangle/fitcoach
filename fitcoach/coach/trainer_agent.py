"""模型提案 → 本地校验 → 可运行草案；失败显式回退。"""
from typing import TypedDict
from .exercises import available
from .llm import structured_coach
from .training import validate_ai_plan, facts, local_review


class PlanState(TypedDict, total=False):
    base: dict
    profile: dict
    history: list
    candidate: dict
    result: dict
    status: str
    question: str
    weekly_summary: dict


def plan_graph(api_key="", model=""):
    from langgraph.graph import StateGraph, START, END

    def propose(s):
        prompt = """你是中文训练教练，结合目标、全身/上下肢分化和最近表现细化给定方案。
必须保留local_start的动作数量、顺序与每个位置的动作模式；只能在同模式可用动作间选择。不得编造负重。
输出 {"items":[{"exercise_id":"...","sets":2,"target":8,"rest":60}],"reason":"结合实际条件解释选择"}。
每个力量动作的sets只能维持或减少，target在该位置的rep_min到本地目标之间，rest不能低于本地休息且不超过240秒；均为整数。
timed=true的动作为有氧秒数，必须原样保留组数、target和rest=0。不得将有氧改为力量，不得将上肢课改成全身课。
预算包含给定warmup_minutes热身及3分钟放松、每动作45秒转换、按seconds_per_rep计算动作时间及组间休息（最后一组不再另加休息）。
reason明确说明目标策略、本次为何这样选、如何选择保留余力的重量、记录什么用于下次调整，约200字。
不将项目组次阈值冒充指南原文，不编造资料引用或效果保证。"""
        from .catalog_v6 import filter_catalog
        from .exercises import CATALOG
        from .knowledge import load_sources
        result, status = structured_coach(prompt, {"goal": s["profile"]["goal"], "experience": s["profile"]["experience"],
            "budget_minutes": s["base"]["budget"], "equipment": s["base"]["equipment"],
            "policy": s["base"].get("policy"), "focus": s["base"].get("focus"), "limits": s["base"].get("limits"),
            "candidate_exercises": [{"id": e["id"], "name": e["name"], "pattern": e["pattern"], "timed": e["timed"], "primary": e["primary"], "seconds_per_rep": e.get("seconds_per_rep",4)} for e in filter_catalog(CATALOG,s["base"]["equipment"],s["base"].get("gym_resources")).values()],
            "question": s.get("question",""), "weekly_summary": s.get("weekly_summary",{}), "evidence": [d for d in load_sources() if d["id"] in s["base"].get("policy",{}).get("source_ids",[])], "local_start": s["base"]["items"], "recent": s.get("history", [])[:3]}, api_key, model)
        return {"candidate": result or {}, "status": status}

    def check(s):
        try:
            validated = validate_ai_plan(s["candidate"], s["base"])
            # 近期疲劳情况下不允许模型超过本地保守草案的总组数。
            if any(w.get("fatigue", 0) >= 7 for w in s.get("history", [])[:3]) and sum(len(i["sets"]) for i in validated["items"]) > sum(len(i["sets"]) for i in s["base"]["items"]):
                raise ValueError("近期吃力，AI草案超过本地起步训练量")
            return {"result": validated}
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            return {"result": s["base"], "status": s["status"] + "；草案未通过校验，保留本地安排。"}
    graph = StateGraph(PlanState)
    graph.add_node("propose", propose)
    graph.add_node("validate", check)
    graph.add_edge(START, "propose")
    graph.add_edge("propose", "validate")
    graph.add_edge("validate", END)
    return graph.compile()


def review(w, api_key="", model="", enabled=False):
    fallback = local_review(w)
    if not enabled:
        return {"text": fallback, "origin": "本地记录复盘"}
    result, status = structured_coach(
        '根据训练事实写中文复盘，输出{"text":"..."}。分为完成情况、值得留意、下次行动；最多350字。'
        '只解释提供的事实，不声称识别了动作姿势，不添加未经记录的进步百分比或热量。'
        '不提供新的公斤数或组次处方，下一次只能解释程序给出的建议。有不适则停止训练建议。',
        {"facts": facts(w), "actual_minutes": w["actual_minutes"], "fatigue": w["fatigue"],
         "pain": w["pain"], "note": w["note"], "program_advice": fallback}, api_key, model)
    if result and isinstance(result.get("text"), str) and result["text"].strip():
        return {"text": result["text"][:2000], "origin": "AI训练复盘 · 结合实际组记录"}
    return {"text": fallback, "origin": status}
