"""计划卡片 → 记录动作 → 保存训练。主页面不展示输入表单。"""
import time
import streamlit as st
from .ui import context
from .domain import local_today
from .exercises import CATALOG
from .journey import next_session,can_train
from .training import active,draft,start,mutate,active_seconds
from .programming import ENGINE_VERSION
from .programming_v6 import profile_signature
from .fitness_ui import date_label,short_title


def get_draft(store,key,p,ws):
    program=ws.get("program",{});session=next_session(program)
    if not session:return None,None
    cache=ws.get("training_draft",{})
    if cache.get("source_revision")!=program["revision"] or cache.get("source_id")!=session["id"] or cache.get("engine_version")!=ENGINE_VERSION or cache.get("profile_signature")!=profile_signature(p):
        from .training_stats import sync_draft
        cache=draft(p,session,store.workouts(key));cache["source_revision"]=program["revision"]
        sync_draft(program,session,p,cache);ws["training_draft"]=cache
        for field in ("training_adjustment","ai_proposal"):ws.pop(field,None)
        store.save_workspace(key,ws)
    return cache,session


def complete_set(workout_id,item_id,set_id,completed):
    store,key,_,_=context();w=active(store,key)
    if not w or not w.get("warmup_done"):
        st.session_state.v7_quick_set={"profile":key,"workout_id":workout_id,"item_id":item_id,"set_id":set_id,"completed":completed}
        st.session_state.v7_begin=True
        return
    try:
        if w["id"]!=workout_id:raise ValueError("训练已更新，请重新选择。")
        mutate(store,key,w["id"],w["version"],"set_completed",item_id=item_id,set_id=set_id,completed=completed)
    except ValueError as exc:st.session_state.v7_record_notice=str(exc)


def close_dialog():
    for key in ("v7_begin","v7_record_item","v7_finish","v7_quick_set"):st.session_state.pop(key,None)


def _tutorial(e,prefix,novice,movement=None,workout=None,p=None):
    with st.expander("动作教学与设置" if novice else "动作详情与设置"):
        st.markdown("**容易做错**")
        for error in e.get("common_errors",[]):st.write(error)
        if movement and not e["timed"]:
            st.caption("用力程度："+movement.get("rir","保留2–3次余力"))
            if movement.get("progress_note"):st.caption(movement["progress_note"])
        if e.get("video_page"):
            st.link_button("观看教学视频",e["video_page"],icon=":material/play_circle:",key=prefix+"_video")
            st.caption(e.get("publisher","")+" · "+e.get("media_title",""))
            if e.get("video_match")!="exact":st.caption(e.get("media_notes","相关动作教学，请留意器材和握法差异。"))
            if e.get("player") and st.checkbox("在页面内播放",key=prefix+"_play"):
                st.iframe(e["player"],height=300,alt=e["name"]+"教学视频")
        else:st.caption("暂无对应动作视频。")
        if st.button("有疑问？问教练",key=prefix+"_ask",icon=":material/chat:"):
            from .coach_dialog import coach_dialog
            st.session_state.coach_dialog_exercise=e["id"]
            coach_dialog()
        if workout and workout.get("status")=="in_progress":
            st.divider()
            adjust_movement(movement,workout)


def movement_card(i,workout,p,index):
    e=CATALOG[i["exercise_id"]];sets=[s for s in i["sets"] if s["status"]!="replaced"]
    if not sets:return
    done=sum(s["status"] in ("done","checked") for s in sets)
    with st.container(border=True,key="workout_card_"+i["id"],gap="small"):
        with st.container(horizontal=True,horizontal_alignment="distribute",vertical_alignment="center"):
            st.subheader(i["name"],width="content")
            if workout.get("status") in ("in_progress","paused"):
                st.caption(f'{done}/{len(sets)}组' if not e["timed"] else "已完成" if done else "待完成",width="content")
        if e["timed"]:st.caption(f'{sets[0]["target"]//60}分钟 · 有氧')
        else:
            equipment="器械" if e["equipment"]=="固定器械" else e["equipment"]
            st.caption(f'{equipment} · {len(sets)}组 × {sets[0]["target"]}次'+("/侧" if e.get("seconds_per_rep")==8 else "")+f' · 休息{sets[0]["rest"]}秒')
        st.markdown("**要点：** "+e["cue"])
        with st.container(key="set_grid_"+i["id"],horizontal=True,horizontal_alignment="left",gap="small"):
            for n,s in enumerate(sets,1):
                completed=s["status"] in ("done","checked")
                label="已跳过" if s["status"]=="skipped" else ("✓ 已完成" if completed else "完成有氧") if e["timed"] else f'✓ {n}' if completed else str(n)
                st.button(label,key="complete_set_"+s["id"],width=110 if e["timed"] else 56,type="primary" if completed else "secondary",
                    disabled=s["status"]=="skipped",help=("点击撤销完成" if completed else "点击标记完成") if e["timed"] else f'第{n}组，'+("已完成，点击撤销" if completed else "点击标记完成"),
                    on_click=complete_set,args=(workout["id"],i["id"],s["id"],not completed))
        _tutorial(e,"teach7_"+i["id"],p.experience=="新手",i,workout,p)


