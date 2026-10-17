"""逐组训练状态机。完成事实独立保存；所有变更以版本检查串行提交。"""
import json
import math
import time
from datetime import date, timedelta
from copy import deepcopy
from uuid import uuid4

from .domain import local_today, Profile
from .exercises import CATALOG, available, alternatives
from .journey import can_train


def active(store, key):
    return next((w for w in store.workouts(key) if w["status"] in ("in_progress", "paused")), None)


def active_seconds(workout):
    end = workout.get("pause_at", time.time()) if workout["status"] == "paused" else time.time()
    return max(0, end - workout.get("started_at", end) - workout.get("paused_seconds", 0))


def estimate(items):
    from .programming_v6 import exercise_seconds
    seconds=0
    for i in items:
        sets=[s for s in i["sets"] if s["status"]!="replaced"]
        if sets:
            e=CATALOG[i["exercise_id"]]
            seconds+=45+i.get("ramp_seconds",0)+sum(s["target"] if e["timed"] else s["target"]*e.get("seconds_per_rep",4) for s in sets)+sum(s["rest"] for s in sets[:-1])
    return math.ceil((items[0].get("warmup_minutes",6) if items else 6)+3+seconds/60)


def item(exercise_id, sets=2, target=8, rest=60):
    return {"id": uuid4().hex, "exercise_id": exercise_id, "name": CATALOG[exercise_id]["name"],
            "sets": [{"id": uuid4().hex, "target": target, "rest": rest, "status": "pending"} for _ in range(sets)]}


def draft(p, session, history=()):
    from .programming import session_blueprint, ENGINE_VERSION
    from .programming_v6 import profile_signature
    blueprint = session_blueprint(p, session, history)
    items = []
    for spec in blueprint["specs"]:
        movement = item(spec["exercise_id"], spec["sets"], spec["target"], spec["rest"])
        movement.update({k: v for k, v in spec.items() if k not in ("exercise_id", "sets", "target", "rest")})
        items.append(movement)
    return {"id": uuid4().hex, "version": 0, "engine_version": ENGINE_VERSION, "status": "ready", "source_id": session["id"],
            "title": blueprint["title"], "equipment": session.get("equipment", p.equipment),
            "budget": session["minutes"], "items": items, "estimated_minutes": estimate(items),
            "reason": blueprint["reason"], "limits": blueprint["notes"],
            "policy": blueprint["policy"], "focus": blueprint["focus"], "variant": blueprint["variant"],
            "session_type": blueprint["session_type"], "cardio_minutes": blueprint["cardio_minutes"],
            "aerobic_intensity": blueprint["aerobic_intensity"],
            "warmup_minutes": blueprint["warmup_minutes"], "cooldown_minutes": 3,
            "profile_signature": profile_signature(p), "gym_resources": session.get("gym_resources",p.gym_resources),
            "origin": "目标训练方案 · 已核对时间与恢复", "rest_until": 0, "history": [], "created_on": local_today().isoformat(),
            "goal": p.goal, "experience": p.experience, "warmup_done": False, "paused_seconds": 0}


