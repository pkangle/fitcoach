"""乒乓球页：规则科普、技术教学与动作检测、器材、训练、比赛记录、技术打卡、术语。"""
import time

import pandas as pd
import streamlit as st

from .domain import local_today
from .pingpong import (EQUIPMENT, GLOSSARY, KNOWLEDGE, LEVELS, MINUTE_CHOICES, READY_MADE, SOURCES,
                       TECHNIQUES, completed_sets, drill_timeline, focus_winrates, match_stats, parse_games,
                       phase_at, practice_heatmap, practice_stats, technique_totals, video_search, weekly_plan)
from .ui import context, remember

TECH_BY_ID = {item["id"]: item for item in TECHNIQUES}


def _technique_name(tid):
    item = TECH_BY_ID.get(tid)
    return f'{item["name"]} · {item["level"]}' if item else str(tid)


def _knowledge_tab():
    st.caption("比赛规则与基本功原理，按“知道什么、为什么”整理；细则以赛事规程为准。")
    for item in KNOWLEDGE:
        with st.expander(item["title"], icon=":material/menu_book:"):
            for point in item["points"]:
                st.write("· " + point)
            st.caption("边界：" + item["limit"])
    with st.expander("资料来源", icon=":material/link:"):
        for source in SOURCES:
            st.markdown(f'**[{source["title"]}]({source["url"]})**')
            st.caption(source["note"])


def _technique_tab():
    _technique_points()


def _technique_points():
    levels = ["全部"] + LEVELS
    picked_level = st.segmented_control("按水平筛选", levels, default="全部", key="pp_level") or "全部"
    items = [t for t in TECHNIQUES if picked_level == "全部" or t["level"] == picked_level]
    if not items:
        st.caption("这个水平暂时没有单独列出的技术，先看入门部分。")
        return
    picked = st.selectbox("选择技术", [t["id"] for t in items], format_func=_technique_name, key="pp_technique")
    item = next(t for t in items if t["id"] == picked)
    st.subheader(item["name"])
    st.caption(item["goal"])
    a, b = st.columns(2)
    with a:
        st.markdown("**动作要点**")
        for point in item["points"]:
            st.write("· " + point)
        st.markdown("**常见错误**")
        for error in item["errors"]:
            st.write("· " + error)
    with b:
        st.markdown("**怎么练**")
        for drill in item["drills"]:
            st.write("· " + drill)
        st.link_button("在 B 站找这个技术的教学视频", video_search(item["video"]), icon=":material/play_circle:")
        st.caption("外部视频由平台提供，本项目不转存，也不保证每条都适合你的水平。")


def _heatmap_html(columns):
    cells = []
    for column in columns:
        for cell in column:
            if cell is None:
                cells.append('<div class="pp-cell pp-empty"></div>')
            else:
                level = min(4, cell["count"])
                cells.append(f'<div class="pp-cell pp-{level}" title="{cell["day"]} · 练了 {cell["count"]} 次"></div>')
    return (f'<div class="pp-heat" style="grid-template-columns:repeat({len(columns)},14px)">{"".join(cells)}</div>'
            '<style>.pp-heat{display:grid;grid-template-rows:repeat(7,14px);grid-auto-flow:column;gap:3px}'
            '.pp-cell{background:#eceee5;border-radius:3px}.pp-cell.pp-1{background:#d7e5c6}'
            '.pp-cell.pp-2{background:#aac78f}.pp-cell.pp-3{background:#7ea763}.pp-cell.pp-4{background:#527247}'
            '.pp-cell.pp-empty{background:transparent}</style>')


def _csv(frame):
    return frame.to_csv(index=False).encode("utf-8-sig")


def _equipment_group(group_id):
    group = next((item for item in EQUIPMENT if item.get("id") == group_id), None)
    if not group:
        return
    if group.get("hint"):
        st.caption(group["hint"])
    for item in group["items"]:
        with st.container(border=True, gap="xsmall"):
            with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.write("**" + item["name"] + "**")
                st.caption(item["price"])
            st.caption("适合：" + item["fit"])
            st.write(item["note"])


