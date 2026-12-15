"""本机档案入口：选择、进入和退出账号。"""
from html import escape
import hashlib
import streamlit as st

from .ai_config import PROVIDERS, activate_ai_session
from .onboarding_v6 import begin_profile
from .ui import reset_profile_state


PALETTE = ("#DDEEE3", "#E2ECF7", "#F3E8D8", "#EDE5F4", "#E6EDEB")


def avatar(profile_id, name, size=44):
    color = PALETTE[hashlib.sha256(profile_id.encode()).digest()[0] % len(PALETTE)]
    initial = escape((name.strip() or "我")[:1])
    st.markdown(
        f'<div aria-label="{escape(name)}的头像" style="width:{size}px;height:{size}px;'
        f'border-radius:50%;background:{color};display:flex;align-items:center;'
        f'justify-content:center;color:#174B37;font-weight:750;font-size:{size//2}px">{initial}</div>',
        unsafe_allow_html=True,
    )


def sign_out():
    """只结束本浏览器的当前档案会话，不删除本地档案或训练记录。"""
    reset_profile_state(st.session_state)
    for field in list(st.session_state):
        if field.startswith(("personal_", "vision_personal_")) or field in {
            "vision_key", "vision_model", "vision_base_url", "vision_provider",
            "choose_ai_mode", "vision_mode_choice", "vision_provider_choice",
            "coach_dialog_exercise", "coach_selected_exercise",
        }:
            st.session_state.pop(field, None)
    st.session_state.update(
        profile_id=None, account_signed_out=True, edit_onboarding=False,
        new_profile=False, ai_mode="project", ai_provider="deepseek", ai_key="",
        ai_model=PROVIDERS["deepseek"]["model"],
        ai_base_url=PROVIDERS["deepseek"]["base_url"], vision_mode="project",
    )
    st.session_state.pop("onboarding_seed", None)
    if "profile" in st.query_params:
        del st.query_params["profile"]
    activate_ai_session(st.session_state)


def account_chooser(profiles):
    left, middle, right = st.columns([1, 1.8, 1])
    with middle:
        st.title("欢迎来到动知")
        st.write("选择你的账号，继续上次的训练。")
        if profiles:
            st.caption("本机账号 · 点击即可进入；当前版本没有密码验证。")
            for profile_id, record in profiles.items():
                with st.container(border=True):
                    a, b = st.columns([1, 5], vertical_alignment="center")
                    with a:
                        avatar(profile_id, record.get("name", "我"), 48)
                    with b:
                        st.markdown("**" + escape(record.get("name", "我的账号")) + "**")
                        st.caption(f'{record.get("goal", "训练")} · {record.get("equipment", "徒手")}')
                    if st.button("进入账号", key="account_enter_" + profile_id, width="stretch"):
                        reset_profile_state(st.session_state)
                        st.session_state.update(profile_id=profile_id, account_signed_out=False,
                                                edit_onboarding=False, new_profile=False)
                        st.query_params["profile"] = profile_id
                        st.rerun()
        else:
            st.caption("还没有账号，建立一个档案即可开始。")
        if st.button("新建账号", key="welcome_create", type="primary", width="stretch"):
            begin_profile(st.session_state, "create")
            st.rerun()