def adjust_draft(base, minutes=None, equipment=None):
    """仅调整未开始的本次草案，先预览再采用，不增加既有训练量。"""
    if base.get("status") != "ready":
        raise ValueError("只能调整尚未开始的方案。训练中可替换剩余动作。")
    changed = deepcopy(base)
    budget = base["budget"] if minutes is None else minutes
    if type(budget) is not int or not 15 <= budget <= 90:
        raise ValueError("请选择15–90分钟；时间更少时可休息或轻松活动。")
    environment = equipment or base["equipment"]
    if environment not in ("徒手", "哑铃", "健身房"):
        raise ValueError("请选择支持的器材条件。")
    from .catalog_v6 import filter_catalog
    allowed = filter_catalog(CATALOG,environment,base.get("gym_resources"))
    changes = []
    if environment != base["equipment"]:
        new_items = []
        used = set()
        for movement in changed["items"]:
            eid = movement["exercise_id"]
            if eid not in allowed:
                options = [e for e in allowed.values() if e["pattern"] == CATALOG[eid]["pattern"] and e["id"] not in used]
                if not options:
                    changes.append(f'{movement["name"]}：当前器材没有同模式替代，本次移除。')
                    continue
                preferred = {"蹲": "chair_squat" if base.get("experience") == "新手" else "squat", "推": "wall_push"}
                replacement = next((e for e in options if e["id"] == preferred.get(CATALOG[eid]["pattern"])), options[0])
                changes.append(f'{movement["name"]} → {replacement["name"]}，保留{len(movement["sets"])}组。')
                movement["exercise_id"], movement["name"] = replacement["id"], replacement["name"]
                movement.update(primary=replacement["primary"],secondary=replacement["secondary"])
            used.add(movement["exercise_id"])
            new_items.append(movement)
        changed["items"] = new_items
    changed.update(budget=budget, equipment=environment)
    while estimate(changed["items"]) > budget and any(len(i["sets"]) > 1 for i in changed["items"]):
        movement = max(changed["items"], key=lambda i: len(i["sets"]))
        movement["sets"].pop()
        changes.append(f'{movement["name"]}减为{len(movement["sets"])}组，保留热身和休息。')
    while estimate(changed["items"]) > budget and len(changed["items"]) > 2:
        removed = changed["items"].pop()
        changes.append(f'{removed["name"]}本次移除。')
    if not changed["items"]:
        raise ValueError("当前条件没有可用动作，请换一个条件。")
    if estimate(changed["items"]) > budget:
        if len(changed["items"]) == 1 and CATALOG[changed["items"][0]["exercise_id"]]["timed"]:
            changed["items"][0]["sets"][0]["target"] = max(60, (budget - 8) * 60)
            changes.append("轻松活动按本次可用时间缩短。")
        else:
            raise ValueError("当前动作无法在保留基本热身和休息后缩进这个时间，请多留一点时间或改为轻松活动。")
    changed.update(estimated_minutes=estimate(changed["items"]), version=base.get("version", 0) + 1,
                   changes=changes or ["保留动作和组次，只更新本次时间预算。"], origin="按本次条件调整")
    changed["cardio_minutes"] = sum(s["target"] for i in changed["items"] if CATALOG[i["exercise_id"]]["timed"] for s in i["sets"]) // 60
    changed["session_type"] = "mixed" if changed["cardio_minutes"] and len(changed["items"]) > 1 else "cardio" if changed["cardio_minutes"] else "strength"
    if environment == "徒手":
        changed["limits"] = list(dict.fromkeys(changed.get("limits", []) + ["徒手条件暂缺拉类阻力动作，本次推拉覆盖不完整。 "]))
    return changed


def adopt_draft(store, key, updated):
    with store.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT body FROM workspaces WHERE profile_id=?", (key,)).fetchone()
        ws = json.loads(row[0]) if row else {}
        cached = ws.get("training_draft", {})
        program = ws.get("program", {})
        if cached.get("id") != updated.get("id") or updated.get("source_revision") != program.get("revision") or updated.get("version") != cached.get("version", 0) + 1:
            raise ValueError("这份预览已过期，请按当前训练重新调整。")
        if active(store, key) or ws.get("paused"):
            raise ValueError("请先结束或恢复当前训练，再采用新方案。")
        profile = store.profiles().get(key)
        if not profile or can_train(Profile(**profile), store.logs(key), ws):
            raise ValueError("目前不适合修改训练负荷，请先处理身体情况。")
        session = next((s for s in program.get("sessions", []) if s["id"] == updated["source_id"]), None)
        if session is None or session.get("completed"):
            raise ValueError("对应训练已更新，请刷新后再试。")
        from .programming import weekly_summary
        from .domain import training_blocks
        specs = [{"exercise_id": i["exercise_id"], "sets": len(i["sets"]), "target": i["sets"][0]["target"], "rest": i["sets"][0]["rest"], "rir": i.get("rir", "保留余力"), "warmup_minutes": updated.get("warmup_minutes",6), "ramp_seconds": i.get("ramp_seconds",0)} for i in updated["items"]]
        session.update(minutes=updated["budget"], equipment=updated["equipment"], planned_specs=specs,
                       cardio_minutes=updated.get("cardio_minutes", 0), session_type=updated.get("session_type", "strength"), limits=updated.get("limits", []))
        session["blocks"] = training_blocks(Profile(**profile), session, {"specs": specs, "aerobic_intensity": updated.get("aerobic_intensity", "保持舒适速度")})
        program["weekly_summary"] = weekly_summary(program["sessions"])
        program["weekly_minutes"] = sum(s["minutes"] for s in program["sessions"])
        program["revision"] = uuid4().hex
        program.setdefault("changes", []).append({"day": local_today().isoformat(), "action": "conditions", "session_id": session["id"], "minutes": updated["budget"]})
        saved = deepcopy(updated)
        saved["source_revision"] = program["revision"]
        ws["training_draft"] = saved
        ws.pop("pending", None)
        ws.pop("training_adjustment", None)
        con.execute("UPDATE workspaces SET body=? WHERE profile_id=?", (json.dumps(ws, ensure_ascii=False), key))
    return saved