def _equipment_tab(store, key):
    st.caption("价格是常见区间，随渠道和时间变化；先练动作，再升级器材。")
    blade, rubber, accessory, mine = st.tabs(["底板", "胶皮", "配件", "我的配置"])
    with blade:
        _equipment_group("blade")
    with rubber:
        with st.expander(READY_MADE["title"], icon=":material/info:"):
            st.write(READY_MADE["summary"])
            for reason in READY_MADE["reasons"]:
                st.write("· " + reason)
            st.caption(READY_MADE["alternative"])
            st.caption(READY_MADE["exception"])
        _equipment_group("rubber")
    with accessory:
        _equipment_group("accessory")
    with mine:
        _gear_section(store, key)


def _gear_section(store, key):
    st.caption("记录当前配置和感受，换器材或换胶皮后能对照回看。")
    with st.form("pp_gear_form"):
        cols = st.columns([2, 2, 2, 1])
        blade = cols[0].text_input("底板", max_chars=40, placeholder="例如 银河 U2", key="pp_gear_blade")
        forehand = cols[1].text_input("正手胶皮", max_chars=40, placeholder="例如 Tenergy 05", key="pp_gear_forehand")
        backhand = cols[2].text_input("反手胶皮", max_chars=40, placeholder="例如 Tenergy 64", key="pp_gear_backhand")
        day = cols[3].date_input("开始使用", local_today(), max_value=local_today(), key="pp_gear_day")
        note = st.text_input("感受（选填）", max_chars=200, key="pp_gear_note")
        if st.form_submit_button("记录配置", type="primary"):
            try:
                store.save_gear(key, {"day": day.isoformat(), "blade": blade, "forehand": forehand,
                                      "backhand": backhand, "note": note})
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
    records = store.gear(key)
    if not records:
        st.caption("还没有配置记录。至少填一件器材就能保存。")
        return
    frame = pd.DataFrame([{"开始使用": item["day"], "底板": item["blade"], "正手": item["forehand"],
                           "反手": item["backhand"], "感受": item.get("note", "")} for item in records])
    st.dataframe(frame, hide_index=True, width="stretch")
    st.download_button("导出配置记录 CSV", _csv(frame), "pingpong-gear.csv", "text/csv", key="pp_gear_csv")
    with st.expander("删除某条记录", icon=":material/delete:"):
        for item in records[:10]:
            label = f'{item["day"]} · {item["blade"] or "未填底板"}'
            if st.button("删除 " + label, key="pp_gear_del_" + item["id"]):
                store.delete_gear(key, item["id"])
                st.rerun()


def _plan_section(store, key, ws):
    st.caption("按水平和每周次数排一周内容；计划只做学习框架，不替代教练现场纠正。")
    left, mid, right = st.columns([1, 1, 1])
    level = left.selectbox("当前水平", LEVELS, index=0, key="pp_plan_level")
    days = mid.slider("每周训练次数", 1, 5, 2, key="pp_plan_days")
    minutes = right.selectbox("每次时长（分钟）", MINUTE_CHOICES, index=2, key="pp_plan_minutes")
    try:
        plan = weekly_plan(level, days, minutes)
    except ValueError as exc:
        st.warning(str(exc))
        return
    st.caption(f'每周 {plan["days"]} 次 · 共 {plan["total_minutes"]} 分钟')
    for session in plan["sessions"]:
        with st.container(border=True):
            st.subheader(session["title"])
            st.caption(f'第 {session["day_index"] + 1} 次 · {session["minutes"]} 分钟 · 器材：' + "、".join(session["equipment"]))
            for block in session["blocks"]:
                st.write(f'**{block["minutes"]} 分钟 · {block["name"]}**：{block["detail"]}')
            st.caption("今天只盯一件事：" + session["points"][0])
    for note in plan["notes"]:
        st.caption("· " + note)
    saved = ws.get("pingpong_plan")
    with st.container(horizontal=True):
        if st.button("保存为我的乒乓球计划", type="primary", key="pp_save_plan"):
            latest = store.workspace(key)
            latest["pingpong_plan"] = plan
            remember(store, key, latest)
            st.toast("已保存乒乓球计划")
            st.rerun()
        if saved and st.button("清除已保存的计划", key="pp_clear_plan"):
            latest = store.workspace(key)
            latest.pop("pingpong_plan", None)
            remember(store, key, latest)
            st.rerun()
    if saved:
        st.divider()
        st.subheader("已保存的计划")
        st.caption(f'{saved.get("level", "")} · 每周 {saved.get("days", "")} 次 · 每次 {saved.get("minutes", "")} 分钟')
        for session in saved.get("sessions", []):
            with st.container(border=True, gap="xsmall"):
                st.write("**" + session["title"] + "**")
                st.caption(" · ".join(f'{b["minutes"]}′ {b["name"]}' for b in session["blocks"]))


