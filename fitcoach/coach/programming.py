"""目标驱动的教练编排。来源支持原则，具体模板和进阶阈值属于项目实现。"""
from copy import deepcopy
from datetime import date, timedelta
from itertools import combinations
import math

ENGINE_VERSION = 8
SOURCE_IDS = ["ACSM-RT-2026", "NSCA-FREQUENCY", "ACSM-WEIGHT-2024", "WHO-ACTIVITY-2020", "CDC-INTENSITY", "NIDDK-ENERGY"]


def _separated(days):
    return all(min(abs(a-b), 7-abs(a-b)) >= 2 for a, b in combinations(days, 2))


def _spread(days):
    ordered = sorted(days)
    gaps = [((ordered[(i+1) % len(ordered)] - d) % 7) or 7 for i, d in enumerate(ordered)]
    return max(gaps), tuple(ordered)


def select_strength_days(days, desired):
    for n in range(min(desired, len(days)), 0, -1):
        valid = [c for c in combinations(sorted(days), n) if _separated(c)]
        if valid:
            return list(min(valid, key=_spread))
    return []


def _split_schedule(days):
    candidates = []
    for selected in combinations(sorted(days), 4):
        for upper in combinations(selected, 2):
            lower = tuple(d for d in selected if d not in upper)
            if _separated(upper) and _separated(lower):
                candidates.append((_spread(upper)[0] + _spread(lower)[0], selected, upper, lower))
    if not candidates:
        return {}
    _, _, upper, lower = min(candidates)
    return {**{d: "upper" for d in upper}, **{d: "lower" for d in lower}}


def _progress(spec, history, today):
    spec = deepcopy(spec)
    eligible = []
    for w in history:
        if w.get("status") not in ("completed", "ended_early") or w.get("pain") or not w.get("completed_on"):
            continue
        if not 0 <= (today - date.fromisoformat(w["completed_on"])).days <= 13:
            continue
        sets = [s for i in w.get("items", []) if i["exercise_id"] == spec["exercise_id"] for s in i["sets"] if s["status"] == "done"]
        if any(i["exercise_id"] == spec["exercise_id"] for i in w.get("items", [])):
            eligible.append((w, sets))
    eligible.sort(key=lambda pair: (pair[0]["completed_on"], pair[0].get("started_at", 0)), reverse=True)
    if not eligible:
        spec["progress_note"] = "尚无这个动作的实际记录，先找到可控制的难度和重量。"
        return spec
    w, sets = eligible[0]
    if not sets:
        if w.get("fatigue",0)>=7:
            spec["sets"]=max(1,spec["sets"]-1)
            spec["progress_note"]="上次训练反馈较吃力，本次少1组；没有实际次数与重量，不自动加重。"
            return spec
        spec["progress_note"] = "最近一次这个动作没有完成组记录，保持起步难度，不据此进阶。"
        return spec
    if "rep_min" in spec:
        spec["target"]=max(6,min(spec.get("rep_max",12),min(s["target"] for s in sets)))
        spec["rep_min"]=min(spec["rep_min"],spec["target"])
    if w.get("fatigue", 0) >= 7 or any(s["actual"] < s["target"] or s.get("rir") in (0, 1) for s in sets):
        spec["sets"] = max(1, spec["sets"] - 1)
        spec["progress_note"] = f'参考{w["completed_on"]}的实际表现，本次减1组（至少保留1组），不自动加重量。'
        return spec
    # 只对有两次完成事实、明确余力且负重可比的记录推进次数。
    good = []
    for w, sets in eligible[:2]:
        expected = [s for i in w["items"] if i["exercise_id"] == spec["exercise_id"] for s in i["sets"] if s["status"] != "replaced"]
        if sets and len(sets) == len(expected) and w.get("fatigue", 10) <= 6 and all(s["actual"] >= s["target"] for s in sets) and sets[-1].get("rir") is not None and sets[-1]["rir"] >= 2:
            good.append((w, sets))
    from .exercises import CATALOG
    if CATALOG[spec["exercise_id"]].get("limited_resistance"):
        spec["progress_note"]="这项低阻力练习无法量化外部负荷，保持控制，不据此推算增肌负荷。"
        return spec
    if len(good) == 2:
        weights = [{s.get("weight", 0) for s in row[1]} for row in good]
        from .exercises import CATALOG
        weighted = CATALOG[spec["exercise_id"]]["equipment"] in ("哑铃","固定器械","杠铃")
        comparable = not weighted or (len(weights[0]) == len(weights[1]) == 1 and weights[0] == weights[1] and min(weights[0]) > 0)
        if comparable:
            previous_target = min(s["target"] for _, sets in good for s in sets)
            spec["target"] = min(spec.get("rep_max",12), max(spec.get("rep_min",8), previous_target + 1))
            spec["progress_note"] = "最近两次按目标完成且明确保留余力，本次先增加1次（不超过本动作次数上限），组数和重量不因此自动增加。"
            if previous_target >= spec.get("rep_max",12):
                spec["progress_note"] = "连续两次达到次数上限且保留余力。可考虑最小可用幅度调整重量或难度，先确认动作控制；系统不猜测新的公斤数。"
            return spec
    spec["progress_note"] = f'已参考{eligible[0][0]["completed_on"]}记录；目前进阶证据不足，保持起步组次。'
    return spec



from .programming_v6 import goal_policy, week_schedule, session_blueprint, estimate_specs, weekly_summary
