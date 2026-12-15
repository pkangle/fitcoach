"""器材约束、肌群和教学来源；合集不能冒充精确单动作示范。"""
from copy import deepcopy

GYM_RESOURCES = ["器械推胸", "高位下拉", "坐姿划船", "腿举", "腿弯举", "腿屈伸", "肩推器械", "龙门架", "哑铃", "杠铃与保护架", "训练凳", "单车", "椭圆机", "跑步机"]
MUSCLES = ["胸", "背", "腿", "肩", "二头", "三头", "核心"]
COURSES = {
    "push": {"url": "https://www.bilibili.com/video/BV1CSoKBaEgK/", "title": "凯圣王-谭成义三分化②——跟练胸肩三头", "publisher": "凯圣王 × 谭成义", "scope": "胸、肩、三头整节跟练，含卧推与退阶讲解；不是所有推类器械的独立示范"},
    "pull": {"url": "https://www.bilibili.com/list/521903482/?bvid=BV1ofdnBZEi3&oid=116423728830558", "title": "三分化第二期背部，二头", "publisher": "谭成义", "scope": "背部与二头整节教学；具体器材和握法可能与本卡片不同"},
    "legs": {"url": "https://www.bilibili.com/list/521903482/?bvid=BV1Fzd2BBEdM&oid=116440019506519", "title": "三分化训练之腿部", "publisher": "谭成义", "scope": "腿部整节教学，不把片中整堂训练量直接套到用户计划"},
    "shoulder": {"url": "https://www.bilibili.com/video/BV1xtzCBhEYN/", "title": "透视学动作②——哑铃推肩详解", "publisher": "凯圣王", "scope": "哑铃肩推教学；作者为凯圣王，不能冒充谭成义个人视频"},
}


