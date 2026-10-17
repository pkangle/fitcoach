"""整堂课动作卡片、可选批量组记录和不阻断流程的角落计时。"""
import re
import time
from dataclasses import asdict
from pathlib import Path
import streamlit as st
from .domain import local_today
from .exercises import CATALOG
from .programming import ENGINE_VERSION
from .programming_v6 import profile_signature
from .training import active, draft, mutate, start, adopt_draft, facts
from .journey import next_session, can_train
from .ui import context

ASSETS=Path(__file__).resolve().parents[1]/"assets"/"equipment"


def _tutorial(e,prefix,novice):
    if novice and e.get("video_page"):
        st.link_button("观看中文教学 · "+e.get("publisher","原作者"),e["video_page"],icon=":material/play_circle:",key=prefix+"_video_link")
        st.caption(e.get("media_title",""))
        st.caption(e.get("media_notes",""))
        if e.get("player"):
            with st.expander("在这里看视频",expanded=e.get("video_match")=="exact"):
                st.iframe(e["player"],height=225,alt=e.get("media_title",e["name"])+"中文教学播放器")
    with st.expander("动作步骤与视频" if not novice else "展开准备姿势与细节",expanded=False):
        st.write(e.get("setup",e["steps"][0]))
        for n,step in enumerate(e["steps"],1):st.caption(f"{n}. {step}")
        if not novice and e.get("video_page"):st.link_button("需要时查看中文教学",e["video_page"],key=prefix+"_extra_video")
        if not e.get("video_page"):st.caption("尚未核验这个动作对应的视频，当前提供图文要领。")
        if e.get("related_course"):st.link_button("相关肌群整课（不作为这个动作示范）",e["related_course"],key=prefix+"_course")


def _exercise_header(movement,prefix,novice):
    e=CATALOG[movement["exercise_id"]]
    image,details=st.columns([1,3],vertical_alignment="center")
    with image:
        st.image(str(ASSETS/e.get("image","bodyweight.svg")),alt=("有氧" if e["timed"] else e["equipment"])+"示意图")
        st.caption("器材示意")
    with details:
        st.subheader(e["name"])
        if e["timed"]:st.badge(f'{movement["sets"][0]["target"]//60}分钟 · 有氧',color="green")
        else:
            st.badge(f'{len(movement["sets"])}组 × {movement["sets"][0]["target"]}次'+("/侧" if e.get("seconds_per_rep")==8 else ""),color="green")
            st.caption(e.get("muscle_detail",e["pattern"])+" · "+e["equipment"])
            st.caption(f'组间休息{movement["sets"][0]["rest"]}秒 · '+movement.get("rir","保留余力"))
    st.write(e["cue"])
    if movement.get("ramp_seconds"):st.caption("正式组前预留约1分钟：用较轻负荷试练并确认器材；试练不计正式组。更大重量可能需要更多热身与时间。")
    if movement.get("progress_note"):st.caption(movement["progress_note"])
    _tutorial(e,prefix,novice)
    return e


@st.fragment(run_every="1s")
def corner_clock():
    store,key,_,_=context();w=active(store,key)
    if not w or w["status"]=="paused":return
    with st.container(key="corner_timer",gap="xsmall"):
        remain=max(0,int(w.get("rest_until",0)-time.time()))
        label=f'休息 · {remain//60:02d}:{remain%60:02d}' if remain else "组间休息 · 计时"
        with st.popover(label,icon=":material/timer:",width="stretch"):
            st.caption("计时不阻断打卡；点击空白处收起。")
            seconds=st.selectbox("休息时长",[60,90,120,180],index=2,key="corner_duration")
            a,b=st.columns(2)
            if a.button("开始",key="corner_start"):
                mutate(store,key,w["id"],w["version"],"rest",seconds=seconds)
            if b.button("停止",key="corner_stop"):
                mutate(store,key,w["id"],w["version"],"rest",seconds=0)


