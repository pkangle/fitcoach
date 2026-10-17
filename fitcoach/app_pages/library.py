import streamlit as st
from coach.exercises import CATALOG, SUPPORT_GUIDES
from coach.training_ui import teaching

st.title("动作库")
a, b = st.columns([2, 1])
search = a.text_input("搜索动作", placeholder="例如：深蹲、推、哑铃", key="library_search").strip()
equipment = b.selectbox("器材筛选", ["全部", "徒手", "哑铃", "固定器械", "杠铃"], key="library_equipment")
matches = [e for e in CATALOG.values() if (equipment == "全部" or e["equipment"] == equipment)
           and (not search or search.casefold() in (e["name"] + e["pattern"] + e["equipment"]).casefold())]
if not matches:
    st.info("没有匹配的动作，换个词或清除筛选试试。")
else:
    selected = st.selectbox("选择想学的动作", [e["id"] for e in matches],
                            format_func=lambda eid: CATALOG[eid]["name"] + " · " + CATALOG[eid]["equipment"],
                            key="library_exercise")
    st.caption(f"找到 {len(matches)} 个动作 · 一次专心学一个")
    with st.container(border=True):
        teaching(selected, "library_")

with st.expander("热身与放松"):
    stage = st.segmented_control("选择环节", ["热身", "放松"], default="热身", key="library_support_stage")
    guide = SUPPORT_GUIDES["cooldown" if stage == "放松" else "warmup"]
    st.subheader(guide["title"])
    for n, step in enumerate(guide["steps"], 1):
        st.write(f"{n}. {step}")
    st.caption(guide["media_notes"])
    st.link_button("查看中文教学：" + guide["media_title"], guide["video_page"], icon=":material/play_circle:")
    st.caption(guide["publisher"] + " · " + guide["language"])


with st.expander("谭成义与凯圣王：按肌群选择整节跟练"):
    import re
    from coach.catalog_v6 import COURSES
    course_id=st.selectbox("课程",["push","pull","legs"],format_func=lambda k:COURSES[k]["title"],key="tan_course")
    course=COURSES[course_id]
    st.link_button("到原站看："+course["title"],course["url"])
    st.caption(course["publisher"]+" · "+course["scope"])
    st.caption("用于学习，不照搬整段视频训练量；以自己的当前计划为准。")
    if st.checkbox("在这里打开课程播放器",key="tan_course_player"):
        bv=re.search(r"BV[0-9A-Za-z]{10}",course["url"])
        if bv:st.iframe("https://player.bilibili.com/player.html?bvid="+bv.group()+"&autoplay=0",height=350,alt=course["title"])

with st.expander("上传自己的深蹲 / 卧推视频做侧面观测"):
    from coach.ui import video_tool
    video_tool()
