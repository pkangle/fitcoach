import json
import streamlit as st

from coach.domain import local_today
from coach.journey import create_program
from coach.training import active
from coach.ui import context, header, session_title, blocks, reference_panel, remember

store, key, p, ws = context()
plan = ws.get("program", {})
st.title("训练计划")

if plan.get("blocked"):
    for reason in plan["blocked"]:
        st.warning(reason)
else:
    policy = plan.get("prescription", {})
    summary = plan.get("weekly_summary", {})
    st.subheader(policy.get("goal", p.goal) + " · 本周策略")
    st.write(policy.get("strategy", ""))
    with st.container(horizontal=True):
        st.metric("力量训练", f'{summary.get("strength_sessions", 0)} 次', border=True)
        st.metric("计划有氧", f'{summary.get("cardio_minutes", 0)} 分钟', border=True)
        st.metric("单次时间预算", f'{p.minutes} 分钟', border=True)
    st.caption("有氧包括本次计划的单车、椭圆机、跑步或快走，不包含力量组和休息。分化："+policy.get("split","全身"))
    from coach.training_stats import muscle_comparison
    st.subheader("本周期肌群：计划与实际")
    comparison=muscle_comparison(plan,store.workouts(key))
    st.dataframe([{"肌群":r["肌群"],"计划主练组":r["计划主练组"],"辅助参与组":r["计划辅助参与组"],"完成组":r["实际有次数记录组"]+r["实际仅打卡组"]} for r in comparison],hide_index=True,alt="本周期肌群计划和完成组数")
    st.caption("主练组与辅助参与组分别统计。")
    with st.expander("如何理解这份训练量"):
        st.write("新手以学会动作、完成并恢复为起点；有经验者再逐步增加训练量。胸、背、腿、肩和手臂按整周检查，不要求每次把每个部位都练遍。")
        low=[m for m in ("胸","背","腿") if summary.get("muscle_sets",{}).get(m,0)<10]
        if p.goal=="增肌" and low:
            st.caption("当前"+"、".join(low)+"的每周主练量低于约10组的增肌参考量。它是可执行的起步安排；时间、器材或恢复不足时不硬凑组数，也不宣称已达到最大化增肌的训练量。")
        st.caption("选重量：最后几次需要用力，但仍能保持动作并留约2–3次余力。连续两次达到次数上限且恢复良好，再考虑最小幅度加重。单纯完成打卡不会自动加重。")
        st.link_button("ACSM 2026：抗阻训练原则","https://acsm.org/resistance-training-guidelines-update-2026/")
        st.link_button("NSCA：根据经验选择训练频率","https://www.nsca.com/education/articles/kinetic-select/determination-of-resistance-training-frequency/")
    if summary.get("missing_muscles"):st.warning("当前时间安排未覆盖："+"、".join(summary["missing_muscles"])+"。增加合适的训练日或时长后再补齐。")
    if summary.get("moderate_gap_minutes"):
        st.info(f'以本周计划达到中等强度为前提，距离每周150分钟的长期参考还差约{summary["moderate_gap_minutes"]}分钟。先适应本周量，再逐步增加日常快走；轻松恢复活动不算作中等强度。')
    with st.expander("训练量与缺项"):
        st.write(" / ".join(f"{name} {count}组" for name, count in summary.get("pattern_sets", {}).items()))
        st.caption(summary.get("count_note", ""))
        for note in plan.get("notes", []):
            st.write("• " + note)
    with st.container(horizontal=True, horizontal_alignment="distribute"):
        st.badge(f'{plan.get("start", "")} — {plan.get("end", "")}', color="green")
        st.caption(f'{len(plan.get("sessions", []))} 次安排 · {plan.get("weekly_minutes", 0)} 分钟')
    for session in plan.get("sessions", []):
        done = session.get("completed")
        past = session["date"] < local_today().isoformat()
        with st.container(border=True):
            left, right = st.columns([3, 1], vertical_alignment="center")
            with left:
                st.caption(session["date"][5:].replace("-", "/") + "　" + session["day"])
                st.subheader(session_title(session))
                st.caption(f'{session["minutes"]}分钟预算 · 有氧{session.get("cardio_minutes", 0)}分钟 · ' + session.get("aerobic_intensity", ""))
            with right:
                st.badge("已完成" if done else "已过去 · 不用补罚" if past else "待开始", color="green" if done else "gray")
            with st.expander("这一天如何安排"):
                st.write(session.get("reason", ""))
                blocks(session)
                for note in session.get("limits", []):
                    st.caption(note)
    with st.expander("饮食参考与建议依据", icon=":material/restaurant:"):
        n = plan.get("nutrition", {})
        if n:
            from coach.calories import energy_budget
            energy_settings=ws.get("energy_settings",{})
            budget=energy_budget(p,energy_settings.get("ratio") if energy_settings.get("goal")==p.goal else None)
            n["energy_kcal"]=budget["target"]
            st.write(f'能量参考约 {n["energy_kcal"]} kcal/天，蛋白质参考 {n["protein_g"][0]}–{n["protein_g"][1]} g/天。')
            st.caption("只用于了解量级，不需要把每一餐变成数学题。能量估算和具体训练组次属于项目规则。")
            for note in n["notes"][:3]:
                st.write(note)
        reference_panel(plan.get("evidence", []))
    if plan.get("changes"):
        with st.expander("这周做过的调整"):
            for item in plan["changes"][-5:]:
                st.caption(item["day"] + " · " + {"shorten": "缩短训练", "home": "换成徒手", "recovery": "改为恢复", "conditions": "调整本次时间与器材"}.get(item["action"], "调整本次安排") + f' · {item["minutes"]}分钟')

with st.expander("重新安排接下来的7天"):
    st.write("根据当前偏好和最近反馈生成新周期，当前计划会保留在历史记录中。")
    if st.button("安排新的7天", key="new_cycle", type="primary"):
        if active(store, key):
            st.warning("请先结束进行中的训练，再生成新周期。")
        elif ws.get("paused"):
            st.warning(ws["paused"])
        else:
            renewed = create_program(p, store.logs(key))
            store.save_report(key, {"task": "previous_program", "result": plan})
            ws.update(program=renewed)
            ws.pop("pending", None)
            ws.pop("training_draft", None)
            ws.pop("training_adjustment", None)
            remember(store, key, ws)
            st.session_state.pop("workout_id", None)
            st.rerun()
    st.download_button("下载当前计划", json.dumps(plan, ensure_ascii=False, indent=2), "my-week.json", "application/json")
