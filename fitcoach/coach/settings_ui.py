"""面向普通用户的AI服务选择；项目默认服务与个人连接明确分开。"""
import streamlit as st

from .ai_config import PROVIDERS, ai_status, activate_ai_session, validate_config
from .llm import structured_coach

MODE_LABELS = {"project": "项目提供的教练 · 默认", "byok": "使用我自己的 AI", "offline": "基础模式 · 暂不使用 AI"}


def _clear_personal():
    for name in list(st.session_state):
        if name.startswith("personal_"):
            st.session_state.pop(name, None)
    st.session_state.update(ai_mode="project", ai_provider="deepseek", ai_key="", ai_model=PROVIDERS["deepseek"]["model"], ai_base_url=PROVIDERS["deepseek"]["base_url"])
    st.session_state.pop("choose_ai_mode", None)
    st.session_state.ai_changed = True


def _changed(store, key):
    ws = store.workspace(key)
    ws.pop("training_draft", None)
    ws.pop("training_adjustment", None)
    store.save_workspace(key, ws)
    activate_ai_session(st.session_state)


def ai_settings(store, key):
    current = ai_status(st.session_state)
    st.write("普通使用选择项目教练即可。只有你希望使用自己的模型或额度时，才需要配置个人连接。")
    mode = st.radio("使用哪种教练服务？", list(MODE_LABELS), index=list(MODE_LABELS).index(current["mode"]), format_func=MODE_LABELS.get, key="choose_ai_mode")
    if mode == "project":
        from .ai_config import project_config
        project = project_config()
        if project.configured:
            st.success("项目已提供 AI 服务，无需填写 API Key。")
            st.caption(PROVIDERS[project.provider]["label"] + " · " + project.model)
        else:
            st.info("项目教练暂未开通。训练、教学和记录可以先使用；项目维护者配置服务后会自动启用。")
        if st.button("使用项目教练", type="primary", key="use_project_ai"):
            st.session_state.ai_mode = "project"
            _changed(store, key)
            st.rerun()
    elif mode == "offline":
        st.caption("使用本地训练计划和手动饮食记录，不调用文字模型。")
        if st.button("切换到基础模式", type="primary", key="use_offline_ai"):
            st.session_state.ai_mode = "offline"
            _changed(store, key)
            st.rerun()
    else:
        provider = st.selectbox("我的模型服务", list(PROVIDERS), index=list(PROVIDERS).index(st.session_state.ai_provider), format_func=lambda v: PROVIDERS[v]["label"], key="personal_provider_choice")
        preset = PROVIDERS[provider]
        same = provider == st.session_state.ai_provider
        with st.form("personal_ai_" + provider):
            secret = st.text_input("我的 API Key", type="password", value=st.session_state.ai_key if same else "", key="personal_secret_" + provider)
            model = st.text_input("模型名称", value=st.session_state.ai_model if same else preset["model"], key="personal_model_" + provider)
            with st.expander("接口地址（高级）", expanded=provider == "custom"):
                base_url = st.text_input("OpenAI兼容 Base URL", value=st.session_state.ai_base_url if same else preset["base_url"], key="personal_url_" + provider, help="填写平台文档中的基础地址，程序会拼接/chat/completions。仅支持公网HTTPS。")
            st.caption("切换后请求使用你的账户和额度。个人Key只保留在本次浏览器会话，刷新重连后可能需要重新填写。")
            if st.form_submit_button("保存并使用我的 AI", type="primary", key="save_personal_ai"):
                errors = validate_config(provider, secret, base_url, model)
                if errors:
                    for error in errors:
                        st.error(error)
                else:
                    st.session_state.update(ai_mode="byok", ai_provider=provider, ai_key=secret.strip(), ai_base_url=base_url.strip(), ai_model=model.strip())
                    _changed(store, key)
                    st.rerun()
        st.button("断开并清除个人配置", on_click=_clear_personal, key="clear_personal_ai")
    status = ai_status(st.session_state)
    st.caption("当前：" + status["label"] + (" · 已配置，连接待验证" if status["enabled"] else " · 使用基础方案"))
    if st.button("测试当前连接", disabled=not status["enabled"], key="test_ai_connection"):
        activate_ai_session(st.session_state)
        with st.spinner("正在向当前服务发送一条连接测试…"):
            response, message = structured_coach('返回 {"ok":true}，这是一条连接测试。', {"test": True})
        if response and response.get("ok") is True:
            st.success("连接成功，当前模型可以正常返回结果。")
        else:
            st.warning(message)
    st.caption("此处配置文字教练。拍照识别使用单独的图片模型；动作视频在本地处理。")
