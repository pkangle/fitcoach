"""教练工作流：识别意图→调用有界工具→给出可执行提案或循证回答。"""
import re
from dataclasses import asdict
from typing import TypedDict

from .domain import Profile
from .journey import adjust_session, next_session, can_train
from .knowledge import retrieve
from .llm import explain, understand_request
from .llm import structured_coach
from .exercises import CATALOG


class CoachState(TypedDict, total=False):
    text: str
    profile: dict
    program: dict
    logs: list
    workspace: dict
    intent: str
    minutes: int
    reply: str
    evidence: list
    proposal: dict
    paused: bool
    trace: list
    exercise_id: str


ACTION_WORDS=("发力","手腕","膝盖","肘","肩胛","姿势","动作","怎么做","怎么练","怎么摆","代偿","轨迹","下放","握法","感觉","练哪里","哪里发力","先累","发酸","找不到","不稳","卡住","酸","没感觉")
ACTION_ALIASES={"卧推":"barbell_press","哑铃卧推":"db_press","上斜哑铃卧推":"incline_db_press",
    "高位下拉":"lat_pulldown","划船":"seated_row","哑铃划船":"db_row","深蹲":"squat","哑铃深蹲":"db_squat",
    "腿举":"leg_press","硬拉":"db_rdl","侧平举":"lateral_raise","俯卧撑":"knee_push","弯举":"curl","臀桥":"bridge","死虫式":"dead_bug"}


def named_exercise(text, selected=""):
    if selected in CATALOG and any(word in text for word in ACTION_WORDS):return selected
    names={e["name"]:eid for eid,e in CATALOG.items()}
    names.update(ACTION_ALIASES)
    if not any(word in text for word in ACTION_WORDS):return ""
    return next((names[n] for n in sorted(names,key=len,reverse=True) if n in text),"")


def exercise_reply(eid,question,api_key="",model="",use_ai=False):
    e=CATALOG[eid]
    local=f'**{e["name"]}**：{e.get("setup","")} {e["steps"][1] if len(e["steps"])>1 else e["cue"]}\n\n**下一组留意**：'+"；".join(e.get("common_errors",[])[:1])
    if not use_ai:return local+"\n\n当前使用已整理的动作要点。"
    prompt='''你是中文动作教练。只回答用户给定动作的具体问题，先说可能的动作原因，再给下一组可尝试的1–2个检查点。
只输出JSON：{"text":"200字以内的中文回答"}。回答结合给定的setup、steps、common_errors和问题，不抄成通用清单。
不要声称看到了动作或诊断疼痛；无法凭文字确定具体发力和姿势。不要编造重量、组数、视频或医学结论。
遇到疼痛时提示停止相关动作并获得适当评估。训练负荷和日程不由问答直接改动。'''
    result,status=structured_coach(prompt,{"question":question[:1000],"exercise":{k:e.get(k) for k in ("name","setup","steps","common_errors","muscle_detail","limited_resistance")}},api_key,model)
    answer=result.get("text") if isinstance(result,dict) else None
    return (answer.strip()[:1000]+"\n\n*文字回答无法观察你实际完成的动作。*" if isinstance(answer,str) and answer.strip()
            else local+"\n\nAI暂未回答，以上是已整理的动作要点。")


def classify(text, selected_exercise=""):
    # 否定疼痛表达先移除，避免“没有疼痛”被识别成肯定症状。
    clean = re.sub(r"(?:没有|无|不)(?:明显)?(?:疼痛|不适|疼|痛)", "", text)
    if any(word in clean for word in ["疼", "痛", "晕", "胸闷", "受伤"]) and not any(word in clean for word in ["如何避免", "怎么避免", "怎么预防", "如何预防"]):
        return "pain", 0
    if named_exercise(text,selected_exercise):return "exercise",0
    if any(word in text for word in ["没器材", "没有器材", "徒手", "在宿舍", "在家", "去不了健身房"]):
        return "home", 0
    for word, number in [("十五", "15"), ("二十", "20"), ("三十", "30"), ("四十", "40"), ("半小时", "30分钟")]:
        text = text.replace(word, number)
    match = re.search(r"(\d{1,3})\s*(?:分钟|分鍾|min\b)", text, re.I)
    if match and any(word in text for word in ["只有", "只剩", "改", "缩", "仅", "就练", "只有"]):
        return "shorten", int(match.group(1))
    if any(word in text for word in ["太累", "疲劳", "没睡好", "睡不好", "轻松一点", "恢复", "想休息"]):
        return "recovery", 0
    if any(word in text for word in ["今天练", "下次练", "接下来练", "怎么安排", "下一次"]):
        return "next", 0
    if any(word in text for word in ["视频", "动作检查", "姿势", "动作对不对"]):
        return "video", 0
    if any(word in text for word in ["吃", "饮食", "食堂", "蛋白", "营养", "减脂", "增肌", "BMI", "体重", "有氧", "力量"]):
        return "knowledge", 0
    return "clarify", 0