@st.dialog("开始训练",width="small",on_dismiss=close_dialog)
def begin_dialog(store,key,p,cache):
    st.write(f'先完成约{cache.get("warmup_minutes",6)}分钟热身。')
    st.caption("轻度有氧、关节活动，再用轻负荷熟悉今天的动作。")
    with st.form("warmup7"):
        pain=st.checkbox("今天有疼痛或不适",key="preworkout_pain")
        if st.form_submit_button("热身完成，开始训练",type="primary",key="warmup_complete",width="stretch"):
            if pain:st.warning("请先暂停训练，处理不适。")
            else:
                try:
                    queued=st.session_state.get("v7_quick_set")
                    if queued and (queued["profile"]!=key or queued["workout_id"]!=cache["id"]):
                        close_dialog();st.session_state.v7_record_notice="计划已更新，请重新选择组。";st.rerun()
                    w=active(store,key) or start(store,key,cache,p)
                    # start() returns the saved workout; IDs remain stable for the selected card.
                    w=mutate(store,key,w["id"],w["version"],"warmup")
                    if queued:
                        mutate(store,key,w["id"],w["version"],"set_completed",item_id=queued["item_id"],set_id=queued["set_id"],completed=queued["completed"])
                        st.session_state.pop("v7_quick_set",None)
                    st.session_state.pop("v7_begin",None);st.rerun()
                except ValueError as exc:st.warning(str(exc))


def adjust_movement(i,w):
    store,key,_,_=context();e=CATALOG[i["exercise_id"]]
    sets=[s for s in i["sets"] if s["status"]!="replaced"]
    with st.container():
        st.markdown("**调整动作**")
        from .catalog_v6 import filter_catalog
        available=filter_catalog(CATALOG,w["equipment"],w.get("gym_resources"))
        choices=[eid for eid,c in available.items() if eid!=e["id"] and c["pattern"]==e["pattern"] and c["primary"]==e["primary"]]
        if choices and any(s["status"]=="pending" for s in sets):
            chosen=st.selectbox("替代动作",choices,format_func=lambda eid:CATALOG[eid]["name"],key="replacement7_"+i["id"])
            if st.button("更换动作",key="replace7_"+i["id"]):
                try:mutate(store,key,w["id"],w["version"],"replace",item_id=i["id"],exercise_id=chosen);st.rerun()
                except ValueError as exc:st.warning(str(exc))
        if st.button("跳过未完成的组",key="skip7_"+i["id"],disabled=not any(s["status"]=="pending" for s in sets)):
            try:mutate(store,key,w["id"],w["version"],"skip_card",item_id=i["id"]);st.rerun()
            except ValueError as exc:st.warning(str(exc))


@st.dialog("保存训练",width="small",on_dismiss=close_dialog)
def finish_dialog(store,key,w):
    count=sum(s["status"] in ("done","checked") for i in w["items"] if not CATALOG[i["exercise_id"]]["timed"] for s in i["sets"])
    st.write(f'已完成{count}组，放松后保存本次训练。')
    with st.form("finish7"):
        minutes=st.number_input("训练时长（分钟）",0,300,min(300,max(0,round(active_seconds(w)/60))),key="actual_workout_minutes")
        fatigue=st.select_slider("训练感受",options=list(range(11)),value=5,help="0很轻松，10非常吃力",key="workout_fatigue")
        pain=st.checkbox("训练中有疼痛或不适",key="workout_pain")
        note=st.text_input("备注",max_chars=500,key="workout_note")
        if st.form_submit_button("保存训练",type="primary",width="stretch",key="finish_training"):
            try:
                mutate(store,key,w["id"],w["version"],"finish",minutes=minutes,fatigue=fatigue,pain=pain,note=note)
                for k in ("v7_finish","v7_record_item","v7_begin","v7_quick_set"):st.session_state.pop(k,None)
                st.session_state.training_finished=True;st.rerun()
            except ValueError as exc:st.warning(str(exc))


@st.fragment(run_every="1s")
def rest_clock():
    store,key,_,_=context();w=active(store,key)
    if not w or w["status"]=="paused":return
    remain=max(0,int(w.get("rest_until",0)-time.time()))
    with st.container(key="rest_corner"):
        with st.popover(f'休息 {remain//60:02d}:{remain%60:02d}' if remain else "休息计时",icon=":material/timer:",width="stretch"):
            seconds=st.selectbox("休息时长",[60,90,120,180],index=2,key="corner_duration")
            a,b=st.columns(2)
            if a.button("开始",key="corner_start"):mutate(store,key,w["id"],w["version"],"rest",seconds=seconds)
            if b.button("停止",key="corner_stop"):mutate(store,key,w["id"],w["version"],"rest",seconds=0)


