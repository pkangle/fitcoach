"""LangGraph串联。native模式仅供无依赖测试，UI始终使用LangGraph。"""
from typing import TypedDict
from datetime import date
from .domain import Profile, screen, make_plan, validate_plan
from .knowledge import retrieve
from .llm import explain


class State(TypedDict, total=False):
    task: str
    profile: dict
    question: str
    logs: list
    observation: dict
    use_ai: bool
    trace: list
    evidence: list
    result: dict
    blocked: list
    answer: str
    model_status: str
    today: str


def mark(s, name, **updates):
    return {**updates, "trace": s.get("trace", []) + [name]}


def route(s):
    if s["task"] not in ["plan", "general", "feedback", "qa", "video"]:
        raise ValueError("不支持的工作流任务")
    return mark(s, "01 任务路由：" + s["task"])


def guard(s):
    p = Profile(**s["profile"])
    reasons = screen(p, s.get("logs", []))
    # 知识问答可以解释一般知识；不为高风险用户生成个性化计划或动作处方。
    if s["task"] == "qa":
        reasons = []
    return mark(s, "02 适用范围检查", blocked=reasons)


def evidence(s):
    goal = s["profile"].get("goal", "维持")
    if s["task"] == "qa":
        docs = retrieve(s.get("question", ""), limit=4)
    elif s["task"] == "video":
        docs = retrieve("力量 运动", limit=2)
    else:
        docs = retrieve("饮食 蛋白质 力量 运动 " + goal, goal=goal, limit=5)
        from .knowledge import load_sources
        from .programming import SOURCE_IDS
        ids = {d["id"] for d in docs}
        docs += [d for d in load_sources() if d["id"] in SOURCE_IDS and d["id"] not in ids]
    return mark(s, "03 权威资料检索", evidence=docs)


def build_plan(s):
    p = Profile(**s["profile"])
    result = validate_plan(make_plan(p, s.get("logs", []), "general" if s["task"] == "general" else "combined", date.fromisoformat(s["today"]) if s.get("today") else None), p)
    return mark(s, "04 指标计算与统一排期", result=result)


def answer_qa(s):
    docs = s["evidence"]
    text = "\n\n".join(f'{d["summary"]} [{d["id"]}]\n\n适用范围：{d["population"]}。{d["limits"]}' for d in docs)
    return mark(s, "04 检索式知识回答", result={"text": text or "当前知识库没有足够资料回答这个问题。请补充审核过的权威资料。"})


def video(s):
    report = s.get("observation")
    if not report:
        raise ValueError("请先上传视频并完成姿态工具分析")
    return mark(s, "04 视频观测结果汇总", result=report)


def stop(s):
    return mark(s, "03 转人工评估", result={"text": "\n".join(s["blocked"])})


def review(s):
    # 科学真实性不能仅靠模型自审证明；模板输出是主结果，模型只增加独立解读。
    if s.get("blocked"):
        return mark(s, "05 输出检查", model_status="适用性检查未通过，未调用模型。")
    if not s.get("evidence"):
        return mark(s, "05 输出检查", model_status="没有匹配证据，未调用模型。")
    return mark(s, "05 约束与证据检查", model_status="本地结果；尚未调用模型。")


def make_graph(api_key="", model=""):
    from langgraph.graph import StateGraph, START, END

    def llm_node(s):
        if not s.get("use_ai") or s.get("blocked") or not s.get("evidence"):
            return mark(s, "06 本地结果交付")
        result = dict(s["result"])
        result.pop("profile_snapshot", None)
        result.pop("rows", None)
        task = "plan" if s["task"] == "general" else s["task"]
        text, status = explain(task, s.get("question", ""), result, s["evidence"], api_key, model)
        return mark(s, "06 DeepSeek解读与引用检查", answer=text, model_status=status)

    graph = StateGraph(State)
    for name, fn in [("route", route), ("guard", guard), ("retrieve_docs", evidence), ("plan", build_plan),
                     ("qa", answer_qa), ("video", video), ("stop", stop), ("review", review), ("explain", llm_node)]:
        graph.add_node(name, fn)
    graph.add_edge(START, "route")
    graph.add_edge("route", "guard")
    graph.add_conditional_edges("guard", lambda s: "stop" if s.get("blocked") else "retrieve_docs",
                                {"stop": "stop", "retrieve_docs": "retrieve_docs"})
    graph.add_conditional_edges("retrieve_docs", lambda s: s["task"] if s["task"] in ["qa", "video"] else "plan",
                                {"qa": "qa", "video": "video", "plan": "plan"})
    for name in ["plan", "qa", "video", "stop"]:
        graph.add_edge(name, "review")
    graph.add_edge("review", "explain")
    graph.add_edge("explain", END)
    return graph.compile()


def run_local(state):
    """无第三方依赖的逻辑测试路径，不调用任何模型。"""
    s = dict(state)
    for fn in [route, guard]:
        s.update(fn(s))
    if s.get("blocked"):
        s.update(stop(s))
    else:
        s.update(evidence(s))
        fn = {"qa": answer_qa, "video": video}.get(s["task"], build_plan)
        s.update(fn(s))
    s.update(review(s))
    return s
