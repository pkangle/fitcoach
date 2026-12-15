"""按日期查看训练、饮食和体重。"""
from datetime import date,timedelta
import streamlit as st
from .ui import context
from .domain import local_today
from .fitness_ui import short_title,kcal_range
from .exercises import CATALOG
from .calories import weight_trend
from .ai_config import ai_status
from .progress_review import progress_snapshot, local_progress_note, ai_progress_note


def workout_details(w):
    for i in w["items"]:
        e=CATALOG[i["exercise_id"]];sets=[s for s in i["sets"] if s["status"] in ("done","checked")]
        if not sets:continue
        st.write("**"+i["name"]+f'** · {len(sets)}组')
        values=[]
        for n,s in enumerate(sets,1):
            actual=s.get("actual")
            amount=(f'{actual/60:g}分钟' if e["timed"] else f'{actual}次'+("/侧" if e.get("seconds_per_rep")==8 else "")) if actual is not None else "已完成"
            weight=s.get("weight");load=(f' · {weight:g}kg'+("/只" if e["equipment"]=="哑铃" else "")) if weight is not None else ""
            values.append(f'第{n}组 {amount}{load}')
        st.caption(" / ".join(values))
    if w.get("note"):st.write(w["note"])


def training_records(store,key,day):
    workouts=[w for w in store.workouts(key) if w["status"] in ("completed","ended_early") and w.get("completed_on")==day.isoformat()]
    for w in workouts:
        sets=[s for i in w["items"] if not CATALOG[i["exercise_id"]]["timed"] for s in i["sets"] if s["status"] in ("done","checked")]
        with st.container(border=True):
            st.subheader(short_title(w["title"]))
            st.caption(f'{w["actual_minutes"]}分钟 · {len(sets)}组 · '+("部分完成" if w["status"]=="ended_early" else "已完成"))
            with st.expander("训练详情"):workout_details(w)
    legacy=[r for r in store.logs(key) if r["day"]==day.isoformat() and r.get("session_id") not in {w["id"] for w in workouts}]
    for r in legacy:
        with st.container(border=True):st.write("训练记录");st.caption(f'{r["minutes"]}分钟')
    if not workouts and not legacy:
        st.info("这一天没有训练记录。")
        if st.button("去训练",key="records_go_training"):st.switch_page("app_pages/training.py")


def weight_records(store,key,p,day):
    rows=store.measurements(key);existing=next((r["weight"] for r in rows if r["day"]==day.isoformat()),None)
    with st.form("weight_record7"):
        value=st.number_input("体重（kg）",min_value=30.,max_value=200.,value=existing,step=.1,placeholder="填写实测体重",key="measured_weight_"+day.isoformat())
        if st.form_submit_button("保存体重",key="save_weight",type="primary"):
            try:store.save_measurement(key,day.isoformat(),value);st.rerun()
            except (ValueError,TypeError):st.warning("请填写有效的实测体重。")
    if rows:
        import pandas as pd
        st.line_chart(pd.DataFrame(rows).set_index("day"),alt="体重记录趋势")
    result=weight_trend(rows)
    if result["ready"]:st.caption(f'前7天均值 {result["previous"]} kg · 最近7天均值 {result["current"]} kg')
    else:st.caption("持续记录后显示7天均值趋势。")