def extend(catalog):
    old = {
        "chair_squat": (["腿"], [], "腿部 / 坐站"), "squat": (["腿"], ["核心"], "腿部 / 徒手深蹲"),
        "wall_push": (["胸"], ["三头", "肩"], "胸 / 低难度推"), "knee_push": (["胸"], ["三头", "肩"], "胸 / 跪姿推"),
        "bridge": (["腿"], ["核心"], "臀腿 / 髋伸"), "calf": (["腿"], [], "腿 / 小腿"), "side_leg": (["腿"], [], "腿 / 臀中肌"),
        "db_squat": (["腿"], ["核心"], "腿 / 股四头、臀"), "db_row": (["背"], ["二头", "肩"], "背 / 水平拉"),
        "db_press": (["胸"], ["肩", "三头"], "胸 / 水平推"), "curl": (["二头"], [], "手臂 / 屈肘"), "walk": ([], [], "恢复活动"),
    }
    for eid, (primary, secondary, detail) in old.items():
        catalog[eid].update(primary=primary, secondary=secondary, muscle_detail=detail,
                            environments=["徒手", "哑铃", "健身房"] if catalog[eid]["equipment"] == "徒手" else ["哑铃", "健身房"],
                            requirements=(["哑铃", "训练凳"] if eid == "db_press" else ["哑铃"] if catalog[eid]["equipment"] == "哑铃" else []),
                            seconds_per_rep=8 if eid in ("db_row", "side_leg") else 4, compound=eid not in ("curl", "calf", "side_leg"), image="bodyweight.svg")
    rows = [
        ("chest_press", "坐姿器械推胸", "推", "固定器械", ["胸"], ["肩", "三头"], ["器械推胸"], "调节座椅，使握把在胸部中段附近，背部稳定贴垫。", "平稳向前推，肘关节不要猛烈锁死；有控制地回到舒适位置。", "胸 / 中部水平推", "push"),
        ("lat_pulldown", "高位下拉", "拉", "固定器械", ["背"], ["二头"], ["高位下拉"], "固定大腿，选舒适握距，躯干稳定。", "肘向身体两侧下拉到上胸附近；不要猛甩或拉向颈后。", "背 / 背阔、垂直拉", "pull"),
        ("seated_row", "坐姿器械划船", "拉", "固定器械", ["背"], ["二头", "肩"], ["坐姿划船"], "脚踩稳、胸背自然，不用腰来回摆。", "肘向后拉，控制肩胛和回程，避免耸肩。", "背 / 上背、水平拉", "pull"),
        ("leg_press", "腿举机", "蹲", "固定器械", ["腿"], [], ["腿举"], "调座椅，脚掌稳定踩踏板，先确认安全挡。", "屈膝到骨盆和腰背仍稳定的深度；推起不猛锁膝。", "腿 / 股四头、臀", "legs"),
        ("leg_curl", "坐姿腿弯举", "屈膝", "固定器械", ["腿"], [], ["腿弯举"], "膝关节对准机器转轴，压垫固定大腿。", "屈膝带动垫杆，缓慢回程，不抬臀借力。", "腿 / 腘绳肌", "legs"),
        ("leg_extension", "坐姿腿屈伸", "伸膝", "固定器械", ["腿"], [], ["腿屈伸"], "膝关节对准转轴，胫骨下端靠垫。", "以可控范围伸膝，再慢慢放回，不猛踢。", "腿 / 股四头", "legs"),
        ("machine_shoulder", "坐姿器械肩推", "肩推", "固定器械", ["肩"], ["三头"], ["肩推器械"], "背部贴垫，握把起点在肩附近，保持自然呼吸。", "平稳向上推，避免过度挺腰，不追求疼痛范围。", "肩 / 前中束", "push"),
        ("triceps_pushdown", "绳索三头下压", "伸肘", "固定器械", ["三头"], [], ["龙门架"], "调高滑轮，上臂靠近身体，站稳。", "伸肘下压再控制回程，上臂不前后摆。", "手臂 / 三头", "push"),
        ("cable_curl", "绳索弯举", "屈肘", "固定器械", ["二头"], [], ["龙门架"], "使用低位滑轮，上臂稳定。", "屈肘拉起，控制放下，不后仰借力。", "手臂 / 二头", "pull"),
        ("barbell_press", "杠铃平板卧推", "推", "杠铃", ["胸"], ["肩", "三头"], ["杠铃与保护架", "训练凳"], "先设置保护杆或请合格保护者，双脚踩稳，握距舒适。", "控制杠铃下降到舒适位置，再推回；不要用力反弹，不独自尝试极限。", "胸 / 水平推", "push"),
        ("db_floor_press", "哑铃地板卧推", "推", "哑铃", ["胸"], ["三头", "肩"], ["哑铃"], "仰卧垫上，屈膝踩稳，上臂到地面时轻触。", "推起哑铃，再慢慢降低，不把肘砸向地面。", "胸 / 地板推", "push"),
        ("incline_db_press", "上斜哑铃卧推", "推", "哑铃", ["胸"], ["肩", "三头"], ["哑铃", "训练凳"], "使用稳固可调训练凳，设置较低上斜角，双脚踩稳。", "哑铃在上胸两侧控制下降，再平稳推回，不用过度挺腰换幅度。", "胸 / 上胸侧重", "push"),
        ("db_rdl", "哑铃罗马尼亚硬拉", "髋伸", "哑铃", ["腿"], ["背", "核心"], ["哑铃"], "双脚站稳，膝微屈，哑铃靠近身体。", "臀部向后移，躯干作为整体前倾；腿后侧有张力时站起，不弓腰追求低位。", "腿 / 腘绳、臀后链", "legs"),
        ("db_shoulder", "哑铃肩推", "肩推", "哑铃", ["肩"], ["三头"], ["哑铃"], "站稳或使用合适靠背，哑铃在肩附近。", "向上推到可控位置，缓慢放回，不挺腰借力。", "肩 / 前中束", "shoulder"),
        ("lateral_raise", "哑铃侧平举", "肩外展", "哑铃", ["肩"], [], ["哑铃"], "使用较轻哑铃，肘微屈，站稳。", "向身体侧方抬到舒适高度再控制下落，不耸肩甩动。", "肩 / 中束", "push"),
        ("reverse_fly", "俯身哑铃反向飞鸟", "肩后展", "哑铃", ["肩"], ["背"], ["哑铃"], "髋部折叠或用稳固支撑，选择轻负重。", "手臂向两侧打开，控制返回，躯干不摇晃。", "肩 / 后束", "pull"),
        ("db_triceps", "哑铃仰卧臂屈伸", "伸肘", "哑铃", ["三头"], [], ["哑铃"], "仰卧垫上，轻重量，上臂稳定。", "屈肘将哑铃降低到头部两侧舒适位置，再伸肘，不朝脸部失控下降。", "手臂 / 三头", "push"),
        ("split_squat", "原地分腿蹲", "蹲", "徒手", ["腿"], ["核心"], [], "前后站稳，需要时扶墙保持平衡。", "屈膝降低身体后站起，两侧分别做，不跨到失去平衡。", "腿 / 单侧股四头、臀", "legs"),
        ("incline_push", "高位支撑俯卧撑", "推", "徒手", ["胸"], ["肩", "三头"], [], "双手放在固定、不会滑动的高位支撑上。", "身体保持整体，屈肘靠近支撑再推回。", "胸 / 高位推", "push"),
        ("prone_w", "俯卧W抬臂", "拉", "徒手", ["背"], ["肩"], [], "俯卧，手臂呈W形，头颈保持自然。", "轻轻抬臂并控制肩胛，再放下；不是引体向上或重负荷划船的替代。", "背 / 上背肩胛控制，低阻力", "pull"),
        ("prone_y", "俯卧Y抬臂", "肩外展", "徒手", ["肩"], ["背"], [], "俯卧，手臂斜上方呈Y，不抬头挺腰。", "在舒适范围轻轻抬臂，缓慢放回。", "肩 / 肩胛控制，低阻力", "push"),
        ("close_knee_push", "窄距跪姿俯卧撑", "伸肘", "徒手", ["三头"], ["胸", "肩"], [], "跪姿支撑，双手略窄于普通俯卧撑，不必摆成钻石。", "肘自然向后，屈肘下降再推起，保持躯干稳定。", "手臂 / 三头主导推", "push"),
        ("self_curl", "自我阻力弯举", "屈肘", "徒手", ["二头"], [], [], "一只手对另一侧前臂施加轻柔可控的阻力。", "训练侧屈肘，另一手持续给予平滑阻力；两侧交替，不突然加压。", "手臂 / 二头，手动阻力", "pull"),
        ("dead_bug", "死虫式", "抗伸展", "徒手", ["核心"], [], [], "仰卧，屈髋屈膝，腰背保持舒适稳定。", "对侧手脚慢慢伸展后收回，不用腰椎过伸换幅度。", "核心 / 抗伸展", "legs"),
    ]
    for eid, name, pattern, eq, primary, secondary, requirements, setup, action, detail, course in rows:
        c = COURSES[course]
        environments = ["健身房"] if eq in ("固定器械", "杠铃") else ["哑铃", "健身房"] if eq == "哑铃" else ["徒手", "哑铃", "健身房"]
        catalog[eid] = dict(id=eid, name=name, pattern=pattern, equipment=eq, primary=primary, secondary=secondary,
            requirements=requirements, environments=environments, muscle_detail=detail, setup=setup, steps=[setup, action],
            cue=action, easier="先降低重量、支撑高度或动作幅度，以稳定、无痛为限。", regression="先降低阻力或动作幅度；仍不能控制时跳过并请教练确认。",
            breathing="自然呼吸，用力时呼气，不长时间屏气。", common_errors=["不要借惯性完成最后几次；失去控制时结束这一组。"],
            timed=False, seconds_per_rep=8 if eid in ("split_squat", "self_curl", "dead_bug") else 4,
            compound=pattern in ("推", "拉", "蹲", "髋伸", "肩推"),
            source=c["url"], video_page=c["url"], media_title=c["title"], publisher=c["publisher"], language="中文",
            video_match="related_guidance", media_notes=c["scope"], player=None, media_type="video",
            last_checked="2026-10-17", playback_validation="已核验公开页面标题与发布者，未逐条验证播放", review="项目中文动作要领；不是原作者逐字教学或个人处方。",
            image=("machine.svg" if eq == "固定器械" else "barbell.svg" if eq == "杠铃" else "dumbbell.svg" if eq == "哑铃" else "bodyweight.svg"))
        catalog[eid]["steps"]=[setup,"先用轻重量或较容易版本试做，确认支撑和活动范围。",action,"按卡片的余力要求结束，回到安全位置，再休息。"]
        catalog[eid]["media_page"]=c["url"]
    for eid in ("db_press", "db_row", "curl", "db_squat"):
        c = COURSES["pull" if eid in ("db_row", "curl") else "legs" if eid == "db_squat" else "push"]
        catalog[eid].update(video_page=c["url"], media_page=c["url"], source=c["url"], media_title=c["title"], publisher=c["publisher"], video_match="related_guidance", media_notes=c["scope"], player=None, language="中文")
        catalog[eid]["image"] = "dumbbell.svg"
    catalog["db_press"]["environments"] = ["健身房"]
    for eid in ("prone_w", "prone_y", "self_curl"):
        catalog[eid]["limited_resistance"] = True
        # 合集中未核验这些低阻力变式，不能放错动作视频。
        catalog[eid].update(video_page=None, player=None, media_notes="暂未核验这个动作对应的谭成义视频，使用本页图文要领。")
    cardio = [
        ("brisk_walk", "快走 / 坡度走", [], "速度以能说话但不能唱歌为准；坡度逐步调整，不抓扶手追求数字。"),
        ("cycle", "单车有氧", ["单车"], "调节座高，逐渐增加阻力和踏频，不以低阻力随意踩代替目标强度。"),
        ("elliptical", "椭圆机有氧", ["椭圆机"], "先熟悉上下机，调整阻力，使呼吸明显加快但仍可说话。"),
        ("jog", "持续慢跑", [], "从可控制的配速起步，不冲刺；达不到舒适持续节奏时改为跑走结合。"),
        ("run_walk", "跑走结合", [], "1分钟轻松慢跑＋2分钟快走循环，先不同时提高跑速和持续时间。"),
        ("low_impact", "低冲击踏步有氧", [], "在防滑平地踏步、侧步并摆臂，调节节奏达到适合自己的呼吸强度。"),
    ]
    for eid, name, req, cue in cardio:
        e=deepcopy(catalog["walk"])
        e.update(id=eid,name=name,requirements=req,primary=[],secondary=[],muscle_detail="心肺 / 有氧",environments=["徒手","哑铃","健身房"],
                 setup="选择安全空间和合适鞋服，开始前先慢速适应。", steps=["先低强度热身，再逐步接近目标强度。",cue,"最后逐步减速。"], cue=cue,
                 video_page=None, player=None, source="https://www.cdc.gov/physical-activity-basics/measuring/index.html", media_notes="有氧以强度与持续时间为准，无对应的已核验谭成义单动作视频。", image="cardio.svg")
        catalog[eid]=e
    # 单动作内容优先；整节跟练保留为课程，不冒充其他机器的示范。
    exact = {
        "chest_press": ("BV1cUevzTEb4","凯圣王","坐姿器械推胸详解","exact"),
        "seated_row": ("BV1y14y1X7by","ALEX健身频道","坐姿划船（超详细版）","exact"),
        "leg_press": ("BV1Ep4y1o7n9","ALEX健身频道","坐姿腿举 LEG PRESS（保姆级教程）","exact"),
        "leg_curl": ("BV1Hx4y1Y7TN","ALEX健身频道","坐姿腿弯举（保姆级教程）","exact"),
        "leg_extension": ("BV1DT421a7Lq","凯圣王","坐姿腿屈伸详解","exact"),
        "lateral_raise": ("BV1vFgQ6hEWH","凯圣王","口袋教练系列2：侧平举","exact"),
        "db_shoulder": ("BV1W2ga6xEBC","凯圣王","口袋教练系列3：哑铃推举","exact"),
        "db_rdl": ("BV1xw3B61EUg","凯圣王","口袋教练系列5：罗马尼亚硬拉","related_variant"),
        "lat_pulldown": ("BV13TZRBJEat","薯门o（讲解者：谭成义）","谭成义的对握高位下拉","related_variant"),
        "barbell_press": ("BV1CSoKBaEgK","凯圣王 × 谭成义","三分化②：胸肩三头（含杠铃卧推）","collection"),
        "incline_db_press": ("BV1CSoKBaEgK","凯圣王 × 谭成义","三分化②：胸肩三头（含上斜哑铃卧推）","collection"),
        "reverse_fly": ("BV1v5opBhEDc","凯圣王 × 谭成义","三分化④：背、三角肌后束、二头","collection"),
    }
    for eid,(bv,publisher,title,match) in exact.items():
        e=catalog[eid];url="https://www.bilibili.com/video/"+bv+"/"
        note="对应动作教学；器械型号可不同，请先核对座椅、转轴和支撑。" if match=="exact" else "相关变式／整节教学，不是本动作的独立短片；握法或器材可能不同。"
        if eid=="lat_pulldown":note="谭成义讲解片段，由薯门o发布；为对握变式，原发布者与讲解者分开标注。"
        e.update(video_page=url,media_page=url,source=url,media_title=title,publisher=publisher,video_match=match,media_notes=note,
                 player="https://player.bilibili.com/player.html?bvid="+bv+"&autoplay=0",last_checked="2026-10-17",playback_validation="核验公开标题/发布者或作者公开简介链接，播放仍受原站限制")
    for eid in ("machine_shoulder","triceps_pushdown","cable_curl","db_floor_press","close_knee_push","dead_bug"):
        e=catalog[eid];e["related_course"]=e.get("video_page")
        e.update(video_page=None,player=None,media_notes="未核验精确对应的单动作视频，图文要领优先；相关整课不当作本动作示范。")

    # 2026-10-17 核对原站公开页面的标题与发布者；只把动作和器材相符的教程贴到卡片。
    # 版权视频只链接到原站，不下载或重传；播放器可用性取决于 B 站。
    checked_videos = {
        "barbell_press": ("BV1ZHzMBmEtj", "凯圣王", "透视学动作①：卧推详解"),
        "db_press": ("BV1mD421J7o3", "凯圣王", "哑铃平板卧推详解"),
        "incline_db_press": ("BV1aa4y1o7XA", "凯圣王", "上斜哑铃卧推详解"),
        "lat_pulldown": ("BV1dC4y1r7nQ", "凯圣王", "高位下拉详解"),
        "db_squat": ("BV1TT4y1p7YR", "凯圣王", "高脚杯深蹲详解"),
        "db_rdl": ("BV1u84y1q795", "姚晓龙Mike", "哑铃罗马尼亚硬拉"),
        "reverse_fly": ("BV1di421D7rm", "凯圣王", "俯身哑铃侧平举详解"),
        "curl": ("BV1Fp4y1d73D", "凯圣王", "哑铃弯举详解"),
        "db_triceps": ("BV1Cz421i79n", "凯圣王", "对握哑铃仰卧臂屈伸详解"),
        "cable_curl": ("BV1sw4m1k7JV", "凯圣王", "龙门绳索弯举详解"),
        "bridge": ("BV1Sh4y1u7Za", "ALEX健身频道", "臀桥教学"),
        "knee_push": ("BV1pN4y157rD", "小五聊运动", "跪姿俯卧撑最详细动作讲解"),
        "split_squat": ("BV1Bu411z7fp", "言鼎动作学苑", "张丹玥：标准的原地分腿蹲"),
        "incline_push": ("BV1Ho4JeDEuN", "锻炼大陆", "动作教学系列：上斜俯卧撑"),
        "machine_shoulder": ("BV1sA411t79i", "正经人儿彭彬", "器械推肩详解（一）"),
        "triceps_pushdown": ("BV1Q441137GZ", "SiriusMe_YC", "三头绳索下压动作详解"),
    }
    for eid,(bv,publisher,title) in checked_videos.items():
        e=catalog[eid];url="https://www.bilibili.com/video/"+bv+"/"
        e.update(video_page=url,media_page=url,source=url,publisher=publisher,media_title=title,
                 video_match="exact",media_type="video",language="中文",related_course=None,
                 media_notes="对应动作教学；按自己使用的器材和活动范围练习，不照搬视频中的重量和组数。",
                 player="https://player.bilibili.com/player.html?bvid="+bv+"&autoplay=0",
                 last_checked="2026-10-17",playback_validation="已核对原站公开标题和发布者；未逐帧验证内容，嵌入播放受原站限制")

    for e in catalog.values():
        if not e.get("video_page"):e["media_type"]="local_notes"


def filter_catalog(catalog, equipment, resources=None, copy_values=True):
    resources=set(GYM_RESOURCES if resources is None else resources)
    return {eid:(deepcopy(e) if copy_values else e) for eid,e in catalog.items() if equipment in e["environments"] and
            (equipment != "健身房" or set(e.get("requirements",[])) <= resources) and
            (equipment != "徒手" or not e.get("requirements")) and
            (equipment != "哑铃" or set(e.get("requirements",[])) <= {"哑铃"})}
