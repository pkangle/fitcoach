"""动知：训练、动作库、饮食和记录，沿用侧栏导航。"""
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from coach.domain import Profile
from coach.storage import Store
from coach.ui import onboard
from coach.ai_config import initialize_ai_session, activate_ai_session, ai_status
from coach.journey import upgrade_program
from coach.account_ui import account_chooser, avatar

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="动知 · 你的日常运动教练", page_icon=":material/ecg_heart:", layout="wide",menu_items={"About":"动知 FitCoach"})
from coach.fitness_ui import app_style
app_style()
st.session_state.setdefault("edit_onboarding", False)
st.session_state.setdefault("account_signed_out", False)
initialize_ai_session(st.session_state)
activate_ai_session(st.session_state)

store = Store()
profiles = store.profiles()
key = None if st.session_state.account_signed_out else (st.session_state.get("profile_id") or st.query_params.get("profile"))
if key not in profiles:
    key = None
st.session_state.profile_id = key
if not key and st.query_params.get("profile"):
    del st.query_params["profile"]
if key and st.query_params.get("profile") != key:
    st.query_params["profile"] = key
workspace = store.workspace(key) if key else {}
if key and upgrade_program(store, key, Profile(**profiles[key])):
    workspace = store.workspace(key)
    st.toast("已按你的目标更新训练计划，原计划与训练记录已保留。")
if key and st.session_state.pop("ai_changed", False):
    workspace.pop("training_draft", None)
    workspace.pop("training_adjustment", None)
    store.save_workspace(key, workspace)
ready = bool(workspace.get("onboarded")) and not st.session_state.edit_onboarding and not st.session_state.get("new_profile")

if ready:
    with st.sidebar:
        st.image(str(ROOT / "assets" / "mark.svg"),alt="动知 FitCoach")
        st.caption("为生活留一点运动。")

pages = [
    st.Page("app_pages/training.py", title="训练", icon=":material/fitness_center:", default=True),
    st.Page("app_pages/library.py", title="动作库", icon=":material/play_circle:"),
    st.Page("app_pages/pingpong.py", title="乒乓球", icon=":material/sports_tennis:"),
    st.Page("app_pages/nutrition.py", title="饮食", icon=":material/restaurant:"),
    st.Page("app_pages/progress.py", title="我的记录", icon=":material/trending_up:"),
    st.Page("app_pages/coach.py", title="教练", icon=":material/chat_bubble_outline:", visibility="hidden"),
    st.Page("app_pages/settings.py", title="设置", icon=":material/settings:", visibility="hidden"),
    st.Page("app_pages/week.py", title="本周", icon=":material/calendar_today:", visibility="hidden"),
]
page = st.navigation(pages, position="sidebar" if ready else "hidden")
if ready:
    with st.sidebar:
        st.space("large")
        p=Profile(**profiles[key])
        with st.container(horizontal=True,vertical_alignment="center"):
            avatar(key,p.name,36)
            st.markdown(f'**{p.name}的训练空间**')
        st.caption(f'每周 {len(p.days)} 天 · {p.equipment}')
        service=ai_status(st.session_state)
        st.caption(service["label"]+(" · 已配置" if service["enabled"] else " · 基础方案可用"))
        if st.button("问教练",icon=":material/chat:",width="stretch"):
            from coach.coach_dialog import coach_dialog
            coach_dialog()
        if st.button("设置",icon=":material/settings:",width="stretch",key="open_settings"):
            st.switch_page("app_pages/settings.py")
        if workspace.get("demo"):
            st.caption("示例档案 · 用于体验流程")
            if st.button("建立我的计划",width="stretch"):
                from coach.onboarding_v6 import begin_profile
                begin_profile(st.session_state,"create");st.rerun()
    page.run()
else:
    if key is None and not st.session_state.get("new_profile") and not st.session_state.edit_onboarding:
        account_chooser(profiles)
    else:
        onboard(store, None if st.session_state.get("new_profile") else key, None if st.session_state.get("new_profile") else Profile(**profiles[key]) if key else None)