def _ai_panel(store,key,p,ws,cache):
    from .ai_config import ai_status
    from .trainer_agent import plan_graph
    status=ai_status(st.session_state)
    with st.expander("AI教练",expanded=False):
        st.caption(status["label"]+(" · 已配置，可调用" if status["enabled"] else " · 当前未启用，以下计划由本地编排生成"))
        question=st.text_input("训练问题",placeholder="例如：想用器械代替自由重量",key="plan_ai_question")
        if st.button("获取训练建议",key="ai_plan_check",disabled=not status["enabled"]):
            from .conversation import classify
            if classify(question)[0]=="pain":
                st.warning("描述包含可能的不适，请先暂停本次训练并处理身体情况，不能用AI加量来测试疼痛。")
                return
            with st.spinner("AI正在读取档案、肌群安排和实际表现…"):
                result=plan_graph(st.session_state.get("ai_key",""),st.session_state.get("ai_model","")).invoke({
                    "base":cache,"profile":asdict(p),"history":[{"facts":facts(w),"fatigue":w.get("fatigue",0),"date":w.get("completed_on")} for w in store.workouts(key)[:4]],
                    "question":question,"weekly_summary":ws["program"].get("weekly_summary",{})})
            updated=result["result"]
            if updated.get("origin","").startswith("AI"):
                updated["version"]=cache["version"]+1
                updated["changes"]=["AI结合问题细化动作选择与说明，保留分化、器材、训练量上限和有氧约束。"]
                latest=store.workspace(key);latest["ai_proposal"]={"result":updated,"status":result["status"]};store.save_workspace(key,latest)
                st.rerun()
            else:st.warning(result["status"])
        if not status["enabled"]:
            st.caption("可在侧栏「偏好与设置」配置训练教练。")
            if st.button("AI服务设置",key="open_ai_settings"):
                from .ui import settings
                settings()
        proposal=ws.get("ai_proposal")
        if proposal and proposal["result"].get("source_revision")==cache.get("source_revision"):
            result=proposal["result"]
            st.markdown("**AI建议预览**");st.write(result["reason"])
            for i in result["items"]:st.caption(i["name"]+f' · {len(i["sets"])}组 × {i["sets"][0]["target"]}'+("秒" if CATALOG[i["exercise_id"]]["timed"] else "次"))
            if st.button("采用这份AI建议",key="adopt_ai_plan",type="primary"):
                try:
                    adopt_draft(store,key,result)
                    latest=store.workspace(key);latest.pop("ai_proposal",None);store.save_workspace(key,latest);st.rerun()
                except ValueError as exc:st.warning(str(exc))