def training_page():
    store,key,p,ws=context();w=active(store,key)
    if notice:=st.session_state.pop("v7_record_notice",None):st.warning(notice)
    with st.container(horizontal=True,horizontal_alignment="distribute",vertical_alignment="center"):
        st.title("今日训练",width="content")
        st.caption(date_label(local_today()),width="content")
    if st.session_state.get("training_finished",False):
        st.success("训练已保存")
        finished=next((x for x in store.workouts(key) if x["status"] in ("completed","ended_early")),None)
        if finished:
            with st.container(border=True):
                st.subheader(short_title(finished["title"]))
                count=sum(s["status"] in ("done","checked") for i in finished["items"] if not CATALOG[i["exercise_id"]]["timed"] for s in i["sets"])
                st.write(f'完成{count}组 · {finished["actual_minutes"]}分钟')
                st.caption("记录已保存，可在我的记录中查看。")
        with st.container(horizontal=True):
            if st.button("查看训练记录",key="view_saved_workout",type="primary"):
                st.session_state.pop("training_finished",None);st.switch_page("app_pages/progress.py")
            if st.button("查看后续计划",key="view_next_plan"):
                st.session_state.pop("training_finished",None);st.rerun()
        return
    reasons=can_train(p,store.logs(key),ws)
    if reasons:
        st.warning("；".join(reasons))
        if w and st.button("结束训练",key="blocked_finish"):finish_dialog(store,key,w)
        return
    if w and w["status"]=="paused":
        st.info("训练已暂停")
        if st.button("继续训练",type="primary",key="resume_workout"):
            mutate(store,key,w["id"],w["version"],"resume");st.rerun()
        if st.button("结束训练",key="open_finish"):
            st.session_state.v7_finish=True
        if st.session_state.get("v7_finish"):finish_dialog(store,key,w)
        return
    cache,session=(w,None) if w else get_draft(store,key,p,ws)
    if not cache:
        st.info("本周计划已完成。")
        if st.button("制定下周计划",type="primary"):st.switch_page("app_pages/week.py")
        return
    sets=[s for i in cache["items"] if not CATALOG[i["exercise_id"]]["timed"] for s in i["sets"] if s["status"]!="replaced"]
    counter_unit="组"
    if not sets:
        sets=[s for i in cache["items"] for s in i["sets"] if s["status"]!="replaced"];counter_unit="项"
    done=sum(s["status"] in ("done","checked") for s in sets)
    with st.container(border=True,key="training_overview",gap="small"):
        with st.container(horizontal=True,horizontal_alignment="distribute",vertical_alignment="center"):
            st.subheader(short_title(cache["title"]),width="content")
            st.caption(f'{done}/{len(sets)}{counter_unit}',width="content")
        st.caption(f'{p.goal} · {cache["equipment"]} · {p.experience} · 预计{cache.get("estimated_minutes",cache["budget"])}分钟')
        if session and session["date"]!=local_today().isoformat():st.caption("计划日期："+session["date"])
    if w:
        with st.container(horizontal=True):
            if not w.get("warmup_done") and st.button("完成热身",type="primary",key="start_workout"):st.session_state.v7_begin=True
            if st.button("结束训练",type="primary",key="open_finish"):st.session_state.v7_finish=True
            if st.button("暂停",key="pause_workout"):
                mutate(store,key,w["id"],w["version"],"pause");st.rerun()
        st.progress(done/max(1,len(sets)))
    else:
        with st.container(horizontal=True):
            if st.button("开始训练",type="primary",key="start_workout"):st.session_state.v7_begin=True
            if st.button("训练计划",key="go_week6"):st.switch_page("app_pages/week.py")
            with st.popover("调整训练",icon=":material/tune:",key="training_more"):
                from .training_ui import _adjustment_form
                _adjustment_form(store,key,ws,cache)
    st.caption("每完成一组，点击对应格子；再次点击可撤销。")
    with st.container(key="training_grid"):
        for n,i in enumerate(cache["items"]):
            if n%2==0:columns=st.columns(2,gap="medium")
            with columns[n%2]:movement_card(i,cache,p,n)
    if w:
        rest_clock()
        complete=all(s["status"] in ("done","checked","replaced") for i in cache["items"] for s in i["sets"])
        if complete:st.success("本次计划已完成，可以放松并保存训练。")
        with st.container(horizontal=True):
            if st.button("结束并保存训练",type="primary",key="bottom_finish"):st.session_state.v7_finish=True
            st.caption(f'本次已完成{done}/{len(sets)}{counter_unit}')
    else:
        with st.expander("训练安排说明"):
            st.write(cache["reason"])
            st.caption(f'{cache.get("warmup_minutes",6)}分钟热身 · 正式训练 · 3分钟放松')
            for note in cache.get("limits",[]):st.caption(note)
    if w and st.session_state.get("v7_finish"):finish_dialog(store,key,w)
    elif w and not w.get("warmup_done") and st.session_state.get("v7_begin"):begin_dialog(store,key,p,cache)
    elif not w and st.session_state.get("v7_begin"):begin_dialog(store,key,p,cache)
