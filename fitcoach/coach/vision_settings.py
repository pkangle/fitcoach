"""图片模型独立配置，不把文字模型误当作图片模型。"""
import streamlit as st
from .ai_config import PROVIDERS,validate_config
from .food_vision import vision_config


def vision_settings():
    config=vision_config(st.session_state)
    choices={"project":"默认图片服务","byok":"使用我的图片服务","offline":"关闭拍照识别"}
    mode=st.radio("拍照识别服务",list(choices),index=list(choices).index(config.mode),format_func=choices.get,key="vision_mode_choice")
    if mode=="byok":
        provider=st.selectbox("图片模型平台",["dashscope","siliconflow","custom"],format_func=lambda v:PROVIDERS[v]["label"],key="vision_provider_choice")
        same=config.mode=="byok" and config.provider==provider
        with st.form("vision_config_"+provider):
            secret=st.text_input("图片服务 API Key",type="password",value=config.api_key if same else "",key="vision_personal_secret_"+provider)
            model=st.text_input("图片模型名称",value=config.model if same else "qwen-vl-plus" if provider=="dashscope" else "",key="vision_personal_model_"+provider)
            base=st.text_input("图片服务 Base URL",value=config.base_url if same else PROVIDERS[provider]["base_url"],key="vision_personal_base_"+provider)
            st.caption("请使用支持图片输入的模型；文字模型不能识别照片。个人Key仅保留在当前会话。")
            if st.form_submit_button("保存图片服务",type="primary",key="save_vision_config"):
                errors=validate_config(provider,secret,base,model)
                if errors:
                    for error in errors:st.warning(error)
                else:
                    st.session_state.update(vision_mode=mode,vision_provider=provider,vision_key=secret.strip(),vision_model=model.strip(),vision_base_url=base.strip())
                    st.session_state.pop("photo_result",None);st.rerun()
        if st.button("清除个人图片服务",key="clear_vision_config"):
            for name in list(st.session_state):
                if name.startswith(("vision_personal_","vision_key","vision_model","vision_base_url","vision_provider")):st.session_state.pop(name,None)
            st.session_state.vision_mode="project";st.session_state.pop("vision_mode_choice",None);st.session_state.pop("photo_result",None);st.rerun()
    else:
        st.caption("项目维护者配置图片模型后，默认服务即可使用。" if mode=="project" else "训练和手动饮食记录仍可使用。")
        if st.button("使用默认图片服务" if mode=="project" else "关闭拍照识别",key="use_vision_mode",type="primary"):
            st.session_state.vision_mode=mode;st.session_state.pop("photo_result",None);st.rerun()
    current=vision_config(st.session_state)
    st.caption("当前图片服务："+(PROVIDERS.get(current.provider,{}).get("label","自定义服务")+" · "+current.model if current.enabled and current.configured else "未启用"))
