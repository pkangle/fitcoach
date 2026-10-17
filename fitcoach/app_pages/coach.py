from dataclasses import asdict
import streamlit as st

from coach.conversation import coach_graph
from coach.journey import can_train
from coach.training import active
from coach.ai_config import ai_status
from coach.exercises import CATALOG
from coach.ui import context, remember, reference_panel

store, key, p, ws = context()
st.title("问教练")
st.caption("动作哪里卡住、今天的安排怎么调整，随时问。训练进行中也能提问。")
messages = ws.get("messages", [])
context_workout=active(store,key)
current_ids=[i["exercise_id"] for i in context_workout["items"]] if context_workout else []
choices=[""]+list(dict.fromkeys(current_ids+list(CATALOG)))
selected=st.session_state.get("coach_selected_exercise","")
if selected not in choices:st.session_state.coach_selected_exercise=""
exercise_id=st.selectbox("当前想问的动作",choices,format_func=lambda eid:CATALOG[eid]["name"] if eid else "先不选动作",key="coach_selected_exercise")
if exercise_id:
    e=CATALOG[exercise_id]
    st.caption("当前动作："+e["name"]+" · "+e["cue"])

with st.container(horizontal=True):
    suggestions=[("哪里发力", "这个动作应该哪里发力，怎样检查？") if exercise_id else ("动作怎么做", "高位下拉时手臂先累，怎么办？"),
                 ("只有20分钟", "我只有20分钟，帮我缩短训练"), ("食堂怎么吃", "我在食堂怎么吃")]
    for i, (label, prompt) in enumerate(suggestions):
        if st.button(label, key=f"suggest_{i}"):
            st.session_state.coach_prompt = prompt

with st.container(height=430, border=False):
    if not messages:
        with st.chat_message("assistant", avatar=":material/ecg_heart:"):
            st.write("可以直接描述动作问题，例如“高位下拉时手臂先累”。我会结合所选动作回答；也能询问饮食和下一次训练安排。")
    for msg in messages[-20:]:
        with st.chat_message(msg["role"], avatar=":material/ecg_heart:" if msg["role"] == "assistant" else None):
            st.markdown(msg["content"])
            if msg.get("evidence"):
                reference_panel(msg["evidence"])
            if msg.get("trace"):
                with st.expander("这次用了哪些信息", expanded=False):
                    st.caption(" → ".join(msg["trace"]))

pending = ws.get("pending")
if pending:
    with st.container(border=True):
        st.caption("教练的调整建议 · 采用后生效")
        a, b = st.columns(2)
        a.markdown("**原来的安排**")
        a.write(f'{pending["before"]["kind"]} · {pending["before"]["minutes"]}分钟')
        b.markdown("**这次改成**")
        b.write(f'{pending["after"]["kind"]} · {pending["after"]["minutes"]}分钟')
        st.caption(" / ".join(block["动作"] for block in pending["after"]["blocks"]))
        with st.container(horizontal=True):
            if st.button("采用这个调整", type="primary", key="accept_adjustment"):
                latest = store.workspace(key)
                if latest.get("program", {}).get("revision") != pending["base_revision"]:
                    latest.pop("pending", None)
                    remember(store, key, latest)
                    st.warning("计划已经变化，这条建议已过期。请再告诉我现在的需求。")
                elif can_train(p, store.logs(key), latest):
                    st.warning("目前训练处于暂停状态，请先处理身体不适。")
                elif active(store, key):
                    st.warning("当前训练正在进行，这条对下一次训练的调整可在结束并保存后采用；提问不受影响。")
                else:
                    latest["program"] = pending["program"]
                    latest.pop("pending", None)
                    latest.setdefault("messages", []).append({"role": "assistant", "content": "已更新下一次训练。回到“训练”，就能按新的安排开始。"})
                    remember(store, key, latest)
                    st.session_state.pop("workout_id", None)
                    st.rerun()
            if st.button("保留原安排", key="reject_adjustment"):
                ws.pop("pending", None)
                remember(store, key, ws)
                st.rerun()

prompt = st.chat_input("直接描述你的问题，例如：高位下拉时手臂先累…", max_chars=2000, submit_mode="disable")
prompt = prompt or st.session_state.pop("coach_prompt", None)
if prompt:
    with st.spinner("正在查看你的安排…"):
        result = coach_graph(st.session_state.ai_key, st.session_state.ai_model, st.session_state.ai_enabled).invoke({
            "text": prompt, "exercise_id":exercise_id, "profile": asdict(p), "program": ws.get("program", {}), "logs": store.logs(key), "workspace": {**ws, "has_active_workout": bool(active(store, key))}})
    ws.setdefault("messages", []).extend([
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": result["reply"], "evidence": result.get("evidence", []), "trace": result.get("trace", [])},
    ])
    ws["messages"] = ws["messages"][-40:]
    if result.get("proposal"):
        ws["pending"] = result["proposal"]
    remember(store, key, ws)
    st.rerun()

service = ai_status(st.session_state)
st.caption(service["label"] + (" · 已配置，回复以实际结果为准" if service["enabled"] else " · 基础方案可用"))