def validate_ai_plan(result, base):
    if base.get("engine_version", 0) >= 5:
        return _validate_goal_ai(result, base)
    from .catalog_v6 import filter_catalog
    allowed = filter_catalog(CATALOG,base["equipment"],base.get("gym_resources"))
    if not isinstance(result, dict) or not isinstance(result.get("items"), list) or not 2 <= len(result["items"]) <= 5:
        raise ValueError("AI计划结构不符合要求")
    items, used = [], set()
    for row in result["items"]:
        eid = row.get("exercise_id")
        if eid not in allowed or eid in used or CATALOG[eid]["timed"]:
            raise ValueError("AI选择了不可用或重复动作")
        for field, lo, hi in [("sets", 1, 3), ("target", 6, 12), ("rest", 60, 120)]:
            if type(row.get(field)) is not int or not lo <= row[field] <= hi:
                raise ValueError("AI组次或休息参数越界")
        items.append(item(eid, row["sets"], row["target"], row["rest"]))
        used.add(eid)
    if not {"蹲", "推"}.issubset({CATALOG[e]["pattern"] for e in used}) or estimate(items) > base["budget"]:
        raise ValueError("AI计划缺少基础动作或超出时间预算")
    revised = deepcopy(base)
    revised.update(items=items, estimated_minutes=estimate(items), reason=str(result.get("reason", "按当前条件编排。"))[:600], origin="AI训练方案 · 约束已检查")
    return revised


def _validate_goal_ai(result, base):
    if not isinstance(result, dict) or not isinstance(result.get("items"), list) or len(result["items"]) != len(base["items"]):
        raise ValueError("AI不能删除目标训练模块")
    from .catalog_v6 import filter_catalog
    allowed = filter_catalog(CATALOG,base["equipment"],base.get("gym_resources"))
    revised = deepcopy(base)
    used = set()
    for row, original, movement in zip(result["items"], base["items"], revised["items"]):
        eid = row.get("exercise_id")
        old = original["exercise_id"]
        if eid not in allowed or eid in used or CATALOG[eid]["pattern"] != CATALOG[old]["pattern"]:
            raise ValueError("AI替换必须保留动作模式和器材约束")
        if CATALOG[old]["timed"]:
            expected = {"exercise_id": old, "sets": len(original["sets"]), "target": original["sets"][0]["target"], "rest": 0}
            if any(row.get(k) != v or type(row.get(k)) is not type(v) for k, v in expected.items()):
                raise ValueError("AI不得删除或扩大有氧模块")
        else:
            limits = [("sets", 1, len(original["sets"])), ("target", original.get("rep_min",8), original["sets"][0]["target"]), ("rest", original["sets"][0]["rest"], 240)]
            if any(type(row.get(k)) is not int or not lo <= row[k] <= hi for k, lo, hi in limits):
                raise ValueError("AI超出目标起步负荷或压缩必要休息")
        used.add(eid)
        movement.update(exercise_id=eid, name=CATALOG[eid]["name"])
        movement["sets"] = item(eid, row["sets"], row["target"], row["rest"])["sets"]
    if estimate(revised["items"]) > base["budget"]:
        raise ValueError("AI方案超时")
    revised.update(estimated_minutes=estimate(revised["items"]), reason=str(result.get("reason", base["reason"]))[:600], origin="AI训练方案 · 已保留目标、动作模式和有氧约束")
    return revised


