"""用真实记录生成四个连续 7 天窗口；AI 只解释已经算出的数字。"""
from datetime import date, timedelta

from .calories import weight_trend
from .exercises import CATALOG
from .llm import structured_coach


def progress_snapshot(logs, workouts, measurements, intakes, complete_days, today):
    start = today - timedelta(days=27)
    weeks = []
    for n in range(4):
        first = start + timedelta(days=7 * n)
        last = first + timedelta(days=6)
        weeks.append({"start": first.isoformat(), "end": last.isoformat(),
                      "sessions": 0, "minutes": 0, "strength_sets": 0,
                      "complete_food_days": 0})

    # Store.logs 已合并新训练与旧打卡；同一训练 ID 只计一次。
    events = {}
    for index, row in enumerate(logs):
        try:
            day = date.fromisoformat(row["day"])
        except (KeyError, TypeError, ValueError):
            continue
        if start <= day <= today:
            events[(row["day"], row.get("session_id") or f"legacy-{index}")] = row
    for row in events.values():
        index = (date.fromisoformat(row["day"]) - start).days // 7
        weeks[index]["sessions"] += 1
        weeks[index]["minutes"] += max(0, int(row.get("minutes") or 0))

    for workout in workouts:
        if workout.get("status") not in ("completed", "ended_early"):
            continue
        try:
            day = date.fromisoformat(workout["completed_on"])
        except (KeyError, TypeError, ValueError):
            continue
        if not start <= day <= today:
            continue
        index = (day - start).days // 7
        for item in workout.get("items", []):
            exercise = CATALOG.get(item.get("exercise_id"), {})
            if not exercise or exercise.get("timed"):
                continue
            weeks[index]["strength_sets"] += sum(
                group.get("status") in ("done", "checked") for group in item.get("sets", []))

    intake_days = {row.get("day") for row in intakes if not row.get("void")}
    for day_text in set(complete_days) & intake_days:
        try:
            day = date.fromisoformat(day_text)
        except (TypeError, ValueError):
            continue
        if start <= day <= today:
            weeks[(day - start).days // 7]["complete_food_days"] += 1

    weight = weight_trend(measurements, today)
    return {"weeks": weeks, "weight": weight,
            "totals": {"sessions": sum(w["sessions"] for w in weeks),
                       "minutes": sum(w["minutes"] for w in weeks),
                       "strength_sets": sum(w["strength_sets"] for w in weeks),
                       "complete_food_days": sum(w["complete_food_days"] for w in weeks)},
            "limits": "训练只统计已保存的记录；组数含仅打卡组，不代表训练重量或强度。饮食只计已确认完整且有摄入记录的日期。体重需前后两周各至少三次实测才比较均值。"}


def local_progress_note(snapshot):
    weeks = snapshot["weeks"]
    recent, previous = weeks[-1], weeks[-2]
    if snapshot["totals"]["sessions"] == 0:
        return "近四周还没有已完成的训练记录。完成训练后，这里会显示频率和时长变化。"
    text = f'最近7天记录了{recent["sessions"]}次训练、{recent["minutes"]}分钟；此前7天为{previous["sessions"]}次、{previous["minutes"]}分钟。'
    if previous["sessions"] == 0:
        text += "此前一周没有记录，暂不判断频率趋势。"
    elif recent["sessions"] > previous["sessions"]:
        text += "记录次数增加。"
    elif recent["sessions"] < previous["sessions"]:
        text += "记录次数减少；先核对是否有漏记或临时调整。"
    else:
        text += "记录次数持平。"
    return text


def ai_progress_note(snapshot, goal):
    """只发送汇总数字，不发送姓名、逐条餐食、聊天或原始运动记录。"""
    response, status = structured_coach(
        '你是健身记录复盘助手。仅根据给定汇总输出JSON：'
        '{"observation":"一句有数字依据的观察","next_step":"一条具体可执行的记录或训练建议","caution":"一句数据局限"}。'
        '总共不超过180字。不得补造训练重量、动作次数、热量缺口、体脂变化或疾病判断；'
        '没有足够记录时明确说趋势尚不能判断。不要自动更改训练或饮食目标。',
        {"goal": goal, "weeks": snapshot["weeks"], "weight": snapshot["weight"],
         "totals": snapshot["totals"], "limits": snapshot["limits"]},
    )
    if not isinstance(response, dict):
        return None, status
    fields = ("observation", "next_step", "caution")
    if any(not isinstance(response.get(name), str) or not response[name].strip()
           or len(response[name]) > 220 for name in fields):
        return None, "AI 总结格式不完整，请稍后重试。"
    return {name: response[name].strip() for name in fields}, status
