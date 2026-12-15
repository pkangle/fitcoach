"""以一次能完成的训练为主线：预览、热身、逐组、休息、放松与复盘。"""
import time
from dataclasses import asdict

import streamlit as st

from .exercises import CATALOG, SUPPORT_GUIDES, alternatives
from .training import active, draft, start, mutate, facts, adjust_draft, adopt_draft, active_seconds
from .trainer_agent import plan_graph, review
from .llm import structured_coach
from .journey import next_session, can_train
from .ui import context, video_tool
from .domain import local_today
from .programming import ENGINE_VERSION


def _ai_args():
    return (st.session_state.get("ai_key", ""), st.session_state.get("ai_model", ""),
            bool(st.session_state.get("ai_enabled", False)))


def _unit(exercise):
    return "秒" if exercise["timed"] else "次 / 侧" if exercise["id"] in ("db_row", "side_leg") else "次"


def _video_label(exercise):
    related = exercise.get("video_match") in ("related", "related_variant", "foundation", "collection", "related_guidance", "相关", "相关教学", "相关动作")
    if "中" in exercise.get("language", ""):
        return "观看中文相关教学" if related else "观看中文示范"
    return "观看相关动作教学" if related else "观看动作示范"


def _set_description(item):
    e = CATALOG[item["exercise_id"]]
    targets = list(dict.fromkeys(s["target"] for s in item["sets"] if s["status"] != "replaced"))
    if e["timed"]:
        return " / ".join(f"{v // 60}分{v % 60}秒" for v in targets)
    return f'{len([s for s in item["sets"] if s["status"] != "replaced"])} 组 × {" / ".join(str(v) for v in targets)} {_unit(e)}'


def _local_explanation(e, question):
    if any(word in question for word in ("太难", "做不了", "降低", "简单")):
        return e.get("regression") or e["easier"]
    if any(word in question for word in ("呼吸", "憋气")):
        return e.get("breathing", "按自然节奏呼吸，不长时间憋气；先用轻松的动作熟悉节奏。")
    return "\n\n".join([e.get("setup", "先准备稳固、不会滑动的练习空间。"),
                           "\n".join(f'{n}. {step}' for n, step in enumerate(e["steps"], 1)),
                           "重点：" + e["cue"], "降低难度：" + e["easier"]])


def teaching(eid, prefix=""):
    """动作库和训练共用一个教学入口，媒体来源明确且不假装相关片段是精确示范。"""
    e = CATALOG[eid]
    st.subheader(e["name"])
    with st.container(horizontal=True):
        st.badge(e["pattern"], color="gray")
        st.badge(e["equipment"], color="gray")
        if e.get("language"):
            st.badge(e["language"], color="green" if "中" in e["language"] else "gray")
    video_url = e.get("video_page")
    if video_url:
        st.link_button(_video_label(e), video_url, icon=":material/play_circle:", type="primary")
        metadata = [e.get("publisher", "原作者"), e.get("media_title", "")]
        st.caption(" · ".join(x for x in metadata if x))
        if e.get("media_notes"):
            st.caption(e["media_notes"])
        if e.get("player") and st.checkbox("在这里打开视频", key=prefix + eid + "_video"):
            st.iframe(e["player"], height=330, alt=e["name"] + "教学视频")
    else:
        st.caption("这个动作暂未找到经过核验的对应视频，先看下面的完整教学。")

    if e.get("setup"):
        st.markdown("**先准备好**")
        st.write(e["setup"])
    st.markdown("**跟着这几步做**")
    for n, step in enumerate(e["steps"], 1):
        st.write(f"{n}. {step}")
    st.info(e["cue"], icon=":material/lightbulb:")
    if e.get("breathing"):
        st.caption("呼吸节奏：" + e["breathing"])
    errors = e.get("common_errors", [])
    if errors:
        st.markdown("**留意这些细节**")
        for error in errors if isinstance(errors, list) else [errors]:
            st.write("• " + error)
    st.caption("降低难度：" + (e.get("regression") or e["easier"]))
    with st.expander("动作资料与其他示范"):
        if e.get("source") and e.get("video_match")=="exact":
            st.link_button("查看教学资料", e["source"], icon=":material/menu_book:")
        for n, source in enumerate(e.get("fallback_videos", []), 1):
            if isinstance(source, dict) and (source.get("url") or source.get("video_page")):
                st.link_button(source.get("media_title") or source.get("title", f"补充示范 {n}"), source.get("url") or source["video_page"])
                st.caption(" · ".join(x for x in [source.get("publisher"), source.get("language"), source.get("media_notes")] if x))
        if e.get("review"):
            st.caption(e["review"])
    if st.button("这个动作有问题？问教练",key=prefix+eid+"_ask",icon=":material/chat:"):
        from .coach_dialog import coach_dialog
        st.session_state.coach_dialog_exercise=eid
        coach_dialog()