def start(store, key, workout, p):
    reasons = can_train(p, store.logs(key), store.workspace(key))
    if reasons:
        raise ValueError("；".join(reasons))
    w = deepcopy(workout)
    w.update(status="in_progress", started_at=time.time(), version=1, warmup_done=False, paused_seconds=0)
    with store.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        rows = [json.loads(r[0]) for r in con.execute("SELECT body FROM workouts WHERE profile_id=?", (key,))]
        if any(x["status"] in ("in_progress", "paused") for x in rows):
            raise ValueError("已有训练进行中，请继续或结束该次训练。")
        current = con.execute("SELECT body FROM workspaces WHERE profile_id=?", (key,)).fetchone()
        ws = json.loads(current[0]) if current else {}
        current_profile = store.profiles().get(key)
        if not current_profile or can_train(Profile(**current_profile), store.logs(key), ws):
            raise ValueError("当前身体情况或训练状态已变化，请刷新确认后再开始。")
        scheduled = next((s for s in ws.get("program", {}).get("sessions", []) if s["id"] == w["source_id"]), None)
        if scheduled is None or scheduled.get("completed") or ws.get("program", {}).get("revision") != w.get("source_revision"):
            raise ValueError("计划已变化，请刷新后重新开始。")
        from .programming_v6 import profile_signature, FOCUS_GROUPS
        from .catalog_v6 import filter_catalog
        if w.get("engine_version",0)>=6:
            if w.get("profile_signature")!=profile_signature(Profile(**current_profile)):
                raise ValueError("档案条件已改变，请重新生成本次训练。")
            allowed=filter_catalog(CATALOG,w["equipment"],w.get("gym_resources"))
            if any(i["exercise_id"] not in allowed for i in w["items"]):raise ValueError("动作不符合当前器材清单。")
        if w.get("session_type") in ("strength", "mixed"):
            for previous in store.logs(key):
                if previous.get("type") in ("strength", "mixed") and 0 <= (local_today() - date.fromisoformat(previous["day"])).days < 2:
                    focus = w.get("focus", "full")
                    if FOCUS_GROUPS.get(focus,FOCUS_GROUPS["full"]) & FOCUS_GROUPS.get(previous.get("focus","full"),FOCUS_GROUPS["full"]):
                        raise ValueError("与最近同部位力量训练不足一个完整恢复日，请等到合适日期，或问教练把本次改为恢复活动。")
        con.execute("INSERT INTO workouts VALUES (?,?,?)", (w["id"], key, json.dumps(w, ensure_ascii=False)))
    return w