def training_page():
    from .training_ui import _adjustment_form,_review_panel
    store,key,p,ws=context();w=active(store,key)
    if w:return render_active(store,key,p,ws,w,can_train(p,store.logs(key),ws))
    st.caption("动知 / 今日训练")
    st.title("你的整堂课，都在这里。")
    st.caption(f'档案：{p.experience} · {p.equipment} · 每周{len(p.days)}天 · 单次{p.minutes}分钟 · {p.goal}')
    finished=next((x for x in store.workouts(key) if x["status"] in ("completed","ended_early")),None)
    just_finished=bool(st.session_state.pop("training_finished",False))
    if just_finished:st.success("本次训练已保存，记录会用于下一次安排。仅打卡的组不会被当作已知次数来加量。")
    _review_panel(store,key,ws,finished,just_finished)
    if reasons:=can_train(p,store.logs(key),ws):st.warning("；".join(reasons));return
    program=ws.get("program",{});session=next_session(program)
    if not session:
        st.info("本周期已结束，请安排接下来的7天。")
        if st.button("安排新周期",key="go_new_cycle"):st.switch_page("app_pages/week.py")
        return
    cache=ws.get("training_draft",{})
    if cache.get("source_revision")!=program["revision"] or cache.get("source_id")!=session["id"] or cache.get("engine_version")!=ENGINE_VERSION or cache.get("profile_signature")!=profile_signature(p):
        cache=draft(p,session,store.workouts(key));cache["source_revision"]=program["revision"]
        from .training_stats import sync_draft
        sync_draft(program,session,p,cache)
        ws["training_draft"]=cache
        for name in ("training_adjustment","ai_proposal"):ws.pop(name,None)
        store.save_workspace(key,ws)
    with st.container(border=True):
        st.subheader(cache["title"])
        with st.container(horizontal=True):
            st.badge(session["date"],color="gray");st.badge("预计"+str(cache["estimated_minutes"])+"分钟",color="green")
            st.badge(cache["equipment"],color="gray");st.badge(p.experience,color="gray")
        if session["date"]!=local_today().isoformat():st.caption("这是下一次安排。提前练会再次检查同部位恢复，不会越过恢复约束。")
        if cache["equipment"]!=p.equipment:st.caption("本次临时条件与档案不同："+cache["equipment"])
        st.write(cache["reason"])
        st.caption(f'{cache.get("warmup_minutes",6)}分钟热身（含轻重量热身组） → 正式训练与休息 → 3分钟放松')
        if cache.get("cardio_minutes"):st.caption("有氧强度："+cache["aerobic_intensity"])
        for note in cache.get("limits",[]):st.caption(note)
    _adjustment_form(store,key,ws,cache)
    _ai_panel(store,key,p,ws,cache)
    with st.form("ready6"):
        pain=st.checkbox("今天有疼痛或不适，先暂停训练",key="preworkout_pain")
        if st.form_submit_button("开始本次训练",type="primary",key="start_workout"):
            if pain:
                ws["paused"]="开始前报告了不适，请先评估。";store.save_workspace(key,ws);st.rerun()
            try:start(store,key,cache,p);st.rerun()
            except ValueError as exc:st.warning(str(exc))
    st.subheader("今天的动作卡片")
    for n,i in enumerate(cache["items"]):
        if n%2==0:cols=st.columns(2)
        with cols[n%2],st.container(border=True):
            st.caption(f'动作 {n+1} / {len(cache["items"])}')
            _exercise_header(i,"preview6_"+i["id"],p.experience=="新手")
    if st.button("查看分化、肌群与本周训练量",key="go_week6"):st.switch_page("app_pages/week.py")


