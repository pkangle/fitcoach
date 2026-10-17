"""共享的交互与展示。页面只放用户当前需要的决策。"""
import hashlib
import json
import os
import tempfile
from dataclasses import asdict
from datetime import date
from pathlib import Path
from uuid import uuid4

import pandas as pd
import streamlit as st

from .domain import Profile, DAYS, local_today
from .journey import create_program, next_session, can_train, complete_session
from .knowledge import load_sources
from .pose import analyze_video
from .storage import Store

ROOT = Path(__file__).resolve().parents[1]
GOAL_LABELS = {"减脂": "减脂 · 改善身体组成", "增肌": "增肌 · 建立力量基础", "维持": "维持 · 养成运动习惯", "不确定": "不确定 · 先找到适合我的节奏"}


def reset_profile_state(state):
    names = {"workout_id", "pose_result", "draft", "onboard_step", "actual_workout_minutes", "workout_fatigue",
             "workout_pain", "workout_note", "preworkout_pain", "today_minutes", "today_equipment", "show_finish_id", "training_finished"}
    for name in list(state):
        if name in names or name in ("ai_meal_estimate","energy_review","energy_ratio","food_day_complete","food_complete_signature","plan_ai_question","records_day","record_kind","manual_food_clear") or name.startswith(("v7_","photo_","food_photo_","food_camera_","food_selected_","card_","intake_","label_","measured_","weight_day","on6_","actual_set_", "weight_set_", "rir_set_", "replacement_", "current_item_")) or name.endswith(("_question", "_answer", "_answer_origin", "_video")):
            state.pop(name, None)


def context():
    store = Store()
    key = st.session_state["profile_id"]
    p = Profile(**store.profiles()[key])
    return store, key, p, store.workspace(key)


def remember(store, key, workspace):
    store.save_workspace(key, workspace)


def header(kicker, title, description=""):
    st.caption(kicker)
    st.title(title)
    if description:
        st.write(description)


def reference_panel(docs):
    if not docs:
        return
    with st.expander(f"查看建议依据 · {len(docs)} 条来源", icon=":material/menu_book:"):
        for doc in docs:
            st.markdown(f'**[{doc["title"]}]({doc["url"]})**')
            st.caption(f'{doc["publisher"]} · {doc["year"]} · {doc["id"]}')
            st.write(doc["summary"])
            st.caption("适用：" + doc["population"] + "。" + doc["limits"])


def session_title(session):
    if session.get("title"):
        return session["title"]
    kind = session["kind"]
    if kind == "通用·力量":
        return "全身力量 · 稳稳打基础"
    if kind.startswith("篮球"):
        return "篮球时光 · " + kind.split("·")[-1]
    if kind.startswith("恢复"):
        return "恢复日 · 给身体留点余地"
    return "轻松有氧 · 找到自己的节奏"


def blocks(session, checkable=False):
    for i, block in enumerate(session["blocks"]):
        with st.container(border=True, gap="xsmall"):
            with st.container(horizontal=True, horizontal_alignment="distribute"):
                st.markdown(f'**{i + 1:02d}　{block["动作"]}**')
                st.badge(f'{block["分钟"]} 分钟', color="gray")
            st.caption(block["要求"])
            if checkable:
                st.checkbox("完成这一项", key=f'block_{session["id"]}_{i}')


@st.dialog("你的偏好与连接", width="large")
def settings():
    store, key, p, ws = context()
    from .training import active
    from .llm import structured_coach
    st.subheader(p.name + "的训练偏好")
    st.write(f'{GOAL_LABELS[p.goal]} · 每周{len(p.days)}天 · 每次{p.minutes}分钟 · {p.equipment}')
    def edit_profile():
        from .onboarding_v6 import begin_profile
        begin_profile(st.session_state,"edit",p)
    if st.button("重新调整目标与时间", key="edit_profile_button", on_click=edit_profile, icon=":material/tune:", disabled=bool(active(store, key))):
        st.rerun()
    with st.expander("教练服务 · 默认项目AI / 我的AI", icon=":material/chat:"):
        from .settings_ui import ai_settings
        ai_settings(store, key)
    with st.expander("拍照识别服务",icon=":material/photo_camera:"):
        from .vision_settings import vision_settings
        vision_settings()
    with st.expander("档案与数据"):
        profiles = store.profiles()
        other = st.selectbox("切换本机档案", list(profiles), index=list(profiles).index(key), format_func=lambda k: profiles[k]["name"] + " · " + k[:6])
        if st.button("切换档案"):
            st.session_state.profile_id = other
            reset_profile_state(st.session_state)
            st.rerun()
        st.download_button("导出我的数据", json.dumps({"profile": asdict(p), "workspace": ws, "logs": store.logs(key), "workouts": store.workouts(key), "intakes":store.intakes(key,include_void=True), "measurements":store.measurements(key)}, ensure_ascii=False, indent=2), "fitcoach-data.json", "application/json")
        st.caption("仅保存在本机。此版本没有公网账号隔离。")
    if ws.get("paused"):
        with st.expander("训练暂停状态"):
            st.write(ws["paused"])
            checked = st.checkbox("我已获得适当评估，确认可以恢复；其他适用性检查仍会执行")
            if st.button("解除这次对话暂停", disabled=not checked):
                ws.pop("paused", None)
                remember(store, key, ws)
                st.rerun()