def mutate(store, key, workout_id, version, action, **args):
    with store.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT body FROM workouts WHERE id=? AND profile_id=?", (workout_id, key)).fetchone()
        if not row:
            raise ValueError("训练记录不存在")
        w = json.loads(row[0])
        if w["version"] != version:
            raise ValueError("训练记录已更新，请刷新后操作，避免重复记录。")
        if w["status"] not in ("in_progress", "paused"):
            raise ValueError("这次训练已结束")
        if w["status"] == "paused" and action not in ("resume", "finish"):
            raise ValueError("训练已暂停，请先继续。")
        if action in ("record", "record_card", "save_sets", "set_completed", "replace"):
            profile = store.profiles().get(key)
            reasons = can_train(Profile(**profile), store.logs(key), store.workspace(key)) if profile else ["档案不存在"]
            if reasons:
                raise ValueError("；".join(reasons))
        if action == "set_completed":
            if not w.get("warmup_done"):raise ValueError("请先完成热身。")
            movement=next((i for i in w["items"] if i["id"]==args.get("item_id")),None)
            s=next((s for s in movement["sets"] if s["id"]==args.get("set_id")),None) if movement else None
            completed=args.get("completed")
            if s is None or s["status"] not in ("pending","done","checked"):raise ValueError("这组训练已调整，请刷新后重试。")
            if type(completed) is not bool:raise ValueError("完成状态不合法。")
            if completed and s["status"]=="pending":
                previous=s.pop("completion_backup",None)
                if previous:s.update(previous)
                else:s.update(status="checked",actual=None,weight=None,rir=None)
                s["recorded_at"]=time.time()
                if not CATALOG[movement["exercise_id"]]["timed"]:
                    w.update(rest_until=time.time()+s["rest"],rest_set_id=s["id"])
            elif not completed and s["status"] in ("done","checked"):
                s["completion_backup"]={field:s.get(field) for field in ("status","actual","weight","rir")}
                s.update(status="pending",actual=None,weight=None,rir=None)
                s.pop("recorded_at",None)
                if w.get("rest_set_id")==s["id"]:
                    w["rest_until"]=0;w.pop("rest_set_id",None)
            w["last_item_id"]=movement["id"]
        elif action == "save_sets":
            if not w.get("warmup_done"):raise ValueError("请先完成热身。")
            movement=next((i for i in w["items"] if i["id"]==args.get("item_id")),None)
            if movement is None:raise ValueError("动作不存在。")
            editable={s["id"]:s for s in movement["sets"] if s["status"] in ("pending","done","checked")}
            records=args.get("records")
            if not isinstance(records,list) or not records:raise ValueError("请填写训练记录。")
            seen=set();updates=[]
            limit=5400 if CATALOG[movement["exercise_id"]]["timed"] else 100
            for record in records:
                sid=record.get("id")
                if sid not in editable or sid in seen:raise ValueError("组记录已变化，请重新打开。")
                seen.add(sid)
                value,weight,completed=record.get("actual"),record.get("weight"),record.get("completed",False)
                if value is not None and (type(value) is not int or not 1<=value<=limit):raise ValueError("次数或时长不合法。")
                if weight is not None and (type(weight) not in (int,float) or not math.isfinite(weight) or not 0<=weight<=300):raise ValueError("重量不合法。")
                if type(completed) is not bool:raise ValueError("完成状态不合法。")
                rir=record.get("rir")
                if rir is not None and (type(rir) is not int or not 0<=rir<=5):raise ValueError("余力不合法。")
                status="done" if value is not None else "checked" if completed else "pending"
                updates.append((editable[sid],dict(status=status,actual=value,weight=weight if status!="pending" else None,rir=rir if status=="done" else None)))
            for s,update in updates:
                s.pop("completion_backup",None)
                s.update(update)
                if s["status"]!="pending":s["recorded_at"]=time.time()
                else:s.pop("recorded_at",None)
            w["last_item_id"]=movement["id"]
            w["history"].append("更新"+movement["name"]+"的训练记录")
        elif action == "record_card":
            if not w.get("warmup_done"):raise ValueError("请先确认已完成热身。")
            movement=next((i for i in w["items"] if i["id"]==args["item_id"]),None)
            if movement is None:raise ValueError("动作卡片不存在。")
            pending=[s for s in movement["sets"] if s["status"]=="pending"]
            if not pending:raise ValueError("这个动作已记录，不能重复打卡。")
            values=args.get("actuals",[])
            if not isinstance(values,list) or len(values)>len(pending):raise ValueError("实际记录组数超过剩余组数。")
            limit=5400 if CATALOG[movement["exercise_id"]]["timed"] else 100
            if any(type(v) is not int or not 1<=v<=limit for v in values):raise ValueError("实际次数或秒数不合法。")
            weight=args.get("weight",0);rir=args.get("rir")
            if not isinstance(weight,(int,float)) or not math.isfinite(weight) or not 0<=weight<=300:raise ValueError("负荷数值不合法。")
            if rir is not None and (type(rir) is not int or not 0<=rir<=5):raise ValueError("余力数值不合法。")
            selected=pending[:len(values)] if values else pending
            for n,s in enumerate(selected):
                s.pop("completion_backup",None)
                s.update(status="done" if values else "checked",actual=values[n] if values else None,
                         weight=weight,rir=rir if values and n==len(selected)-1 else None,recorded_at=time.time())
            w["last_item_id"]=movement["id"]
            w["history"].append(movement["name"]+f'记录{len(selected)}组'+("（仅完成打卡，未记录次数）" if not values else ""))
        elif action == "undo_card":
            movement=next((i for i in w["items"] if i["id"]==args["item_id"]),None)
            if movement is None:raise ValueError("动作卡片不存在。")
            for s in movement["sets"]:
                if s["status"]=="checked":
                    s.pop("completion_backup",None)
                    for field in ("actual","weight","rir","recorded_at"):s.pop(field,None)
                    s["status"]="pending"
        elif action == "skip_card":
            movement=next((i for i in w["items"] if i["id"]==args["item_id"]),None)
            if movement is None:raise ValueError("动作卡片不存在。")
            for s in movement["sets"]:
                if s["status"]=="pending":s.update(status="skipped",note="本次主动跳过剩余组")
        elif action in ("record", "skip", "replace"):
            if action == "record" and not w.get("warmup_done", True):
                raise ValueError("请先完成热身，再记录正式训练组。")
            i = next(x for x in w["items"] if x["id"] == args["item_id"])
            if action == "replace":
                target = args["exercise_id"]
                if target not in [e["id"] for e in alternatives(i["exercise_id"], w["equipment"])]:
                    raise ValueError("该替代不匹配当前器材与动作模式")
                from .catalog_v6 import filter_catalog
                if target not in filter_catalog(CATALOG,w["equipment"],w.get("gym_resources")):
                    raise ValueError("替代动作不符合本次可用器材清单。")
                pending = [s for s in i["sets"] if s["status"] == "pending"]
                if not pending:
                    raise ValueError("此动作已无待完成组")
                replacement = item(target, len(pending), pending[0]["target"], pending[0]["rest"])
                replacement.update(warmup_minutes=i.get("warmup_minutes",w.get("warmup_minutes",6)),ramp_seconds=i.get("ramp_seconds",0),rir=i.get("rir","保留余力"))
                for s in pending:
                    s["status"] = "replaced"
                w["items"].insert(w["items"].index(i) + 1, replacement)
                while estimate(w["items"])>w["budget"] and len(replacement["sets"])>1:replacement["sets"].pop()
                if estimate(w["items"])>w["budget"]:raise ValueError("替换后超出本次时间预算，请换一个动作或跳过剩余组。")
                w["history"].append(f'{i["name"]}剩余{len(pending)}组 → {replacement["name"]}')
            else:
                s = next(x for x in i["sets"] if x["id"] == args["set_id"])
                if s["status"] != "pending":
                    raise ValueError("这组已处理")
                if action == "record":
                    value, weight = args["actual"], args.get("weight", 0)
                    upper = 5400 if CATALOG[i["exercise_id"]]["timed"] else 100
                    if type(value) is not int or not 1 <= value <= upper or not isinstance(weight, (int, float)) or not math.isfinite(weight) or not 0 <= weight <= 300:
                        raise ValueError("实际次数、时长或重量不合法")
                    rir = args.get("rir")
                    if rir is not None and (type(rir) is not int or not 0 <= rir <= 5):
                        raise ValueError("余力请选择0–5次或不确定")
                    s.pop("completion_backup",None)
                    s.update(status="done", actual=value, weight=weight, rir=rir, recorded_at=time.time())
                    w["last_item_id"] = i["id"]
                    w["rest_until"] = time.time() + s["rest"]
                else:
                    s.update(status="skipped", note=args.get("note", "主动跳过")[:200])
        elif action == "warmup":
            w["warmup_done"] = True
        elif action == "pause":
            w.update(status="paused", pause_at=time.time(), rest_remaining=max(0, w.get("rest_until", 0) - time.time()), rest_until=0)
        elif action == "resume":
            if w["status"] != "paused":
                raise ValueError("这次训练没有暂停。")
            w["paused_seconds"] = w.get("paused_seconds", 0) + time.time() - w["pause_at"]
            w.update(status="in_progress", rest_until=time.time() + w.pop("rest_remaining", 0))
            w.pop("pause_at", None)
        elif action == "rest":
            seconds = args["seconds"]
            if type(seconds) is not int or not 0 <= seconds <= 600:
                raise ValueError("休息时间不合法")
            w["rest_until"] = time.time() + seconds
            w.pop("rest_set_id",None)
        elif action == "finish":
            minutes, fatigue = args["minutes"], args["fatigue"]
            if type(minutes) is not int or not 0 <= minutes <= 300 or type(fatigue) is not int or not 0 <= fatigue <= 10:
                raise ValueError("时长或感受数值不合法")
            incomplete = any(s["status"] in ("pending", "skipped") for i in w["items"] for s in i["sets"])
            w.update(status="ended_early" if incomplete else "completed", completed_on=local_today().isoformat(),
                     actual_minutes=minutes, fatigue=fatigue, pain=bool(args.get("pain")), note=args.get("note", "")[:500], rest_until=0)
            row = con.execute("SELECT body FROM workspaces WHERE profile_id=?", (key,)).fetchone()
            ws = json.loads(row[0]) if row else {}
            for session in ws.get("program", {}).get("sessions", []):
                if session["id"] == w["source_id"]:
                    session.update(completed=True, completed_on=w["completed_on"], actual_minutes=minutes)
            if ws.get("program"):
                ws["program"]["revision"] = uuid4().hex
            ws.pop("pending", None)
            ws.pop("training_draft", None)
            if w["pain"]:
                ws["paused"] = "本次训练报告了不适，请先获得适当评估。"
            con.execute("INSERT OR REPLACE INTO workspaces VALUES (?,?)", (key, json.dumps(ws, ensure_ascii=False)))
        else:
            raise ValueError("未知训练操作")
        w["version"] += 1
        con.execute("UPDATE workouts SET body=? WHERE id=? AND profile_id=?", (json.dumps(w, ensure_ascii=False), workout_id, key))
    return w