def coach_graph(api_key="", model="", use_ai=False):
    from langgraph.graph import StateGraph, START, END

    def understand(s):
        intent, minutes = classify(s["text"],s.get("exercise_id",""))
        if use_ai and intent not in ("pain","exercise"):
            interpreted = understand_request(s["text"], s.get("workspace", {}).get("messages", []), api_key, model)
            if interpreted:
                intent, minutes = interpreted
        if intent in ["home", "recovery"]:
            match = re.search(r"(\d{1,3})\s*分钟", s["text"])
            if match:
                minutes = int(match.group(1))
        return {"intent": intent, "minutes": minutes, "trace": ["识别需求"]}

    def act(s):
        intent = s["intent"]
        p = Profile(**s["profile"])
        if intent == "pain":
            return {"reply": "如果训练时正在疼痛，请停止相关动作，不要靠继续加重来测试。若有胸痛、呼吸困难或晕厥等急性症状，请及时就医；其他持续或加重的不适也应先评估。提问本身不会改动你的训练记录。", "trace": s["trace"] + ["回应身体不适"]}
        if intent == "exercise":
            eid=named_exercise(s["text"],s.get("exercise_id",""))
            return {"reply":exercise_reply(eid,s["text"],api_key,model,use_ai),"trace":s["trace"]+["读取动作要点","回答具体动作问题"]}
        if intent in ["shorten", "home", "recovery"]:
            if s.get("workspace", {}).get("has_active_workout"):
                return {"reply": "你有一次训练正在进行。请在训练页替换剩余动作，或保存当前训练后再修改下一次安排；已完成记录不会被覆盖。", "trace": s["trace"] + ["保护进行中的训练"]}
            reasons = can_train(p, s.get("logs", []), s.get("workspace", {}))
            if reasons:
                return {"reply": "目前先不调整训练负荷：" + "；".join(reasons), "trace": s["trace"] + ["适用性检查"]}
            try:
                revised = adjust_session(s["program"], p, intent, s.get("minutes"))
                if intent in ["home", "recovery"] and s.get("minutes"):
                    if s["minutes"] < 15:
                        raise ValueError("少于15分钟时，今天可以休息或随意走走，不必压缩整套力量动作。")
                    if s["minutes"] < next_session(revised)["minutes"]:
                        revised = adjust_session(revised, p, "shorten", s["minutes"])
            except ValueError as exc:
                return {"reply": str(exc), "trace": s["trace"] + ["检查调整范围"]}
            before, after = next_session(s["program"]), next_session(revised)
            why = {"shorten": "保留热身和主要动作，减少这次的训练量。", "home": "改用徒手动作，今天不需要健身房器材。", "recovery": "把强度放下来。今天轻松活动或完全休息都可以，漏练不用补罚。"}[intent]
            return {"reply": why + " 我准备了下面的调整，采用后才会更新你的计划。",
                    "proposal": {"base_revision": s["program"]["revision"], "program": revised,
                                 "before": before, "after": after}, "trace": s["trace"] + ["检查日程与恢复", "生成调整提案"]}
        if intent == "next":
            if can_train(p, s.get("logs", []), s.get("workspace", {})):
                return {"reply": "目前先暂停训练，处理身体情况后再安排下一次。你仍然可以询问一般饮食与运动知识。", "trace": s["trace"] + ["检查暂停状态"]}
            session = next_session(s.get("program", {}))
            reply = f'下一次安排在 {session["date"]}：{session["kind"]}，共 {session["minutes"]} 分钟。到“今日”查看动作，开始前可以告诉我时间或器材有什么变化。' if session else "当前没有待完成的训练。先在“本周”安排下一个7天，我会考虑你的时间和最近反馈。"
            return {"reply": reply, "trace": s["trace"] + ["读取当前计划"]}
        if intent == "video":
            return {"reply": "在“动作库”选择深蹲或卧推，可以上传侧面视频查看部分可观测的姿态变化；它不能判断每块肌肉是否正确发力。也可以直接告诉我哪个动作、哪里卡住，我会按动作要点回答。", "trace": s["trace"] + ["定位动作工具"]}
        if intent == "clarify":
            return {"reply": "你可以直接问动作，比如“高位下拉为什么手臂先累”；也可以问饮食或调整下一次训练。请说出具体动作或场景，我会按你的问题回答。", "trace": s["trace"] + ["澄清需求"]}
        docs = retrieve(s["text"], limit=3)
        if not docs:
            return {"reply": "这方面我还没有足够的已核对资料。可以先告诉我，你想了解饮食搭配、蛋白质还是训练安排？", "evidence": [], "trace": s["trace"] + ["检索证据不足"]}
        if "吃" in s["text"] or "食堂" in s["text"]:
            docs = retrieve("饮食 蛋白质", limit=3)
            reply = "先把一餐配完整：主食、蔬菜和适合你的蛋白质食物各有位置。优先选择少油的烹调方式，不用靠跳过正餐来弥补一次吃多。[WHO-DIET]"
            if p.allergies:
                reply += " 你有饮食限制，具体食材需要先核对配料，我不会直接替你指定。"
        else:
            reply = "\n\n".join(f'{d["summary"]} [{d["id"]}]' for d in docs[:2])
        if use_ai:
            answer, status = explain("qa", s["text"], {"本地回答": reply, "目标": p.goal,
                                    "饮食限制": p.allergies, "最近对话": s.get("workspace", {}).get("messages", [])[-4:]}, docs, api_key, model)
            if answer:
                reply = answer
            elif "未配置" not in status:
                reply += "\n\nAI服务暂未完成回答，以上是已核对资料中的建议。"
        return {"reply": reply, "evidence": docs, "trace": s["trace"] + ["检索权威资料", "整理可执行建议"]}

    graph = StateGraph(CoachState)
    graph.add_node("understand", understand)
    graph.add_node("act", act)
    graph.add_edge(START, "understand")
    graph.add_edge("understand", "act")
    graph.add_edge("act", END)
    return graph.compile()