def _review_panel(store, key, ws, finished, just_finished):
    if not finished:
        return
    with st.expander("本次训练复盘" if just_finished else "最近一次训练复盘", expanded=just_finished):
        saved = ws.get("reviews", {}).get(finished["id"])
        if just_finished and not saved or not saved and st.button("根据实际记录生成复盘", key="generate_training_review"):
            api_key, model, enabled = _ai_args()
            with st.spinner("教练正在整理实际完成情况…"):
                saved = review(finished, api_key, model, enabled)
            latest = store.workspace(key)
            latest.setdefault("reviews", {})[finished["id"]] = saved
            store.save_workspace(key, latest)
        if saved:
            st.caption(saved["origin"])
            st.write(saved["text"])
        if facts(finished):
            for row in facts(finished):
                st.caption(f'{row["动作"]} · 完成{row["完成组"]}组 · {" / ".join(("未记次数" if v is None else str(v)) for v in row["实际"])}{row["单位"]}')


def _preview_items(workout, prefix="preview_"):
    for n, i in enumerate(workout["items"], 1):
        with st.container(border=True, gap="small"):
            e = CATALOG[i["exercise_id"]]
            with st.container(horizontal=True, horizontal_alignment="distribute"):
                st.markdown(f'**{n:02d}　{i["name"]}**')
                st.badge(_set_description(i), color="gray")
            if e["timed"]:
                st.caption(workout.get("aerobic_intensity", e["cue"]))
            else:
                st.caption(f'组间休息 {i["sets"][0]["rest"]} 秒 · {i.get("rir", "保留余力")}')
                st.caption(e["cue"])
                st.caption(i.get("progress_note", ""))
            with st.expander("看示范与具体做法"):
                teaching(e["id"], prefix)


def _adjustment_form(store, key, ws, cache):
    signature = (key, cache["id"], cache["version"])
    if st.session_state.get("adjustment_widget_source") != signature:
        st.session_state.today_minutes = min(90, max(15, cache["budget"]))
        st.session_state.today_equipment = cache["equipment"]
        st.session_state.adjustment_widget_source = signature
    with st.expander("今天时间或器材变了？", icon=":material/tune:"):
        st.caption("先看调整结果，再采用；只修改这一次待开始的训练。")
        with st.form("adjust_current_training"):
            a, b = st.columns(2)
            minutes = a.number_input("今天可用时间 / 分钟", min_value=15, max_value=90, step=5, key="today_minutes")
            equipments = ["徒手", "哑铃", "健身房"]
            equipment = b.selectbox("今天可用器材", equipments, key="today_equipment")
            preview = st.form_submit_button("预览调整", key="preview_adjustment")
        if preview:
            try:
                result = adjust_draft(cache, minutes=minutes, equipment=equipment)
                latest = store.workspace(key)
                latest["training_adjustment"] = {"base_id": cache["id"], "base_version": cache["version"], "result": result}
                store.save_workspace(key, latest)
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
    pending = ws.get("training_adjustment")
    if pending:
        with st.container(border=True):
            result = pending["result"]
            st.subheader("这次训练将这样调整")
            st.write(f'{cache["budget"]}分钟 / {cache["equipment"]} → **{result["budget"]}分钟 / {result["equipment"]}**')
            for i in result["items"]:
                st.caption(i["name"] + " · " + _set_description(i))
            for change in result.get("changes", []):
                st.write("• " + change)
            st.caption(f'预计约{result["estimated_minutes"]}分钟，包含热身、放松和组间休息。')
            with st.container(horizontal=True):
                if st.button("采用这次调整", key="adopt_adjustment", type="primary"):
                    try:
                        latest = store.workspace(key)
                        current = latest.get("training_draft", {})
                        if current.get("id") != pending["base_id"] or current.get("version") != pending["base_version"]:
                            raise ValueError("训练方案已经变化，请重新预览调整。")
                        adopt_draft(store, key, result)
                        st.toast("已更新这一次训练")
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                if st.button("保持原安排", key="cancel_adjustment"):
                    latest = store.workspace(key)
                    latest.pop("training_adjustment", None)
                    store.save_workspace(key, latest)
                    st.rerun()


