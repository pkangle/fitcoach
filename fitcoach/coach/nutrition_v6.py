"""能量预算、摄入范围、标签换算和趋势复盘。"""
from datetime import timedelta
import streamlit as st
from .ui import context,reference_panel
from .domain import local_today,screen
from .calories import energy_budget,label_energy,intake_row,day_summary,weight_trend,estimate_meal
from .ai_config import ai_status
from .knowledge import load_sources


def nutrition_page():
    store,key,p,ws=context();today=local_today();service=ai_status(st.session_state)
    st.caption("动知 / 能量账本");st.title("算清目标，再记真实吃了多少。")
    st.write("食堂和外卖不再套同一份食谱。记录实际食物、份量与热量来源；不知道的油酱和分量保留为范围。")
    settings=ws.get("energy_settings",{})
    budget=energy_budget(p,settings.get("ratio") if settings.get("goal")==p.goal else None)
    with st.container(horizontal=True):
        st.metric("估算维持热量",f'{budget["tdee"]} kcal',border=True)
        st.metric("每日摄入目标",f'{budget["target"]} kcal',border=True)
        st.metric("目标缺口" if budget["adjustment_kcal"]<0 else "目标盈余",f'{abs(budget["adjustment_kcal"])} kcal',border=True)
    st.caption(budget["method"])
    reasons=screen(p,store.logs(key))
    if reasons:st.warning("此档案暂不提供自动饮食处方，数字只作公式演示："+"；".join(reasons))
    with st.expander("调整目标 / 查看计算过程"):
        st.write(f'静息代谢估算 {budget["bmr"]} kcal；一般健康运动者蛋白质参考 {budget["protein_g"][0]}–{budget["protein_g"][1]}g/天。')
        if p.goal=="减脂":ratio=st.slider("相对维持热量的缺口",0,20,round(-budget["ratio"]*100),format="%d%%",key="energy_ratio")/-100
        elif p.goal=="增肌":ratio=st.slider("相对维持热量的盈余",0,10,round(budget["ratio"]*100),format="%d%%",key="energy_ratio")/100
        else:ratio=0;st.caption("维持／未确定目标时先采用维持估算。")
        preview=energy_budget(p,ratio)
        st.caption(f'调整后约{preview["target"]} kcal/天。具体百分比是项目起步设置，不是指南给出的个人处方。')
        if preview["limited"]:st.caption("已触及项目保守下限，不能继续压低；此下限不代表适合每个人。")
        if st.button("采用这个热量目标",key="save_energy_ratio",disabled=bool(reasons)):
            latest=store.workspace(key);latest["energy_settings"]={"ratio":ratio,"goal":p.goal};store.save_workspace(key,latest);st.rerun()
    rows=store.intakes(key);complete=today.isoformat() in ws.get("complete_food_days",[])
    signature=(key,today.isoformat(),tuple(r["id"] for r in rows))
    if st.session_state.get("food_complete_signature")!=signature:
        st.session_state.food_complete_signature=signature
        st.session_state.pop("food_day_complete",None)
    summary=day_summary(rows,budget["target"],budget["tdee"],complete)
    st.subheader("今天的摄入账本");st.write(f'{summary["entries"]}条 · {summary["low"]}–{summary["high"]} kcal')
    if summary["estimated_gap"]:st.caption(f'记录已确认完整。相对估算维持热量的能量差：{summary["estimated_gap"][0]}–{summary["estimated_gap"][1]} kcal，正值为缺口、负值为盈余；仍不是实测消耗。')
    else:st.caption(f'与摄入目标的差额：{summary["remaining_low"]}–{summary["remaining_high"]} kcal；记录不完整时，不宣称实际热量缺口。')
    confirmed=st.checkbox("今天正餐、零食和饮料已记完整",value=complete,key="food_day_complete")
    if confirmed!=complete:
        latest=store.workspace(key);days=set(latest.get("complete_food_days",[]))
        if confirmed:days.add(today.isoformat())
        else:days.discard(today.isoformat())
        latest["complete_food_days"]=sorted(days);store.save_workspace(key,latest);st.rerun()
    add,trend=st.tabs(["记录一餐 / 营养标签换算","体重趋势与AI复盘"])
    with add:
        scene=st.segmented_control("这餐来自哪里？",["食堂","外卖","包装食品","自煮"],default="食堂",key="intake_scene") or "食堂"
        st.caption({"食堂":"注明实际打饭、菜的份量。油和汤汁不明时使用范围。","外卖":"优先用商家公开营养信息；注明加饭、酱料、饮料及剩余份量。","包装食品":"按包装每100g/100ml或每份标示，计算实际吃掉的数量。","自煮":"按实际食材、用油与分餐比例，不把整锅热量当一份。"}[scene])
        method=st.radio("记录方式",["手动输入热量或范围","按营养标签换算","AI估算这餐"],key="intake_method")
        if method=="AI估算这餐":
            desc=st.text_area("描述食物、分量、做法、酱料和饮料",placeholder="例如：鸡腿饭，熟米饭约200g，一个带皮鸡腿，半盒青菜，酱汁吃一半，无饮料",key="meal_description")
            if st.button("让AI估算范围",key="ai_estimate_meal",disabled=not service["enabled"] or not desc.strip()):
                with st.spinner("AI正在估算份量与不确定性…"):result,status=estimate_meal(desc,scene,st.session_state.get("ai_key",""),st.session_state.get("ai_model",""))
                st.session_state.ai_meal_estimate={"result":result,"status":status,"description":desc,"scene":scene,"profile":key}
            saved=st.session_state.get("ai_meal_estimate",{})
            result=saved.get("result") if saved.get("description")==desc and saved.get("scene")==scene and saved.get("profile")==key else None
            if not service["enabled"]:st.info("AI 服务未配置。可先手动记录，或到「设置 → AI 服务」配置个人连接。")
            if result:
                st.write(f'AI估算：{result["kcal_low"]}–{result["kcal_high"]} kcal')
                for note in result["assumptions"][:6]:st.caption(str(note))
                for note in result.get("missing",[])[:4]:st.caption("待确认："+str(note))
                with st.form("confirm_ai_meal"):
                    name=st.text_input("餐食名称",max_chars=100,key="ai_meal_name")
                    a,b=st.columns(2);lo=a.number_input("确认热量下限",0,10000,int(result["kcal_low"]));hi=b.number_input("确认热量上限",0,10000,int(result["kcal_high"]))
                    if st.form_submit_button("确认估算后记入账本",key="save_ai_meal",type="primary"):
                        try:store.save_intake(key,intake_row(name,scene,lo,hi,"AI估算待校正",note=desc));st.session_state.pop("ai_meal_estimate",None);st.rerun()
                        except ValueError as exc:st.warning(str(exc))
            elif saved:st.caption(saved.get("status",""))
        else:
            with st.form("intake_record"):
                name=st.text_input("这餐/食物的名称",placeholder="例如：午餐鸡腿饭 / 牛奶一盒",max_chars=100,key="intake_name")
                day=st.date_input("食用日期",today,max_value=today,key="intake_day")
                if method=="按营养标签换算":
                    a,b=st.columns(2);energy=a.number_input("标签能量数值",0.,10000.,value=None,key="label_energy");unit=b.selectbox("标签能量单位",["kcal","kJ"],key="label_unit")
                    base=a.number_input("标签对应数量（g/ml/份）",.1,10000.,100.,key="label_base");portion=b.number_input("实际吃掉数量（同一单位）",.1,10000.,100.,key="label_portion")
                    lo=hi=label_energy(energy,unit,base,portion) if energy is not None else None;source="营养标签"
                    st.caption("标签能量 × 实际份量 ÷ 标签份量；kJ除以4.184变为kcal。数量单位请保持一致。")
                else:
                    a,b=st.columns(2);lo=a.number_input("热量下限 / kcal",0,10000,value=None,key="intake_low");hi=b.number_input("热量上限 / kcal（可留空表示确定数值）",0,10000,value=None,key="intake_high");hi=lo if hi is None else hi;source="手动输入"
                    st.caption("可靠标示可填相同数值；不确定时记录范围，不能只凭菜名假装精确。")
                note=st.text_input("来源/份量备注",max_chars=500,key="intake_note")
                if st.form_submit_button("保存这条摄入",type="primary",key="save_intake"):
                    try:store.save_intake(key,intake_row(name,scene,lo,hi,source,day,note));st.rerun()
                    except ValueError as exc:st.warning(str(exc))
        if rows:
            st.dataframe([{"日期":r["day"],"名称":r["name"],"场景":r["scene"],"kcal范围":f'{r["kcal_low"]}–{r["kcal_high"]}',"来源":r["source"],"备注":r["note"]} for r in reversed(rows[-30:])],hide_index=True,alt="最近30条真实摄入及其来源")
        all_rows=store.intakes(key,include_void=True)
        if all_rows:
            with st.expander("记错了？撤销 / 恢复记录"):
                by_id={r["id"]:r for r in all_rows}
                entry=st.selectbox("选择记录",list(by_id),format_func=lambda eid:by_id[eid]["day"]+" · "+by_id[eid]["name"]+("（已撤销）" if by_id[eid].get("void") else ""),key="manage_intake")
                if st.button("恢复这条记录" if by_id[entry].get("void") else "撤销这条记录",key="void_intake"):
                    store.void_intake(key,entry,not by_id[entry].get("void",False));st.rerun()
    with trend:
        with st.form("weight_record"):
            a,b=st.columns(2);day=a.date_input("称重日期",today,max_value=today,key="weight_day");weight=b.number_input("实测体重 / kg",30.,200.,float(p.weight),step=.1,key="measured_weight")
            st.caption("尽量在相近条件称重，例如晨起如厕后；档案体重不冒充今日实测。")
            if st.form_submit_button("保存实测体重",key="save_weight"):
                try:store.save_measurement(key,day,weight);st.rerun()
                except ValueError as exc:st.warning(str(exc))
        measurements=store.measurements(key);result=weight_trend(measurements)
        if measurements:
            import pandas as pd
            st.line_chart(pd.DataFrame(measurements).set_index("day"),alt="真实称重记录")
        if result["ready"]:st.write(f'前7天均值{result["previous"]} kg → 最近7天{result["current"]} kg；变化{result["change"]:+.2f} kg。')
        st.caption(result["note"])
        if st.button("AI结合摄入与体重趋势复盘",key="ai_energy_review",disabled=not service["enabled"]):
            from .llm import structured_coach
            with st.spinner("AI正在核对记录完整性和趋势…"):
                reply,status=structured_coach('输出{"text":"中文复盘"}，最多500字。结合预算、摄入范围、完整性和体重均值解释事实及下一步记录建议。'
                    '记录不完整不能声称实际缺口；体重变化不等于脂肪变化。不编造已吃食物、不保证速度、不自动减少目标热量。只引用提供来源。',
                    {"budget":budget,"today":summary,"records":[r for r in rows if r["day"]>=(today-timedelta(days=13)).isoformat()],"trend":result,"evidence":[d for d in load_sources() if d["id"] in ("NIDDK-ENERGY","ISSN-PROTEIN-2017")]},st.session_state.get("ai_key",""),st.session_state.get("ai_model",""))
            st.session_state.energy_review=(reply or {}).get("text") or status
        if st.session_state.get("energy_review"):st.write(st.session_state.energy_review)
    reference_panel([d for d in load_sources() if d["id"] in ("NIDDK-ENERGY","ISSN-PROTEIN-2017")])
