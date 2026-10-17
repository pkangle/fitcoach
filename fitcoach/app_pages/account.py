import json
from dataclasses import asdict
import streamlit as st
from coach.ui import context,reset_profile_state
from coach.training import active
from coach.onboarding_v6 import begin_profile

store,key,p,ws=context()
st.title("我的")
with st.container(border=True):
    st.subheader(p.name)
    st.caption(f'{p.goal} · {p.experience} · {p.equipment}')
    st.write(f'每周{len(p.days)}天 · 每次{p.minutes}分钟')
    if st.button("编辑档案",key="edit_profile_button",disabled=bool(active(store,key))):
        begin_profile(st.session_state,"edit",p);st.rerun()
    if active(store,key):st.caption("结束当前训练后可修改训练条件。")
with st.container(horizontal=True):
    if st.button("新建档案",key="new_profile_button"):
        begin_profile(st.session_state,"create");st.rerun()
    if st.button("训练计划",key="account_plan"):st.switch_page("app_pages/week.py")
    if st.button("AI教练",key="account_coach"):st.switch_page("app_pages/coach.py")
with st.expander("切换档案"):
    profiles=store.profiles()
    other=st.selectbox("档案",list(profiles),index=list(profiles).index(key),format_func=lambda k:profiles[k]["name"],key="account_profile")
    if st.button("使用这个档案",key="switch_profile7"):
        reset_profile_state(st.session_state);st.session_state.profile_id=other;st.query_params["profile"]=other;st.rerun()
with st.expander("AI服务"):
    text,photo=st.tabs(["训练教练","拍照识别"])
    with text:
        from coach.settings_ui import ai_settings
        ai_settings(store,key)
    with photo:
        from coach.vision_settings import vision_settings
        vision_settings()
with st.expander("数据导出"):
    st.download_button("导出记录",json.dumps({"profile":asdict(p),"workspace":ws,"logs":store.logs(key),"workouts":store.workouts(key),"intakes":store.intakes(key,include_void=True),"measurements":store.measurements(key)},ensure_ascii=False,indent=2),"fitcoach-data.json","application/json")
    st.caption("数据保存在本机；个人API Key和餐食原图不包含在导出中。")
if ws.get("paused"):
    with st.expander("训练状态"):
        st.warning(ws["paused"])
        confirmed=st.checkbox("已获得适当评估，可以恢复训练")
        if st.button("恢复训练",disabled=not confirmed):
            ws.pop("paused",None);store.save_workspace(key,ws);st.rerun()
