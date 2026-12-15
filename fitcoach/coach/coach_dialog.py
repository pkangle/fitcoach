"""就地提问；动作卡和侧栏共用，不离开当前训练页面。"""
from dataclasses import asdict
import streamlit as st

from .ai_config import ai_status
from .conversation import coach_graph
from .exercises import CATALOG
from .food_vision import vision_config
from .training import active
from .ui import context, reference_panel
from .video_coach import analyze_exercise_video, MAX_UPLOAD


@st.dialog("问教练", width="medium")
def coach_dialog():
    store, key, profile, ws = context()
    workout = active(store, key)
    current = [item["exercise_id"] for item in workout["items"]] if workout else []
    choices = [""] + list(dict.fromkeys(current + list(CATALOG)))
    if st.session_state.get("coach_dialog_exercise") not in choices:
        st.session_state.coach_dialog_exercise = ""
    selected = st.selectbox("想问哪个动作？", choices, key="coach_dialog_exercise",
                            format_func=lambda eid: CATALOG[eid]["name"] if eid else "一般训练或饮食问题")
    if selected:
        st.caption(CATALOG[selected]["cue"])
    st.caption("训练进行中也能提问；问答不会改动已完成的组数。")
    with st.container(height=300, border=False):
        messages = ws.get("messages", [])[-12:]
        if not messages:
            st.write("例如：高位下拉时手臂先累，下一组该检查什么？")
        for message in messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message.get("evidence"):
                    reference_panel(message["evidence"])

    pending = ws.get("pending")
    if pending:
        with st.expander("查看训练调整建议", expanded=True):
            st.write(f'{pending["before"]["kind"]} · {pending["before"]["minutes"]}分钟 → '
                     f'{pending["after"]["kind"]} · {pending["after"]["minutes"]}分钟')
            st.caption(" / ".join(block["动作"] for block in pending["after"]["blocks"]))
            if st.button("采用调整", key="dialog_accept_adjustment"):
                latest = store.workspace(key)
                if latest.get("program", {}).get("revision") != pending["base_revision"]:
                    st.warning("计划已变化，请重新提出调整需求。")
                    latest.pop("pending", None)
                elif workout:
                    st.info("先保存正在进行的训练，随后可采用这条建议。提问不受影响。")
                    return
                else:
                    latest["program"] = pending["program"]
                    latest.pop("pending", None)
                    latest.pop("training_draft", None)
                    st.success("已更新下一次训练。")
                store.save_workspace(key, latest)
                st.rerun()
            if st.button("保留原安排", key="dialog_reject_adjustment"):
                ws.pop("pending", None)
                store.save_workspace(key, ws)
                st.rerun()

    with st.form("coach_dialog_form", clear_on_submit=True, enter_to_submit=True):
        prompt = st.text_input("你的问题", key="coach_dialog_input", max_chars=2000,
                               placeholder="例如：高位下拉时手臂先累，下一组该检查什么？")
        send = st.form_submit_button("发送", type="primary", key="coach_dialog_send")
    if send and prompt.strip():
        with st.spinner("正在整理回答…"):
            result = coach_graph(st.session_state.ai_key, st.session_state.ai_model,
                                 st.session_state.ai_enabled).invoke({
                "text": prompt, "exercise_id": selected, "profile": asdict(profile),
                "program": ws.get("program", {}), "logs": store.logs(key),
                "workspace": {**ws, "has_active_workout": bool(workout)}})
        ws.setdefault("messages", []).extend([
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": result["reply"],
             "evidence": result.get("evidence", []), "trace": result.get("trace", [])},
        ])
        ws["messages"] = ws["messages"][-40:]
        if result.get("proposal"):
            ws["pending"] = result["proposal"]
        store.save_workspace(key, ws)
        st.rerun(scope="fragment")
    with st.expander("上传视频检查动作"):
        st.caption("截取 2～30 秒、50 MB 以内的单人动作片段，尽量拍到全身和器械。AI 只能根据可见画面给出建议。")
        exercise_name = CATALOG[selected]["name"] if selected else st.text_input(
            "视频中的动作", key="coach_video_exercise", max_chars=80,
            placeholder="例如：徒手深蹲")
        video = st.file_uploader("选择视频", type=["mp4", "mov", "m4v"], key="coach_video_upload")
        if video is not None and video.size <= MAX_UPLOAD:
            st.video(video)
        question = st.text_input("想让教练重点检查什么？（选填）", key="coach_video_question",
                                 max_chars=600, placeholder="例如：下蹲时膝盖和背部是否稳定？")
        config = vision_config(st.session_state)
        st.caption("使用当前视觉模型；视频仅用于本次 API 分析，不保存原片。")
        if st.button("检查视频动作", type="primary", key="coach_video_analyze"):
            if video is None:
                st.warning("请先选择动作视频。")
            else:
                with st.spinner("正在检查视频，请稍候…"):
                    answer, status = analyze_exercise_video(
                        video.getvalue(), video.name, exercise_name,
                        CATALOG[selected]["cue"] if selected else "", question, config)
                if answer:
                    ws.setdefault("messages", []).extend([
                        {"role": "user", "content": f"请检查视频中的{exercise_name}动作。" + (f" {question}" if question else "")},
                        {"role": "assistant", "content": answer + "\n\n*AI 视频观察仅供训练参考；拍摄角度和遮挡可能影响判断。*"},
                    ])
                    ws["messages"] = ws["messages"][-40:]
                    store.save_workspace(key, ws)
                    st.success(status)
                    st.markdown(answer)
                else:
                    st.warning(status)
    service = ai_status(st.session_state)
    st.caption(service["label"] + (" · 已配置" if service["enabled"] else " · 使用本地动作要点"))