def _elapsed(state):
    now = time.time()
    paused = state["paused_total"] + (now - state["paused_at"] if state.get("paused_at") else 0.0)
    return max(0.0, now - state["started"] - paused)


def _record_timer(store, key, state, elapsed):
    timeline = state["timeline"]
    sets_done = completed_sets(timeline, elapsed)
    if sets_done <= 0:
        return False
    minutes = max(1, round(elapsed / 60))
    store.save_drill(key, {"technique": state["technique"], "sets": sets_done, "balls": timeline["balls"],
                           "minutes": minutes, "note": "多球计时完成", "source": "计时器"})
    state["recorded"] = True
    st.session_state.pp_timer = state
    return True


@st.fragment(run_every="1s")
def _timer_fragment(store, key):
    state = st.session_state.get("pp_timer")
    if not state:
        return
    timeline = state["timeline"]
    total = timeline["total_seconds"]
    elapsed = _elapsed(state)
    phase = phase_at(timeline, elapsed)
    if phase is None:
        if not state.get("recorded"):
            _record_timer(store, key, state, total)
            st.session_state.pp_timer = state
        st.success(f'完成 {timeline["sets"]} 组，已记录到「技术打卡」。')
        if st.button("关闭计时器", key="pp_timer_close"):
            st.session_state.pop("pp_timer", None)
            st.rerun(scope="app")
        return
    label = "练球" if phase["kind"] == "work" else "休息"
    remain = max(0.0, phase["end"] - elapsed)
    st.progress(min(1.0, elapsed / total), text=f'{label} · 第 {phase["set"]}/{timeline["sets"]} 组 · 剩余 {int(remain) + 1} 秒')
    st.caption(f'{_technique_name(state["technique"])} · 每组 {timeline["balls"]} 球 · 组间 {int(timeline["rest_seconds"])} 秒')
    with st.container(horizontal=True):
        paused = bool(state.get("paused_at"))
        if st.button("继续" if paused else "暂停", key="pp_timer_pause"):
            if paused:
                state["paused_total"] += time.time() - state["paused_at"]
                state["paused_at"] = None
            else:
                state["paused_at"] = time.time()
            st.session_state.pp_timer = state
            st.rerun(scope="fragment")
        if st.button("结束并记录", key="pp_timer_stop"):
            if _record_timer(store, key, state, elapsed):
                st.session_state.pop("pp_timer", None)
                st.rerun(scope="app")
            else:
                st.warning("还没有完成一组，未记录。")


def _timer_section(store, key):
    if "pp_timer" in st.session_state:
        _timer_fragment(store, key)
        return
    with st.container(border=True):
        st.markdown("**多球计时器**")
        st.caption("按组练球、组间自动休息；结束或计时完成后写入「技术打卡」。")
        cols = st.columns(4)
        technique = cols[0].selectbox("练习技术", list(TECH_BY_ID), format_func=_technique_name, key="pp_timer_technique")
        sets = cols[1].number_input("组数", 1, 20, 4, key="pp_timer_sets")
        balls = cols[2].number_input("每组球数", 5, 200, 30, step=5, key="pp_timer_balls")
        per = cols[3].number_input("每球秒数", 1.0, 10.0, 3.0, step=0.5, key="pp_timer_per")
        rest = st.number_input("组间休息（秒）", 0, 300, 45, step=15, key="pp_timer_rest")
        if st.button("开始计时", type="primary", key="pp_timer_start"):
            try:
                timeline = drill_timeline(int(sets), int(balls), float(per), int(rest))
            except ValueError as exc:
                st.warning(str(exc))
            else:
                st.session_state.pp_timer = {"technique": technique, "timeline": timeline,
                                             "started": time.time(), "paused_total": 0.0,
                                             "paused_at": None, "recorded": False}
                st.rerun()


