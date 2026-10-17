"""拍照记餐为主，手动记录为补充。"""
import hashlib
import streamlit as st
from .ui import context
from .domain import local_today,screen
from .calories import energy_budget,day_summary,intake_row,label_energy
from .fitness_ui import date_label,kcal_range
from .food_vision import vision_config,estimate_photo,prepare_photo
from .ai_config import PROVIDERS

MEALS=["早餐","午餐","晚餐","加餐"]


def _budget_settings(store,key,p,ws,budget):
    with st.expander("热量目标"):
        st.caption(f'维持热量约{budget["tdee"]} kcal/天；根据档案估算，需结合体重趋势调整。')
        if p.goal=="减脂":ratio=st.slider("热量缺口",0,20,round(-budget["ratio"]*100),format="%d%%",key="energy_ratio")/-100
        elif p.goal=="增肌":ratio=st.slider("热量盈余",0,10,round(budget["ratio"]*100),format="%d%%",key="energy_ratio")/100
        else:ratio=0;st.caption("当前使用维持热量。")
        preview=energy_budget(p,ratio)
        st.write(f'每日目标 {preview["target"]} kcal')
        if preview["limited"]:st.caption("目标已达到当前计算下限，请结合实际情况评估。")
        if st.button("保存目标",key="save_energy_ratio",disabled=bool(screen(p,store.logs(key)))):
            latest=store.workspace(key);latest["energy_settings"]={"ratio":ratio,"goal":p.goal};store.save_workspace(key,latest);st.rerun()
        st.caption(budget["method"])


def _photo_entry(store,key,day):
    config=vision_config(st.session_state)
    if st.session_state.pop("photo_clear_description",False):st.session_state.pop("photo_description",None)
    st.subheader("拍照记录")
    st.caption("拍清整份餐食，补充份量后识别；保存前可修改热量。")
    epoch=st.session_state.get("photo_epoch",0)
    source=st.segmented_control("照片来源",["上传照片","拍摄照片"],default="上传照片",key="photo_source",label_visibility="collapsed")
    if source=="拍摄照片":photo=st.camera_input("拍摄餐食",resolution="720p",key=f'food_camera_{epoch}')
    else:photo=st.file_uploader("选择餐食照片",type=["jpg","jpeg","png","webp"],key=f'food_photo_{epoch}',max_upload_size=10)
    description=st.text_input("份量补充（选填）",placeholder="例如：米饭半碗、鸡腿去皮、酱汁没吃完",key="photo_description",max_chars=1200)
    fingerprint=(key,day.isoformat(),hashlib.sha256(photo.getvalue()).hexdigest() if photo else None,description,config.mode,config.provider,config.model,config.base_url,
                 hashlib.sha256(config.api_key.encode()).hexdigest())
    if photo:
        try:
            preview=prepare_photo(photo.getvalue())
            st.image(preview,width=320,alt="待识别的餐食照片")
        except ValueError as exc:st.warning(str(exc));return
    provider=PROVIDERS.get(config.provider,{}).get("label","当前图片服务")
    if config.configured and config.enabled:st.caption(f'点击识别将把这张照片和补充说明发送至{provider}，原图不保存到餐食记录。')
    else:
        st.caption("拍照识别需要图片模型。配置前可以使用下方的手动记录。")
        if st.button("配置拍照识别",key="photo_settings"):
            from .ui import settings
            settings()
    if st.button("识别食物与热量",type="primary",width="stretch",key="analyze_photo",disabled=photo is None or not config.configured or not config.enabled):
        with st.spinner("正在识别食物…"):result,status=estimate_photo(photo.getvalue(),description,config)
        st.session_state.photo_result={"fingerprint":fingerprint,"result":result,"status":status}
    saved=st.session_state.get("photo_result",{})
    if saved.get("fingerprint")!=fingerprint:return
    result=saved.get("result")
    if not result:st.warning(saved.get("status","识别未完成"));return
    st.subheader("确认餐食")
    for item in result["foods"]:
        with st.container(horizontal=True,horizontal_alignment="distribute"):
            st.write("**"+item["name"]+"** · "+item["portion"])
            st.caption(kcal_range(item["kcal_low"],item["kcal_high"])+" kcal")
    st.caption("照片无法准确称重或判断用油量，以下为估算范围。")
    with st.expander("份量假设"):
        for note in result["assumptions"]+result["missing"]:st.caption(note)
    confirm_key=hashlib.sha256(repr(fingerprint).encode()).hexdigest()[:16]
    with st.form("confirm_photo_"+confirm_key):
        a,b=st.columns(2)
        name=a.text_input("餐食名称",value="、".join(f["name"] for f in result["foods"])[:100],max_chars=100,key="photo_meal_name_"+confirm_key)
        meal=b.selectbox("餐次",MEALS,index=1,key="photo_meal_type_"+confirm_key)
        a,b=st.columns(2)
        low=a.number_input("热量下限（kcal）",0,10000,int(result["kcal_low"]),key="photo_low_"+confirm_key)
        high=b.number_input("热量上限（kcal）",0,10000,int(result["kcal_high"]),key="photo_high_"+confirm_key)
        st.caption("按实际吃下的份量修改；配菜、饮料和酱料请一并考虑。")
        if st.form_submit_button("保存餐食",type="primary",width="stretch",key="save_photo_meal"):
            try:
                row=intake_row(name,"照片",low,high,"AI照片估算",day,description)
                row.update(meal_type=meal,foods=result["foods"],assumptions=result["assumptions"],model=config.model,estimate_low=result["kcal_low"],estimate_high=result["kcal_high"])
                store.save_intake(key,row)
                st.session_state.pop("photo_result",None);st.session_state.photo_epoch=epoch+1;st.session_state.photo_clear_description=True;st.toast("餐食已保存");st.rerun()
            except ValueError as exc:st.warning(str(exc))