def _finish_form(store, key, w, allow_return):
    st.subheader("放松一下，再保存今天的训练")
    st.write("慢走1分钟让呼吸平稳，再用2分钟轻松活动刚练过的部位。拉伸以舒适为限，不忍痛压到底。")
    with st.expander("参考中文放松教学"):
        guide = SUPPORT_GUIDES["cooldown"]
        st.link_button(guide["media_title"], guide["video_page"], icon=":material/play_circle:")
        st.caption(guide["media_notes"])
    sets = [s for i in w["items"] for s in i["sets"] if s["status"] != "replaced"]
    done = sum(s["status"] in ("done", "checked") for s in sets)
    st.caption(f'已完成 {done} 组；未完成的部分会如实保留。')
    elapsed = min(300, max(0, round(active_seconds(w) / 60)))
    with st.form("finish_training"):
        a, b = st.columns(2)
        minutes = a.number_input("实际训练分钟", 0, 300, elapsed, help="含正常组间休息；长时间离开请扣除。", key="actual_workout_minutes")
        feeling = b.select_slider("整体吃力程度", options=list(range(11)), value=5, help="0很轻松，5中等，10极其吃力", key="workout_fatigue")
        pain = st.checkbox("训练中有疼痛或不适", key="workout_pain")
        note = st.text_input("哪一步最难？想让教练下次注意什么？", placeholder="例如：最后一组墙面俯卧撑只能完成6次", max_chars=500, key="workout_note")
        if st.form_submit_button("结束并保存训练", type="primary", key="finish_training", icon=":material/check:"):
            try:
                mutate(store, key, w["id"], w["version"], "finish", minutes=minutes, fatigue=feeling, pain=pain, note=note)
                st.session_state.training_finished = True
                st.session_state.pop("show_finish_id", None)
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
    if allow_return and st.button("返回训练，先不结束", key="return_to_training"):
        st.session_state.pop("show_finish_id", None)
        st.rerun()


def _saved_records(w):
    with st.expander("已保存的组记录与调整"):
        rows = facts(w)
        if not rows:
            st.caption("完成第一组后，实际次数与重量会显示在这里。")
        for row in rows:
            st.write(f'**{row["动作"]}** · {row["完成组"]}组')
            st.caption(" / ".join(f'{v}{row["单位"]}' + (f' · {row["公斤"][n]}kg/只' if row["公斤"][n] else "") for n, v in enumerate(row["实际"])))
        for change in w.get("history", []):
            st.caption(change if isinstance(change, str) else str(change))


def _session_controls(store, key, w, paused=False):
    with st.container(horizontal=True):
        if not paused and st.button("暂停一下", key="pause_workout", icon=":material/pause:"):
            mutate(store, key, w["id"], w["version"], "pause")
            st.rerun()

        if st.button("今天练到这里", key="open_finish", icon=":material/stop:"):
            st.session_state.show_finish_id = w["id"]
            st.rerun()


from .training_board_v6 import training_page, render_active