def feedback_form(session):
    store, key, p, ws = context()
    with st.form("finish_" + session["id"]):
        st.subheader("今天练得怎么样？")
        st.caption("记录真实完成情况。少练一点，也值得留下。")
        minutes = st.number_input("实际练了多久 / 分钟", 0, 180, session["minutes"])
        feeling = st.segmented_control("整体感受", ["比较轻松", "刚刚好", "有点吃力"], default="刚刚好")
        pain = st.checkbox("有疼痛或不适")
        note = st.text_input("想告诉教练的事（选填）", max_chars=300)
        if st.form_submit_button("完成并记录", type="primary", icon=":material/check:"):
            try:
                complete_session(store, key, ws["program"], session["id"], minutes, {"比较轻松": 3, "刚刚好": 5, "有点吃力": 8}.get(feeling, 5), pain, note)
                st.session_state.pop("workout_id", None)
                st.session_state["just_finished"] = "已记下。今天的努力，算数。" if not pain else "已记录不适并暂停训练。先照顾身体。"
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


def video_tool():
    store, key, p, ws = context()
    st.subheader("看看动作过程")
    st.caption("支持深蹲、卧推的侧面观测。固定机位拍10–30秒，完整拍到相关关节；不据此判断肌肉发力或增加重量。")
    a, b = st.columns(2)
    action = a.selectbox("检查哪个动作？", ["深蹲", "卧推"])
    side = b.selectbox("清晰可见的一侧", ["左侧", "右侧"])
    upload = st.file_uploader("选择训练视频", type=["mp4", "mov", "avi"])
    signature = (key, action, side, hashlib.sha256(upload.getvalue()).hexdigest()) if upload else None
    if st.button("查看动作分析", disabled=upload is None, type="primary"):
        st.session_state.pop("pose_result", None)
        reasons = can_train(p, store.logs(key), ws)
        if reasons:
            st.warning("；".join(reasons))
            return
        if upload.size > 100 * 1024 * 1024:
            st.error("请裁剪为100MB以内的视频。")
            return
        model = Path(os.getenv("POSE_MODEL_PATH", "models/pose_landmarker_lite.task"))
        if not model.is_absolute():
            model = ROOT / model
        progress = st.progress(0.0, text="正在读取动作关键点…")
        try:
            with tempfile.TemporaryDirectory(prefix="fitcoach-video-") as folder:
                path = Path(folder) / ("clip" + Path(upload.name).suffix)
                path.write_bytes(upload.getvalue())
                result, frames = analyze_video(path, action, side, model, progress.progress)
            st.session_state.pose_result = (signature, result, frames)
            store.save_report(key, {"task": "video", "result": result})
        except (ValueError, RuntimeError, OSError) as exc:
            st.error("这次没有完成分析：" + str(exc))
        finally:
            progress.empty()
    saved = st.session_state.get("pose_result")
    if saved and saved[0] == signature:
        result, frames = saved[1:]
        st.write("**" + result["status"] + "**")
        if result["count"] is not None:
            st.write(f'在可见片段中估计完成了 {result["count"]} 次完整屈伸。')
        st.caption(f'可用帧比例 {result["coverage"]:.0%}。计次不等于动作合格认证。')
        if frames:
            cols = st.columns(min(3, len(frames)))
            for col, frame in zip(cols, frames[:3]):
                col.image(frame["image"], caption=f'{frame["time"]:.1f}秒', alt="关节角度标记帧")
        st.line_chart(pd.DataFrame(result["rows"]).set_index("秒")[["角度"]], alt="视频关节角度随时间变化")
        with st.expander("这次分析能说明什么？"):
            for note in result["notes"]:
                st.caption(note)


from .onboarding_v6 import onboard
