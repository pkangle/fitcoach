"""一次填写，实时预览；新建与修改使用不同档案身份。"""
from dataclasses import asdict
from uuid import uuid4
import streamlit as st
from .domain import Profile, DAYS, make_plan
from .catalog_v6 import GYM_RESOURCES
from .journey import create_program


def begin_profile(state, mode, p=None):
    from .ui import reset_profile_state
    reset_profile_state(state)
    for k in list(state):
        if k.startswith("on6_"):state.pop(k,None)
    state.update(edit_onboarding=True,new_profile=mode=="create",onboarding_seed=asdict(p or Profile()))


def onboard(store,existing_key=None,p=None):
    seed=Profile(**st.session_state.get("onboarding_seed",asdict(p or Profile())))
    editing=bool(existing_key) and not st.session_state.get("new_profile")
    st.title("编辑档案" if editing else "创建账号")
    st.caption("填写基本信息、训练时间和可用器材。")
    if st.button("← 返回训练" if editing else "← 返回账号选择",key="on6_back"):
        st.session_state.update(edit_onboarding=False,new_profile=False)
        st.session_state.pop("onboarding_seed",None)
        st.rerun()
    left,right=st.columns([1.45,1],gap="large")
    with left:
        with st.container(border=True):
            st.subheader("01　你与目标")
            name=st.text_input("档案名称",seed.name,max_chars=30,key="on6_name")
            a,b=st.columns(2)
            goal=a.selectbox("当前目标",["减脂","增肌","维持","不确定"],index=["减脂","增肌","维持","不确定"].index(seed.goal),key="on6_goal")
            experience=b.selectbox("力量训练经验",["新手","有经验"],index=["新手","有经验"].index(seed.experience),key="on6_experience")
            st.caption("新手：正在学习基础动作。有经验：可以独立完成基础力量训练。")
            a,b,c=st.columns(3)
            age=a.number_input("年龄",10,100,int(seed.age),key="on6_age")
            height=b.number_input("身高 / cm",120.,220.,float(seed.height),key="on6_height")
            weight=c.number_input("体重 / kg",30.,200.,float(seed.weight),key="on6_weight")
            sex=st.selectbox("生理性别（仅用于代谢公式）",["男","女"],index=["男","女"].index(seed.sex),key="on6_sex")
            activity=st.selectbox("通常活动水平（包括平时运动）",["久坐","轻度活动","中度活动"],index=["久坐","轻度活动","中度活动"].index(seed.activity),key="on6_activity")
            st.caption("久坐：日常走动少；轻度：有通勤走动/少量运动；中度：平时已规律运动。热量计算不会再叠加本次训练消耗。")
        with st.container(border=True):
            st.subheader("02　时间与真实器材")
            days=st.pills("通常哪些天可训练？",DAYS,selection_mode="multi",default=[DAYS[d] for d in seed.days],key="on6_days")
            minutes=st.select_slider("每次总时间，含热身与休息",options=[15,20,30,40,45,60,75,90],value=min([15,20,30,40,45,60,75,90],key=lambda n:abs(n-seed.minutes)),key="on6_minutes")
            equipment=st.segmented_control("训练条件",["徒手","哑铃","健身房"],default=seed.equipment,key="on6_equipment") or "徒手"
            resources=st.multiselect("健身房实际能用的器材",GYM_RESOURCES,default=seed.gym_resources,key="on6_resources") if equipment=="健身房" else seed.gym_resources
            a,b=st.columns(2)
            split=a.selectbox("分化偏好",["自动","全身","上下肢","推拉腿"],index=["自动","全身","上下肢","推拉腿"].index(seed.split),key="on6_split")
            cardio=b.selectbox("有氧偏好",["自动","快走","慢跑","跑走结合","单车","椭圆机","低冲击"],index=["自动","快走","慢跑","跑走结合","单车","椭圆机","低冲击"].index(seed.cardio),key="on6_cardio")
            st.caption("自动通常选择：2–3天全身交替、4天上下肢、有经验且6天可练时推拉腿。短时长会减少组数并列明缺项。")
        with st.expander("身体情况与饮食限制",expanded=seed.risk):
            risk=st.checkbox("有运动疼痛/伤病、需限制运动的疾病、孕期或饮食障碍等情况",value=seed.risk,key="on6_risk")
            diet=st.selectbox("饮食偏好",["普通饮食","素食"],index=["普通饮食","素食"].index(seed.diet),key="on6_diet")
            allergies=st.text_input("过敏或饮食限制（没有可留空）",seed.allergies,max_chars=200,key="on6_allergies")
        values={**asdict(seed),"name":name.strip() or "同学","goal":goal,"experience":experience,"age":age,"height":height,"weight":weight,"sex":sex,
            "activity":activity,"days":[DAYS.index(d) for d in days],"minutes":minutes,"equipment":equipment,"gym_resources":resources,"split":split,"cardio":cardio,"risk":risk,"diet":diet,"allergies":allergies}
    with right:
        st.subheader("你的计划预览")
        valid=True
        try:
            proposed=Profile(**values).validate()
            plan=make_plan(proposed)
            summary=plan["weekly_summary"]
            st.badge(plan["prescription"]["split"]+" · "+experience,color="green")
            st.write(f'每周{summary["strength_sessions"]}次力量 · 每次最多{minutes}分钟 · {equipment}')
            st.caption(plan["prescription"]["strategy"])
            st.write("肌群参与："+"、".join(m for m,n in summary["muscle_frequency"].items() if n))
            first=next((s for s in plan["sessions"] if s["kind"]=="通用·力量"),plan["sessions"][0])
            from .exercises import CATALOG
            with st.container(border=True):
                st.markdown("**示例课："+first["title"]+"**")
                for spec in first["planned_specs"]:
                    e=CATALOG[spec["exercise_id"]]
                    st.caption(e["name"]+f' · {spec["target"]//60}分钟' if e["timed"] else e["name"]+f' · {spec["sets"]}×{spec["target"]} · '+e["equipment"])
            for note in plan["notes"][:3]:st.caption(note)
            if summary["missing_muscles"]:st.warning("当前时间下尚未覆盖："+"、".join(summary["missing_muscles"]))
            st.caption("18–64岁一般健康成人可使用自动计划；特殊情况会先进行适用性检查。")
        except ValueError as exc:
            valid=False;st.info(str(exc))
        if st.button("保存修改并返回训练" if editing else "创建账号并开始训练",type="primary",width="stretch",key="create_profile",disabled=not valid):
            from .training import active
            if editing and active(store,existing_key):st.error("先保存进行中的训练，再修改档案。")
            else:
                key=existing_key if editing else uuid4().hex
                ws=store.workspace(key)
                if ws.get("program"):store.save_report(key,{"task":"previous_program","result":ws["program"]})
                ws.update(onboarded=True,demo=False,program=create_program(proposed,store.logs(key)))
                for k in ("pending","training_draft","training_adjustment"):ws.pop(k,None)
                store.save_profile(key,asdict(proposed));store.save_workspace(key,ws)
                st.session_state.update(profile_id=key,account_signed_out=False,edit_onboarding=False,new_profile=False)
                st.query_params["profile"]=key
                st.session_state.pop("onboarding_seed",None)
                st.rerun()
        if not editing and st.button("先体验示例",key="demo_preview"):
            example=Profile(name="体验者",equipment="健身房",days=[0,2,5],minutes=45)
            key="preview-"+uuid4().hex[:8];store.save_profile(key,asdict(example))
            store.save_workspace(key,{"onboarded":True,"demo":True,"program":create_program(example,[])})
            st.session_state.update(profile_id=key,account_signed_out=False,edit_onboarding=False,new_profile=False)
            st.query_params["profile"]=key
            st.rerun()
        if st.session_state.get("edit_onboarding") and st.button("取消，返回训练" if editing else "取消，返回账号选择",key="cancel_profile"):
            st.session_state.update(edit_onboarding=False,new_profile=False)
            st.session_state.pop("onboarding_seed",None);st.rerun()