def manual_entry(store,key,day):
    if st.session_state.pop("manual_food_clear",False):
        for field in ("intake_name","intake_low","intake_high","intake_note","label_energy"):st.session_state.pop(field,None)
    with st.expander("手动记录"):
        method=st.segmented_control("输入方式",["输入热量","营养标签"],default="输入热量",key="intake_method") or "输入热量"
        with st.form("manual_food7"):
            a,b=st.columns(2)
            name=a.text_input("食物名称",max_chars=100,key="intake_name")
            meal=b.selectbox("餐次",MEALS,index=1,key="intake_meal")
            if method=="营养标签":
                a,b=st.columns(2)
                energy=a.number_input("标签能量",0.,10000.,value=None,key="label_energy");unit=b.selectbox("能量单位",["kcal","kJ"],key="label_unit")
                base=a.number_input("标签份量（g/ml/份）",.1,10000.,100.,key="label_base");portion=b.number_input("食用份量（同单位）",.1,10000.,100.,key="label_portion")
                low=high=label_energy(energy,unit,base,portion) if energy is not None else None;source="营养标签"
            else:
                a,b=st.columns(2);low=a.number_input("热量（kcal）",0,10000,value=None,key="intake_low")
                high=b.number_input("上限（选填）",0,10000,value=None,key="intake_high");high=low if high is None else high;source="手动输入"
            note=st.text_input("份量备注",max_chars=500,key="intake_note")
            if st.form_submit_button("保存餐食",type="primary",width="stretch",key="save_intake"):
                try:
                    row=intake_row(name,"手动",low,high,source,day,note);row["meal_type"]=meal;store.save_intake(key,row);st.session_state.manual_food_clear=True;st.toast("餐食已保存");st.rerun()
                except ValueError as exc:st.warning(str(exc))


def meal_list(store,key,rows,day,allow_restore=False):
    selected=[r for r in rows if r["day"]==day.isoformat()]
    if not selected:st.caption("暂无饮食记录")
    for row in selected:
        with st.container(border=True,gap="xsmall"):
            with st.container(horizontal=True,horizontal_alignment="distribute",vertical_alignment="center"):
                st.write("**"+row["name"]+"**")
                st.write(kcal_range(row["kcal_low"],row["kcal_high"])+" kcal")
            st.caption(row.get("meal_type",row.get("scene",""))+" · "+row["source"]+(" · 已删除" if row.get("void") else ""))
            with st.expander("查看详情"):
                if row.get("note"):st.write(row["note"])
                for food in row.get("foods",[]):st.caption(food["name"]+" · "+food["portion"]+" · "+kcal_range(food["kcal_low"],food["kcal_high"])+" kcal（识别估算）")
                if st.button("恢复记录" if row.get("void") else "删除记录",key="food_manage_"+row["id"]):
                    store.void_intake(key,row["id"],not row.get("void",False));st.rerun()


def nutrition_page():
    store,key,p,ws=context();today=local_today()
    with st.container(horizontal=True,horizontal_alignment="distribute",vertical_alignment="center"):
        st.title("饮食");st.caption(date_label(today))
    day=st.date_input("记录日期",today,max_value=today,key="food_selected_day")
    settings=ws.get("energy_settings",{})
    budget=energy_budget(p,settings.get("ratio") if settings.get("goal")==p.goal else None)
    rows=store.intakes(key);complete=day.isoformat() in ws.get("complete_food_days",[])
    summary=day_summary(rows,budget["target"],budget["tdee"],complete,day)
    a,b,c=st.columns(3,wrap=False)
    a.metric("每日目标",f'{budget["target"]}',help="kcal",border=True)
    b.metric("已记录",kcal_range(summary["low"],summary["high"]),help="kcal；估算区间",border=True)
    if summary["remaining_low"]>=0:label="剩余";remaining=kcal_range(summary["remaining_low"],summary["remaining_high"])
    elif summary["remaining_high"]<0:label="超出目标";remaining=kcal_range(-summary["remaining_high"],-summary["remaining_low"])
    else:label="距目标";remaining=kcal_range(summary["remaining_low"],summary["remaining_high"])
    c.metric(label,remaining,help="kcal；根据已记录餐食计算。距目标的正值表示剩余，负值表示超出。",border=True)
    st.caption("单位：kcal · 未记录的食物未计入")
    _photo_entry(store,key,day)
    manual_entry(store,key,day)
    st.subheader("当日餐食")
    meal_list(store,key,rows,day)
    if any(r["day"]==day.isoformat() for r in rows):
        signature=(key,day.isoformat(),tuple(r["id"] for r in rows))
        if st.session_state.get("food_complete_signature")!=signature:
            st.session_state.food_complete_signature=signature;st.session_state.pop("food_day_complete",None)
        confirmed=st.checkbox("当日饮食已记录完整",value=complete,key="food_day_complete")
        if confirmed!=complete:
            latest=store.workspace(key);days=set(latest.get("complete_food_days",[]))
            if confirmed:days.add(day.isoformat())
            else:days.discard(day.isoformat())
            latest["complete_food_days"]=sorted(days);store.save_workspace(key,latest);st.rerun()
        if summary["estimated_gap"]:st.caption("相对维持热量的估计差额："+kcal_range(*summary["estimated_gap"])+" kcal（正值为缺口）")
    _budget_settings(store,key,p,ws,budget)