def facts(w):
    rows = []
    for i in w["items"]:
        done = [s for s in i["sets"] if s["status"] in ("done","checked")]
        if done:
            rows.append({"动作": i["name"], "完成组": len(done), "实际": [s["actual"] for s in done],
                         "单位": "秒" if CATALOG[i["exercise_id"]]["timed"] else "次", "公斤": [s.get("weight",0) for s in done], "未记次数组":sum(s.get("actual") is None for s in done),
                         "负荷含义":"单只哑铃" if CATALOG[i["exercise_id"]]["equipment"]=="哑铃" else "杠铃总重" if CATALOG[i["exercise_id"]]["equipment"]=="杠铃" else "器械标示" if CATALOG[i["exercise_id"]]["equipment"]=="固定器械" else "徒手"})
    return rows


def local_review(w):
    rows = facts(w)
    count = sum(x["完成组"] for x in rows)
    planned = sum(s["status"] != "replaced" for i in w["items"] for s in i["sets"])
    observations = []
    for movement in w["items"]:
        completed = [s for s in movement["sets"] if s["status"] in ("done","checked")]
        if completed:
            unit = "秒" if CATALOG[movement["exercise_id"]]["timed"] else "次"
            actual = "、".join(str(s["actual"]) if s.get("actual") is not None else "未记次数" for s in completed)
            observations.append(f'- {movement["name"]}：完成{len(completed)}组，分别为{actual}{unit}。')
            below = sum(s.get("actual") is not None and s["actual"] < s["target"] for s in completed)
            if below:
                observations.append(f'  其中{below}组少于原目标，下次先保持动作控制，必要时使用教学里的降低难度版本。')
    if w.get("pain"):
        next_step = "已暂停训练入口。先处理不适，不根据本次表现增加负荷。"
    elif w.get("fatigue", 0) >= 7:
        next_step = "本次感受较吃力。下一次基础草案会减少相同动作的组数，不自动增加重量。"
    else:
        next_step = "先保持可控制的负重与动作，继续记录。一次记录不足以判断长期进步。"
    summary = f'这次完成{count}/{planned}组，实际记录{w.get("actual_minutes", 0)}分钟。'
    if not count:
        summary += " 尚未留下实际动作组，不能据此判断训练能力。"
    return summary + ("\n\n" + "\n".join(observations) if observations else "") + "\n\n下一次：" + next_step