def trend_records(store,key,p,ws,today):
    st.subheader("近四周趋势")
    snapshot=progress_snapshot(store.logs(key),store.workouts(key),store.measurements(key),
                               store.intakes(key),ws.get("complete_food_days",[]),today)
    weeks=snapshot["weeks"]
    with st.container(horizontal=True):
        st.metric("最近7天训练",f'{weeks[-1]["sessions"]}次',border=True)
        st.metric("最近7天时长",f'{weeks[-1]["minutes"]}分钟',border=True)
        st.metric("近四周完整饮食记录",f'{snapshot["totals"]["complete_food_days"]}天',border=True)
    chart=[{"周期":f'{w["start"][5:]}—{w["end"][5:]}',
            "训练次数":w["sessions"],"训练分钟":w["minutes"]} for w in weeks]
    left,right=st.columns(2)
    with left:st.bar_chart(chart,x="周期",y="训练次数",alt="近四个连续7天的训练次数")
    with right:st.bar_chart(chart,x="周期",y="训练分钟",alt="近四个连续7天的训练时长")
    st.caption(local_progress_note(snapshot))
    weight=snapshot["weight"]
    if weight["ready"]:
        st.write(f'体重7天均值：{weight["previous"]} → {weight["current"]} kg（{weight["change"]:+.2f} kg）')
    else:
        st.caption(weight["note"])
    st.caption(snapshot["limits"])

    st.subheader("AI 总结")
    service=ai_status(st.session_state)
    if not service["enabled"]:
        st.caption("AI 服务尚未配置。上方趋势仍可使用；项目维护者可配置默认服务，也可在设置中使用自己的 API Key。")
    signature={"profile":key,"goal":p.goal,"snapshot":snapshot}
    if st.button("生成本次总结",key="progress_ai_generate",
                 disabled=not service["enabled"] or snapshot["totals"]["sessions"]==0 and not weight["ready"]):
        with st.spinner("正在根据已记录的数据生成总结…"):
            reply,status=ai_progress_note(snapshot,p.goal)
        st.session_state.progress_review={"signature":signature,"reply":reply,"status":status}
    saved=st.session_state.get("progress_review",{})
    if saved.get("signature")==signature:
        reply=saved.get("reply")
        if reply:
            with st.container(border=True):
                st.write(reply["observation"])
                st.write("**接下来**　"+reply["next_step"])
                st.caption(reply["caution"])
        else:
            st.warning(saved.get("status","总结暂时不可用。"))


def records_page():
    store,key,p,ws=context();today=local_today()
    st.title("我的记录")
    workouts=[w for w in store.workouts(key) if w["status"] in ("completed","ended_early") and today-timedelta(days=6)<=date.fromisoformat(w["completed_on"])<=today]
    a,b,c=st.columns(3,wrap=False)
    a.metric("近7天训练",str(len(workouts))+"次")
    b.metric("训练时长",str(sum(w["actual_minutes"] for w in workouts))+"分钟")
    c.metric("完成组数",str(sum(s["status"] in ("done","checked") for w in workouts for i in w["items"] if not CATALOG[i["exercise_id"]]["timed"] for s in i["sets"])))
    kind=st.segmented_control("记录类型",["训练","饮食","体重","趋势"],default="训练",key="record_kind",label_visibility="collapsed") or "训练"
    if kind=="趋势":
        trend_records(store,key,p,ws,today)
        return
    day=st.date_input("选择日期",today,max_value=today,key="records_day")
    if kind=="训练":training_records(store,key,day)
    elif kind=="饮食":
        from .nutrition_screen import meal_list
        rows=store.intakes(key);selected=[r for r in rows if r["day"]==day.isoformat()]
        if selected:st.caption("当天摄入 "+kcal_range(sum(r["kcal_low"] for r in selected),sum(r["kcal_high"] for r in selected))+" kcal")
        meal_list(store,key,rows,day)
        removed=[r for r in store.intakes(key,include_void=True) if r.get("void") and r["day"]==day.isoformat()]
        if removed:
            with st.expander("已删除的餐食"):meal_list(store,key,removed,day,allow_restore=True)
    else:weight_records(store,key,p,day)
    if kind=="训练":
        with st.expander("训练统计"):
            from .training_stats import muscle_comparison
            rows=muscle_comparison(ws.get("program",{}),store.workouts(key))
            clean=[{"肌群":r["肌群"],"计划组数":r["计划主练组"],"完成组数":r["实际有次数记录组"]+r["实际仅打卡组"]} for r in rows]
            st.dataframe(clean,hide_index=True,alt="当前周期肌群计划和完成组数")
