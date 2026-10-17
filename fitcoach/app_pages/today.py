from datetime import date
import streamlit as st

from coach.domain import local_today
from coach.journey import next_session, program_summary, can_train
from coach.ui import context, header, session_title, blocks, feedback_form, video_tool, ROOT, reference_panel

store, key, p, ws = context()
program = ws.get("program", {})
today = local_today()
summary = program_summary(program, store.logs(key))
session = next_session(program)
reasons = can_train(p, store.logs(key), ws)

with st.container(horizontal=True, horizontal_alignment="distribute"):
    st.caption(today.strftime("%Y / %m / %d") + "　" + ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][today.weekday()])
    st.badge("第一步是找到自己的节奏" if summary["done"] == 0 else f'这个周期已完成 {summary["done"]} 次', color="green")

if st.session_state.get("just_finished"):
    st.success(st.session_state.pop("just_finished"), icon=":material/check_circle:")

if reasons or program.get("blocked"):
    header("TAKE CARE", "先照顾好身体。", "现在适合先了解情况，训练可以等一等。")
    for reason in dict.fromkeys(reasons + program.get("blocked", [])):
        st.write(reason)
    if st.button("和教练聊聊", type="primary"):
        st.switch_page("app_pages/coach.py")
elif st.session_state.get("workout_id") and session and st.session_state.workout_id == session["id"]:
    with st.container(horizontal=True, horizontal_alignment="distribute"):
        st.caption("你的这一次训练")
        if st.button("返回今日", icon=":material/arrow_back:"):
            st.session_state.pop("workout_id", None)
            st.rerun()
    st.title(session_title(session))
    st.write(f'{session["minutes"]} 分钟，按自己的节奏完成。时间块包含休息，不必赶进度。')
    left, right = st.columns([1.5, 1], gap="large")
    with left:
        blocks(session, checkable=True)
        with st.expander("不确定动作怎么做？检查一段视频", icon=":material/videocam:"):
            video_tool()
    with right:
        with st.container(border=True):
            feedback_form(session)
        st.caption("有疼痛或明显不适就先停下，不需要完成所有动作才能记录。")
else:
    left, right = st.columns([1.25, 1], gap="large", vertical_alignment="center")
    with left:
        st.caption(f"YOUR DAILY COACH · {p.name}")
        st.title("今天，练得刚刚好。")
        st.write("把目标放远，把下一步放近。你的安排可以跟着生活一起调整。")
        with st.container(horizontal=True):
            if st.button("和教练聊聊", icon=":material/chat_bubble_outline:"):
                st.switch_page("app_pages/coach.py")
            if st.button("看看这一周", type="tertiary", icon=":material/arrow_forward:"):
                st.switch_page("app_pages/week.py")
    with right:
        st.image(str(ROOT / "assets" / "motion.svg"), alt="跑者与跑道的运动插画")

    st.space("small")
    left, right = st.columns([1.55, 1], gap="medium")
    with left:
        with st.container(border=True, gap="small"):
            with st.container(horizontal=True, horizontal_alignment="distribute"):
                st.caption("下一次训练")
                if session:
                    st.badge("今天" if session["date"] == today.isoformat() else session["date"][5:].replace("-", "/"), color="green")
            if session:
                st.subheader(session_title(session))
                st.write(f'{session["minutes"]} 分钟　·　{len(session["blocks"])} 个环节　·　{session.get("equipment", p.equipment) if not session["kind"].startswith("篮球") else "球场练习"}')
                st.caption(" / ".join(b["动作"] for b in session["blocks"] if b["动作"] not in ["舒缓活动", "轻松活动与对应动作热身"]))
                if session["date"] != today.isoformat():
                    st.caption("今天没有必须完成的安排。可以休息，或自愿提前完成下一次；之后不用重复练。")
                already_logged = any(row["day"] == today.isoformat() for row in store.logs(key))
                if st.button("开始这次训练", type="primary", icon=":material/play_arrow:", key="start_workout", disabled=already_logged):
                    st.session_state.workout_id = session["id"]
                    st.rerun()
                if already_logged:
                    st.caption("今天已经记录过一次训练，好好恢复，下一次再见。")
                with st.container(horizontal=True):
                    for label, prompt in [("只有20分钟", "我只有20分钟，帮我缩短下一次训练"), ("今天有点累", "今天太累，想轻松一点")]:
                        if st.button(label, type="tertiary"):
                            st.session_state.coach_prompt = prompt
                            st.switch_page("app_pages/coach.py")
            else:
                st.subheader("留一点空白，也很好。")
                st.write("这个周期没有待完成的安排了。回顾一下，再安排接下来的7天。")
                if st.button("回顾并安排下一周", type="primary"):
                    st.switch_page("app_pages/week.py")
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            st.caption(f'本周期完成　{summary["done"]} / {summary["total"]} 次')
            st.caption(f'已记录运动　{summary["minutes"]} 分钟')
        st.progress(summary["done"] / max(1, summary["total"]))
    with right:
        with st.container(border=True):
            st.caption("今天的饮食小事")
            st.subheader("先把一餐配完整。")
            st.image(str(ROOT / "assets" / "plate.svg"), alt="主食、蔬菜与蛋白质食物搭配示意，不代表精确份量")
            st.write("主食、蔬菜，再加一份适合你的蛋白质食物。先做到规律，比追求完美更容易坚持。")
            if p.allergies:
                st.caption("有饮食限制时，先核对配料与交叉接触。")
            if st.button("食堂怎么搭配？", type="tertiary", icon=":material/arrow_forward:"):
                st.session_state.coach_prompt = "我平时在食堂吃，怎么搭配？"
                st.switch_page("app_pages/coach.py")