def _training_tab(store, key, ws):
    plan_tab, timer_tab = st.tabs(["周计划", "多球计时器"])
    with plan_tab:
        _plan_section(store, key, ws)
    with timer_tab:
        _timer_section(store, key)


def _match_tab(store, key):
    matches = store.matches(key)
    stats = match_stats(matches)
    a, b, c, d = st.columns(4, wrap=False)
    a.metric("比赛场次", f'{stats["played"]}', border=True)
    b.metric("胜率", f'{stats["win_rate"] * 100:.0f}%' if stats["win_rate"] is not None else "—", border=True)
    c.metric("胜负局", f'{sum(m.get("won_games", 0) for m in matches)}:{sum(m.get("lost_games", 0) for m in matches)}', border=True)
    d.metric("最近 5 场", " ".join("胜" if won else "负" for won in stats["recent"]) or "—", border=True)
    if matches:
        table = pd.DataFrame([{"日期": item["day"], "对手": item.get("opponent", ""),
                               "我方": item.get("won_games", 0), "对方": item.get("lost_games", 0),
                               "结果": "胜" if item.get("won") else "负",
                               "想练的技术": _technique_name(item["focus"]) if item.get("focus") else "",
                               "备注": item.get("note", "")} for item in matches])
        st.download_button("导出比赛记录 CSV", _csv(table), "pingpong-matches.csv", "text/csv", key="pp_match_csv")
    with st.form("pp_match_form"):
        cols = st.columns([1, 1, 2])
        day = cols[0].date_input("日期", local_today(), max_value=local_today(), key="pp_match_day")
        opponent = cols[1].text_input("对手（选填）", max_chars=30, key="pp_match_opponent")
        score = cols[2].text_input("局分", placeholder="11-8 9-11 11-6", max_chars=100, key="pp_match_score")
        cols = st.columns([2, 2])
        focus = cols[0].selectbox("本场想练的技术（选填）", [""] + list(TECH_BY_ID),
                                  format_func=lambda tid: "不限" if not tid else _technique_name(tid), key="pp_match_focus")
        note = cols[1].text_input("备注（选填）", max_chars=200, key="pp_match_note")
        if st.form_submit_button("保存比赛", type="primary"):
            try:
                games = parse_games(score)
                store.save_match(key, {"day": day.isoformat(), "opponent": opponent, "games": games,
                                       "focus": focus, "note": note})
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
    if not matches:
        st.caption("还没有比赛记录。填一局比分就能开始累计。")
        return
    st.subheader("最近比赛")
    for match in matches[:10]:
        with st.container(border=True, gap="xsmall"):
            with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.write(("**胜** · " if match.get("won") else "**负** · ") + (match.get("opponent") or "未填对手"))
                st.caption(f'{match["day"]} · {match.get("won_games", 0)}:{match.get("lost_games", 0)}')
            st.caption(" ".join(f'{game["me"]}-{game["opp"]}' for game in match.get("games", [])))
            if match.get("focus"):
                st.caption("想练：" + _technique_name(match["focus"]))
            if match.get("note"):
                st.write(match["note"])
            if st.button("删除", key="pp_match_del_" + match["id"]):
                store.delete_match(key, match["id"])
                st.rerun()
    rates = focus_winrates(matches)
    if rates:
        st.subheader("按“想练的技术”看胜率")
        st.dataframe(pd.DataFrame([{"技术": item["name"], "场次": item["played"], "胜": item["won"],
                                    "胜率": f'{item["rate"] * 100:.0f}%'} for item in rates]),
                     hide_index=True, width="stretch")
        st.caption("只统计填了“本场想练的技术”的比赛；场次少时只作参考，不代表技术好坏。")


