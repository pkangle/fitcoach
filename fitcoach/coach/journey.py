"""用户旅程：唯一活动计划、明确日期、当天调整、完成反馈。"""
from copy import deepcopy
from dataclasses import asdict
from datetime import date, timedelta
from uuid import uuid4

from .domain import Profile, local_today, screen, training_blocks
from .programming import session_blueprint, weekly_summary, ENGINE_VERSION
from .workflow import make_graph


def create_program(p, logs, today=None):
    today = today or local_today()
    output = make_graph().invoke({"task": "plan", "profile": asdict(p), "logs": logs,
                                  "use_ai": False, "trace": [], "question": "", "today": today.isoformat()})
    if output.get("blocked"):
        return {"blocked": output["blocked"], "profile_snapshot": asdict(p)}
    plan = output["result"]
    revision = uuid4().hex
    for session in plan["sessions"]:
        scheduled = today + timedelta(days=(session["day_index"] - today.weekday()) % 7)
        session.update({"date": scheduled.isoformat(), "id": uuid4().hex, "completed": False})
    plan["sessions"].sort(key=lambda s: s["date"])
    plan.update({"revision": revision, "start": today.isoformat(), "end": (today + timedelta(days=6)).isoformat(),
                 "evidence": output["evidence"], "changes": []})
    return plan


def next_session(plan, today=None):
    today = (today or local_today()).isoformat()
    return next((s for s in plan.get("sessions", []) if s["date"] >= today and not s.get("completed")), None)


def adjust_session(plan, p, kind, value=None, today=None):
    today = today or local_today()
    updated = deepcopy(plan)
    session = next_session(updated, today)
    if session is None:
        raise ValueError("本周期没有待完成的安排，请先安排下一个7天。")
    p = Profile(**{**asdict(p), "equipment": session.get("equipment", p.equipment)})
    if kind == "shorten":
        minutes = int(value)
        if not 15 <= minutes < session["minutes"]:
            raise ValueError("精简训练需至少15分钟，并短于原安排；更短时间可以选择休息或轻松活动。")
        session["minutes"] = minutes
    elif kind == "home":
        p = Profile(**{**asdict(p), "equipment": "徒手"})
        session["equipment"] = "徒手"
    elif kind == "recovery":
        session["kind"] = "恢复·轻松活动"
        session["minutes"] = min(20, session["minutes"])
        session.update(title="恢复日 · 轻松活动", recovery_note="根据本次身体感受主动降为轻松活动。")
    else:
        raise ValueError("未识别的调整方式")
    blueprint = session_blueprint(p, session)
    session.update(planned_specs=blueprint["specs"], reason=blueprint["reason"], limits=blueprint["notes"],
                   session_type=blueprint["session_type"], cardio_minutes=blueprint["cardio_minutes"],
                   aerobic_intensity=blueprint["aerobic_intensity"])
    session["blocks"] = training_blocks(p, session, blueprint)
    updated["weekly_minutes"] = sum(s["minutes"] for s in updated["sessions"])
    updated["weekly_summary"] = weekly_summary(updated["sessions"])
    updated["revision"] = uuid4().hex
    updated["changes"].append({"day": today.isoformat(), "action": kind, "session_id": session["id"], "minutes": session["minutes"]})
    return updated


def upgrade_program(store, key, p):
    """旧计划只归档一次；不打断进行中的训练，不修改实际组记录。"""
    ws = store.workspace(key)
    plan = ws.get("program", {})
    if not ws.get("onboarded") or (plan.get("engine_version", 0) >= ENGINE_VERSION and plan.get("profile_snapshot") == asdict(p)):
        return False
    if any(w["status"] in ("in_progress", "paused") for w in store.workouts(key)):
        return False
    renewed = create_program(p, store.logs(key))
    if renewed.get("blocked"):
        return False
    store.save_report(key, {"task": "previous_program", "reason": "升级目标训练编排", "result": plan})
    ws.update(program=renewed)
    for name in ("pending", "training_draft", "training_adjustment"):
        ws.pop(name, None)
    store.save_workspace(key, ws)
    return True


def complete_session(store, key, plan, session_id, minutes, fatigue, pain, note="", today=None):
    today = today or local_today()
    updated = deepcopy(plan)
    session = next((s for s in updated.get("sessions", []) if s["id"] == session_id), None)
    if session is None or session.get("completed"):
        raise ValueError("这次训练已经记录，或计划已更新。")
    if any(row["day"] == today.isoformat() for row in store.logs(key)):
        raise ValueError("今天已经有一条训练记录。首版每天记录一次，避免覆盖你的反馈。")
    if not 0 <= minutes <= 180 or not 0 <= fatigue <= 10:
        raise ValueError("训练时长或疲劳数值不正确。")
    row = {"day": today.isoformat(), "weight": plan["profile_snapshot"]["weight"], "minutes": minutes,
           "fatigue": fatigue, "pain": bool(pain), "note": note, "session_id": session_id,
           "kind": session["kind"], "weight_measured": False,
           "type": session.get("session_type", "strength" if session["kind"] == "通用·力量" else "cardio"), "focus": session.get("focus", "full")}
    # 在同一事务中记录完成状态与反馈；重复点击不会写入第二份。
    session.update({"completed": True, "completed_on": today.isoformat(), "actual_minutes": minutes})
    updated["revision"] = uuid4().hex
    workspace = store.workspace(key)
    workspace["program"] = updated
    if pain:
        workspace["paused"] = "训练中报告了疼痛或不适，先暂停并寻求适当评估。"
    import json
    with store.connect() as con:
        con.execute("INSERT INTO logs VALUES (?,?,?)", (key, row["day"], json.dumps(row, ensure_ascii=False)))
        con.execute("INSERT OR REPLACE INTO workspaces VALUES (?,?)", (key, json.dumps(workspace, ensure_ascii=False)))
    return updated


def program_summary(program, logs, today=None):
    today = today or local_today()
    start = date.fromisoformat(program.get("start", today.isoformat()))
    end = date.fromisoformat(program.get("end", today.isoformat()))
    rows = [r for r in logs if start.isoformat() <= r["day"] <= min(today, end).isoformat()]
    completed = sum(bool(s.get("completed")) for s in program.get("sessions", []))
    return {"done": completed, "total": len(program.get("sessions", [])),
            "minutes": sum(r["minutes"] for r in rows), "records": rows}


def can_train(p, logs, workspace):
    reasons = screen(p, logs)
    if workspace.get("paused"):
        reasons.append(workspace["paused"])
    return reasons