def render_active(store,key,p,ws,w,reasons):
    from .training_ui import _finish_form,_session_controls
    st.caption("训练中 / 按动作打卡，一次可保存多组")
    st.title(w["title"])
    all_sets=[s for i in w["items"] for s in i["sets"] if s["status"]!="replaced"]
    completed=sum(s["status"] in ("done","checked") for s in all_sets)
    st.progress(completed/max(1,len(all_sets)),text=f'已记录{completed}/{len(all_sets)}组或有氧段')
    if reasons:st.warning("；".join(reasons));_finish_form(store,key,w,False);return
    if st.session_state.get("show_finish_id")==w["id"]:
        _finish_form(store,key,w,True);return
    if w["status"]=="paused":
        st.info("已暂停，完成记录已保留。")
        if st.button("继续训练",key="resume_workout",type="primary"):
            mutate(store,key,w["id"],w["version"],"resume");st.rerun()
        _session_controls(store,key,w,paused=True);return
    if not w.get("warmup_done"):
        with st.container(border=True):
            st.markdown(f'**先完成约{w.get("warmup_minutes",6)}分钟热身**')
            st.write("低强度有氧提升体温，再活动本次要练的关节；每个主要动作先以轻重量试做。热身组不计入正式组。")
            if st.button("已热身，解锁动作打卡",key="warmup_complete",type="primary"):
                mutate(store,key,w["id"],w["version"],"warmup");st.rerun()
    st.caption("可练完一个动作后一次保存。留空实际次数时，只记录完成打卡；系统不会补造次数或据此自动加量。")
    for n,i in enumerate(w["items"]):
        if n%2==0:cols=st.columns(2)
        with cols[n%2],st.container(border=True):
            st.caption(f'动作 {n+1} / {len(w["items"])}')
            e=_exercise_header(i,"active6_"+i["id"],p.experience=="新手")
            pending=[s for s in i["sets"] if s["status"]=="pending"]
            done=[s for s in i["sets"] if s["status"] in ("done","checked")]
            st.caption(f'已记录{len(done)}组 · 剩余{len(pending)}组')
            if not pending and any(s["status"]=="replaced" for s in i["sets"]):st.caption("剩余组已移交替代动作，已完成的实际记录保留。")
            if done:st.caption("实际："+" / ".join("仅打卡" if s.get("actual") is None else str(s["actual"])+("秒" if e["timed"] else "次") for s in done))
            if pending:
                with st.form("card6_"+i["id"]):
                    actuals=st.text_input("实际完成分钟（可留空）" if e["timed"] else "实际每组次数，逗号分隔（可留空）",placeholder=str(pending[0]["target"]//60) if e["timed"] else ", ".join(str(s["target"]) for s in pending),key="card_actual_"+i["id"])
                    weight=st.number_input("单只哑铃 / kg" if e["equipment"]=="哑铃" else "总负荷 / kg（按器械标示）",0.,300.,0.,step=.5,key="card_weight_"+i["id"]) if e["equipment"] in ("哑铃","固定器械","杠铃") and not e["timed"] else 0
                    rir=st.selectbox("最后完成组大约还能做几次？",[None,0,1,2,3,4,5],format_func=lambda x:"未记录 / 不确定" if x is None else str(x)+("次或更多" if x==5 else "次"),key="card_rir_"+i["id"]) if not e["timed"] else None
                    if st.form_submit_button("完成这个动作 / 保存所填组",key="save_card_"+i["id"],type="primary",disabled=not w.get("warmup_done")):
                        try:
                            values=([round(float(actuals.strip())*60)] if actuals.strip() else []) if e["timed"] else [int(v.strip()) for v in re.split(r"[,，、\s]+",actuals.strip()) if v.strip()]
                            current=active(store,key)
                            mutate(store,key,current["id"],current["version"],"record_card",item_id=i["id"],actuals=values,weight=weight,rir=rir);st.rerun()
                        except (ValueError,TypeError) as exc:st.warning("未保存："+str(exc))
                with st.expander("器材占用 / 换动作 / 跳过剩余组"):
                    from .catalog_v6 import filter_catalog
                    allowed=filter_catalog(CATALOG,w["equipment"],w.get("gym_resources"))
                    choices=[eid for eid,c in allowed.items() if eid!=e["id"] and c["pattern"]==e["pattern"] and c["primary"]==e["primary"]]
                    if choices:
                        chosen=st.selectbox("替换尚未完成的组",choices,format_func=lambda eid:CATALOG[eid]["name"],key="board_replace_"+i["id"])
                        st.caption("保留已完成组；主练肌群相同，动作角度或阻力可能不同。")
                        if st.button("采用替代动作",key="board_adopt_"+i["id"],disabled=not w.get("warmup_done")):
                            try:
                                current=active(store,key);mutate(store,key,current["id"],current["version"],"replace",item_id=i["id"],exercise_id=chosen);st.rerun()
                            except ValueError as exc:st.warning(str(exc))
                    if st.button("跳过这个动作的剩余组",key="board_skip_"+i["id"]):
                        current=active(store,key);mutate(store,key,current["id"],current["version"],"skip_card",item_id=i["id"]);st.rerun()
            elif any(s["status"]=="checked" for s in done):
                if st.button("撤销这个动作的仅打卡记录",key="undo_card_"+i["id"]):
                    current=active(store,key);mutate(store,key,current["id"],current["version"],"undo_card",item_id=i["id"]);st.rerun()
    st.html("<style>.st-key-corner_timer{position:fixed;bottom:18px;right:18px;width:180px;z-index:100;background:var(--background-color,#fafaf7);box-shadow:0 6px 24px #0002;border-radius:12px;}@media(max-width:640px){.st-key-corner_timer{width:160px;right:8px;bottom:8px;}}</style>")
    corner_clock()
    _session_controls(store,key,w)