def _practice_tab(store, key):
    drills = store.drills(key)
    stats = practice_stats(drills, local_today())
    a, b, c = st.columns(3, wrap=False)
    a.metric("本周练习", f'{stats["week_count"]} 次', border=True)
    b.metric("本周时长", f'{stats["week_minutes"]} 分钟', border=True)
    c.metric("累计练习", f'{stats["total_count"]} 次', border=True)
    if stats["stale"]:
        st.info("超过 14 天没练或还没开始：" + "、".join(item["name"] for item in stats["stale"][:5]))
    with st.form("pp_drill_form"):
        cols = st.columns([2, 1, 1, 1])
        technique = cols[0].selectbox("技术", list(TECH_BY_ID), format_func=_technique_name, key="pp_drill_technique")
        sets = cols[1].number_input("组数", 1, 60, 4, key="pp_drill_sets")
        minutes = cols[2].number_input("分钟", 1, 300, 20, key="pp_drill_minutes")
        balls = cols[3].number_input("每组球数（选填）", 0, 2000, 0, step=5, key="pp_drill_balls")
        note = st.text_input("备注（选填）", max_chars=200, key="pp_drill_note")
        if st.form_submit_button("记录练习", type="primary"):
            try:
                store.save_drill(key, {"technique": technique, "sets": int(sets), "minutes": int(minutes),
                                       "balls": int(balls), "note": note, "source": "手动"})
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
    if not drills:
        st.caption("还没有练习记录。多球计时器完成后会自动记一条。")
        return
    st.subheader("最近 8 周打卡")
    st.html(_heatmap_html(practice_heatmap(drills, 8, local_today())))
    st.caption("颜色越深表示当天练得越多；空白是没有记录的那一天。")
    totals = technique_totals(drills)
    st.subheader("各技术练习时长（分钟）")
    st.bar_chart(pd.DataFrame(totals).set_index("name")[["minutes"]], height=200)
    table = pd.DataFrame([{"日期": item["day"], "技术": _technique_name(item.get("technique")),
                           "组数": item.get("sets", 0), "每组球数": item.get("balls", 0),
                           "分钟": item.get("minutes", 0), "来源": item.get("source", "手动"),
                           "备注": item.get("note", "")} for item in drills])
    st.download_button("导出练习记录 CSV", _csv(table), "pingpong-drills.csv", "text/csv", key="pp_drill_csv")
    st.subheader("最近练习")
    for drill in drills[:12]:
        with st.container(border=True, gap="xsmall"):
            with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.write("**" + _technique_name(drill.get("technique")) + "**")
                st.caption(f'{drill["day"]} · {drill["sets"]} 组 · {drill["minutes"]} 分钟 · {drill.get("source", "手动")}')
            if drill.get("note"):
                st.write(drill["note"])
            if st.button("删除", key="pp_drill_del_" + drill["id"]):
                store.delete_drill(key, drill["id"])
                st.rerun()


def _glossary_tab():
    st.caption("看比赛或看教练讲解时最常遇到的词。")
    for term, meaning in GLOSSARY:
        st.write(f"**{term}**：{meaning}")


def pingpong_page():
    store, key, p, ws = context()
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.title("乒乓球")
        st.caption("国球的入门到进阶：规则、技术、器材、训练与比赛")
    tabs = st.tabs(["知识科普", "技术教学", "器材", "训练", "比赛记录", "技术打卡", "术语速查"])
    with tabs[0]:
        _knowledge_tab()
    with tabs[1]:
        _technique_tab()
    with tabs[2]:
        _equipment_tab(store, key)
    with tabs[3]:
        _training_tab(store, key, ws)
    with tabs[4]:
        _match_tab(store, key)
    with tabs[5]:
        _practice_tab(store, key)
    with tabs[6]:
        _glossary_tab()
