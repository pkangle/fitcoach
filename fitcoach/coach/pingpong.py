"""乒乓球模块：规则科普、技术教学、器材参考与训练计划生成（离线可用，不联网）。"""
from datetime import date, timedelta
from urllib.parse import quote

LEVELS = ["入门", "初级", "进阶", "提高"]
MINUTE_CHOICES = [30, 45, 60, 90]
BILIBILI_SEARCH = "https://search.bilibili.com/all?keyword="

# 资料入口：人工核验可打开（2026-10-17）。
SOURCES = [
    {"title": "中国乒乓球协会官网", "url": "https://www.ctta.cn/", "note": "赛事、规则与青训信息"},
    {"title": "国际乒联中文网", "url": "http://cn.ittf.com/", "note": "国际比赛规则与器材规定"},
    {"title": "孙浩泓 · 乒乓球超全专业教学课（B 站）", "url": "https://www.bilibili.com/video/BV1yREY6JEYB/", "note": "成套技术讲解，外部视频"},
]

KNOWLEDGE = [
    {"id": "court", "title": "球台、球与球拍的基本标准",
     "points": ["球台长 2.74 米、宽 1.525 米、台面高 76 厘米，球网高 15.25 厘米。",
                "比赛用球直径 40 毫米以上、重约 2.7 克，颜色为白色或橙色。",
                "正式比赛球拍两面必须一面红、一面黑，便于对手判断来球性能。"],
     "limit": "家用折叠台尺寸常有误差，练习时以台面平整、网高一致为准。"},
    {"id": "score", "title": "计分与赛制",
     "points": ["11 分制：先到 11 分且领先 2 分者胜；10:10 后每球换发，直到相差 2 分。",
                "每 2 分交换发球权；每局结束交换场地，决胜局先到 5 分交换。",
                "每局间休息 1 分钟；每场比赛双方各有 1 次 1 分钟暂停。"],
     "limit": "不同赛事（团体、双打、业余赛）可能有细则差异，以赛前规程为准。"},
    {"id": "serve", "title": "发球规则要点",
     "points": ["球静止放在张开的非持拍手掌上，手掌必须保持平展。",
                "向上抛球不少于 16 厘米，击球时球须在台面以上、发球方端线之后。",
                "不得用身体或手臂遮挡对方视线；双打从右半区发到对方右半区。"],
     "limit": "业余球台常见抛球高度不足和遮挡，练发球时用手机侧面录像自检最直接。"},
    {"id": "spin", "title": "旋转是怎么产生的",
     "points": ["上旋：向前摩擦球的中上部，过网后下沉前冲，接球时拍面稍前倾。",
                "下旋：向下摩擦球的中下部，球速慢、落台后发飘，接球需更多向上摩擦。",
                "侧旋：摩擦球的侧面，落台后向一侧拐；不转球靠相似动作制造判断困难。"],
     "limit": "旋转强度取决于触球瞬间的摩擦速度与胶皮性能，光靠手臂大幅摆动并不能加大旋转。"},
    {"id": "footwork", "title": "站位与步法",
     "points": ["两脚略宽于肩、重心在前脚掌，身体略前倾，随时准备启动。",
                "近台用小并步调整，大范围用跨步或交叉步；击球后立刻回到准备位置。",
                "还原（复位）比击球更重要：没有还原，下一板一定被顶住。"],
     "limit": "步法习惯需要长期练习，短期内不要为了追球而牺牲重心稳定。"},
    {"id": "warmup", "title": "热身与安全",
     "points": ["先做 5–10 分钟关节活动与挥拍，再进入多球；手腕、肩和腰部是重点。",
                "出现肘、肩、腰或膝的疼痛时先停止，不要靠“练开就好了”硬扛。",
                "连续训练时间逐步增加，间隔一天以上给手腕和肩部恢复。"],
     "limit": "本模块是运动学习建议，不构成医疗或康复意见。"},
    {"id": "equipment", "title": "器材怎么选才不浪费钱",
     "points": ["先练动作再换器材：入门用一块入门纯木底板加便宜反胶就够，胶皮不必追高价。",
                "本模块不推荐成品拍：胶皮不可更换、手感发空；具体理由和替代方案见“器材 → 胶皮”。",
                "底板决定整体手感与力量传递，胶皮决定旋转与速度；先换胶皮比先换底板便宜。",
                "海绵越厚越快、也越难控制；新手用 1.8–2.1 毫米更稳。"],
     "limit": "器材不能替代技术；价格区间随渠道与时间变化。"},
]

TECHNIQUES = [
    {"id": "fh_drive", "name": "正手攻球", "level": "入门", "goal": "建立正手击球的稳定动作框架。",
     "points": ["引拍在身体右侧稍后方，拍面前倾约 60–80 度。", "以腰带手向前上方挥拍，触球中上部。",
                "击球点尽量在身体右前方，不要等球贴身后才打。", "击球后顺势收拍到左肩前，再快速还原。"],
     "errors": ["只用手臂抡，腰胯不参与，球容易出台。", "击球点太晚，拍面带不住球。"],
     "drills": ["多球定点正手 30 球一组，做 4 组。", "对练正手对正手，先求连续 20 板不断。"],
     "video": "乒乓球正手攻球教学"},
    {"id": "bh_drive", "name": "反手拨球", "level": "入门", "goal": "让反手能稳定过渡，不被压住。",
     "points": ["站位近台，拍面稍前倾，引拍在腹部左前方。", "肘部相对固定，前臂向前上方送出。",
                "触球中上部，动作小而快，击球后立即还原。"],
     "errors": ["大臂后拉太多，动作散、还原慢。", "拍面过于平，球容易下网。"],
     "drills": ["多球反手定点 30 球 × 4 组。", "反手拨球 + 正手攻球交替，练衔接。"],
     "video": "乒乓球反手拨球教学"},
    {"id": "fh_loop", "name": "正手拉下旋（弧圈）", "level": "进阶", "goal": "把下旋球变成主动进攻。",
     "points": ["重心下沉，引拍低于来球，拍面稍立。", "以腿部蹬转带动，向上前方摩擦球的中部。",
                "击球点比攻球稍前，出手要快，先摩擦后前送。"],
     "errors": ["纯向上、不向前，球过网后没有威胁。", "重心太高，无法制造足够的弧线。"],
     "drills": ["多球下旋 + 正手拉，20 球 × 4 组。", "拉一板接一板相持，练连续。"],
     "video": "乒乓球正手拉下旋弧圈球教学"},
    {"id": "bh_flip", "name": "反手拧拉与快撕", "level": "进阶", "goal": "在台内先上手，处理短球。",
     "points": ["上步贴近球台，肘部抬高，拍面略微立起。", "手腕快速内收摩擦球的中上部。",
                "拧完立刻还原，准备下一板相持。"],
     "errors": ["手够球、脚不动，动作被球顶住。", "只用腕、没有前臂和前送，球不过网。"],
     "drills": ["多球短球拧拉，15 球 × 4 组。", "反手拧起后接反手快撕，练两板衔接。"],
     "video": "乒乓球反手拧拉教学方法"},
    {"id": "push", "name": "搓球与摆短", "level": "初级", "goal": "用下旋控制节奏，把球摆短。",
     "points": ["拍面稍立，触球中下部，向前下方送出。", "摆短要轻、要短，让球第二跳不出台。",
                "搓长球要压低弧线，落点尽量到底线。"],
     "errors": ["搓球太用力，球出台被攻。", "只是碰球，摩擦不足，旋转弱。"],
     "drills": ["对练搓球，先求 20 板不失误。", "摆短 + 劈长交替，控制落点。"],
     "video": "乒乓球搓球摆短教学"},
    {"id": "serve_basic", "name": "发球（下旋与侧旋）", "level": "初级", "goal": "用发球取得主动，减少被直接抢攻。",
     "points": ["抛球稳定在身体右前方，触球点靠近身体。", "摩擦球的中下部制造下旋，触球瞬间手腕加速。",
                "同一动作发不同旋转，落点控制到对方反手小三角。"],
     "errors": ["抛球高度不足或抛球位置乱，动作不稳定。", "只用手臂、不转腰，发球没有隐蔽性。"],
     "drills": ["每种旋转各发 30 个，记录出台与下网比例。", "发球后接第三板抢攻，练组合。"],
     "video": "乒乓球发球教学 下旋 侧旋"},
    {"id": "receive", "name": "接发球（摆短、劈长、挑打）", "level": "进阶", "goal": "不被发球直接压死，能主动过渡。",
     "points": ["先判断旋转与落点，再决定摆短还是劈长。", "台内球上步要快，重心跟进，不要只伸手。",
                "挑打用于对方发短不转或弱下旋，击球点要高。"],
     "errors": ["判断慢、上步迟，被球顶住。", "所有球都用同一种接法。"],
     "drills": ["让同伴固定发一种旋转，接 20 球 × 3 组。", "接发球后接第四板相持，练完整回合。"],
     "video": "乒乓球接发球教学 摆短 劈长 挑打"},
    {"id": "footwork", "name": "步法与还原", "level": "入门", "goal": "让脚下先到位，动作才有质量。",
     "points": ["并步用于小范围调整，跨步用于大角度，交叉步用于追身球。",
                "每次击球后回到准备位置，重心保持在前脚掌。", "宁可小步多次，也不要一次跨太大失位。"],
     "errors": ["站着等球，靠伸手够。", "击球后原地不动，下一板来不及。"],
     "drills": ["两点步法（正手位—反手位）空挥 30 秒 × 6 组。", "多球左右两点，强迫移动击球。"],
     "video": "乒乓球步法 并步 跨步 教学"},
    {"id": "rally", "name": "前三板与相持", "level": "提高", "goal": "把发球、接发球和相持连成一套打法。",
     "points": ["发球设计：先想好对方可能回什么，第三板打哪里。", "相持中主动变线，把节奏从被动转为主动。",
                "比分练习：从 8:8、9:9 开始打，练处理关键分。"],
     "errors": ["发球和第三板没有配合，发完就等着被打。", "相持中只会原地发力，不变线。"],
     "drills": ["发球 + 第三板抢攻，10 球 × 5 组。", "关键分对抗：8:8 打到 11 分，做 5 局。"],
     "video": "乒乓球前三板 发球抢攻 教学"},
]

READY_MADE = {
    "title": "为什么这里不推荐成品拍",
    "summary": "成品拍不是不能打，是不适合想认真练起来的人：它把不可更换的胶皮和只能迁就的手感打包卖给你。",
    "reasons": [
        "胶皮是整片廉价粘合，海绵的硬度、厚度、粘性都不可选；打一段时间就发死、掉粒，练不出正确的摩擦反馈。",
        "底板普遍偏薄偏轻，击球手感发空，球在板上停留时间短，建立不了“吃住球”的触球感觉。",
        "拍柄粗细、重心和重量都是固定的，握拍只能迁就；动作定型期用不合手的拍子，容易养成错误发力。",
        "标称的“几星”没有统一标准，同价位质量差异很大，还可能买到库存很久、粘性已经衰减的胶皮。",
        "看起来便宜，但胶皮老化后通常整块换拍而不是换胶皮；两三年算下来，往往超过“入门纯木底板 + 便宜反胶”。",
    ],
    "alternative": "替代方案：银河 U2 这类入门纯木底板（约 90 元）+ 729-08 或天极 3（约 50–150 元/张）。总价和成品拍接近，但能换胶皮、能修、能长期用。",
    "exception": "例外：只在单位活动室偶尔打着玩、没打算系统练，成品拍也够用；这里不列，是因为这个模块面向想认真练起来的人。",
}

EQUIPMENT = [
    {"id": "blade", "group": "底板", "hint": "先练动作，再升级器材；底板从入门纯木开始，别一上来就买纤维板。", "items": [
        {"name": "银河 U2", "price": "约 90 元", "fit": "入门到初级",
         "note": "纯木手感清晰、容错高，配入门胶皮就能开始练。"},
        {"name": "Butterfly Vis / 樊 A / 本 A", "price": "约 700–1000 元", "fit": "进阶以上",
         "note": "5+2 芳碳结构，速度比纯木快，需要一定发力基础；三块手感取向接近。"}]},
    {"id": "rubber", "group": "胶皮", "hint": "克重为手工称重的参考值：未裁剪 / 标准板面裁剪后；批次、板面大小不同会有出入。",
     "items": [
        {"name": "Butterfly Dignics 09C · 高水准粘性和弹性兼备", "price": "约 400 元/张", "fit": "进阶以上、有教练",
         "note": "性能好但容错低，技术不到位时反而更难控。"},
        {"name": "Butterfly Tenergy 05 · 旋转性能出色", "price": "约 300 元/张", "fit": "正手",
         "note": "未裁剪约 69 克；标准板面裁剪后约 47 克。"},
        {"name": "Butterfly Tenergy 05fx · 旋转性、稳定性兼备", "price": "约 300 元/张", "fit": "反手",
         "note": "未裁剪约 67 克；标准板面裁剪后约 46 克。"},
        {"name": "Butterfly Tenergy 64 · 速度性能出色", "price": "约 300 元/张", "fit": "反手",
         "note": "未裁剪约 66 克；标准板面裁剪后约 45 克。"},
        {"name": "Nittaku Fastarc G1", "price": "约 200 元/张", "fit": "正手",
         "note": "手感通透、重量适中，衔接快。"},
        {"name": "Nittaku Fastarc S1", "price": "约 200 元/张", "fit": "反手",
         "note": "同系列更软、容错更高，反手起板更稳。"},
        {"name": "Xiom 蓝 V-DF / Tibhar 龙吟", "price": "约 150 元/张", "fit": "反手",
         "note": "标准板面裁剪后约 40 克，配重轻的底板更稳。"}]},
    {"id": "accessory", "group": "配件", "hint": "球、训练球、反弹板与球鞋。", "items": [
        {"name": "红双喜 赛顶三星 40+ / 双鱼 V40+", "price": "约 40–70 元/盒（6 只）", "fit": "比赛与对练",
         "note": "认准 40+ 三星；训练球可以买便宜的训练装。"},
        {"name": "训练球 100 只装", "price": "约 80–200 元", "fit": "多球练习",
         "note": "多球是进步最快的方式，配捡球网更省时间。"},
        {"name": "反弹板 / 简易发球机", "price": "约 200–3000 元", "fit": "没有陪练时",
         "note": "反弹板便宜但落点固定；发球机可练接发球与步法。"},
        {"name": "乒乓球鞋", "price": "约 300–600 元", "fit": "固定打球、场地较滑",
         "note": "低帮、防滑、前掌薄，比跑鞋更适合横向移动。"}]},
]

GLOSSARY = [
    ("上旋 / 弧圈", "击球中上部产生的向前旋转，过网后下沉前冲。"),
    ("下旋 / 搓球", "摩擦球中下部，球速慢、落台后发飘。"),
    ("侧旋", "摩擦球的侧面，落台后向一侧拐。"),
    ("摆短", "把球轻碰回对方台内，第二跳不出台。"),
    ("劈长", "用下旋把球快速搓到对方底线，压低弧线。"),
    ("挑打", "台内高点用短促动作主动击球。"),
    ("拧拉", "反手在台内用腕与前臂摩擦起板。"),
    ("快撕", "反手近台快速摩擦，借力还击。"),
    ("前三板", "发球、接发球和随后的第三板（或第四板）抢攻。"),
    ("相持", "双方连续对拉对攻的回合。"),
    ("还原", "击球结束后回到准备位置的动作。"),
    ("并步 / 跨步 / 交叉步", "近台小范围、较大范围、大角度追球的三种步法。"),
    ("海绵厚度", "胶皮下层海绵的毫米数，越厚越快、越难控制。"),
    ("胶皮类型", "反胶、正胶、生胶、长胶，摩擦与速度特性各不相同。"),
]

FOCUS = {
    "入门": [("正手攻球基础", "多球定点正手，先把动作打顺"),
             ("反手拨球", "对练反手拨球，练稳定过渡"),
             ("发球与接发入门", "平击发球 + 简单接发"),
             ("步法与还原", "并步移动击球，每板后还原")],
    "初级": [("正手连续攻", "两点正手连续，稳定 20 板以上"),
             ("反手拨球变线", "反手拨直线与斜线交替"),
             ("搓球控制", "搓球、摆短、劈长控制落点"),
             ("发球旋转", "下旋与不转发球交替"),
             ("步法衔接", "并步衔接正反手，练移动中击球")],
    "进阶": [("正手拉下旋", "拉下旋起板 + 连续拉"),
             ("反手拧拉与快撕", "台内拧起后接快撕"),
             ("相持变线", "反手相持中主动变线"),
             ("发球抢攻", "发球设计 + 第三板抢攻"),
             ("接发球处理", "摆短、劈长、挑打的选择")],
    "提高": [("连续拉冲", "正手连续拉冲，练体能与质量"),
             ("反手体系", "反手快撕、拧拉、衔接成体系"),
             ("前三板", "发接发组合与落点控制"),
             ("比赛战术", "关键分场景与战术选择")],
}

FOCUS_POINTS = {
    "入门": ["先把击球点固定在身体前方", "每板击球后立刻还原", "先求上台率，再加速度"],
    "初级": ["连续比单板质量更重要", "落点先稳，再加旋转", "发球用同一动作发不同旋转"],
    "进阶": ["起板要主动发力，不能等球", "相持中先变线再发力", "接发球先判断，再出手"],
    "提高": ["把技术放进比分场景里练", "每个回合都要有目的", "训练强度与恢复要匹配"],
}


def video_search(term):
    """按技术点生成 B 站搜索链接；不转存、不保证具体视频长期有效。"""
    return BILIBILI_SEARCH + quote(term)


def _split(total, weights):
    """按权重把分钟数拆成整数，且总和严格等于 total。"""
    raw = [total * weight / sum(weights) for weight in weights]
    values = [int(value) for value in raw]
    remainder = total - sum(values)
    order = sorted(range(len(raw)), key=lambda index: raw[index] - values[index], reverse=True)
    for index in order[:remainder]:
        values[index] += 1
    return values


def weekly_plan(level="入门", days=2, minutes=60):
    """按水平与训练频率生成一周安排；每个训练日的内容不重复。"""
    if level not in LEVELS:
        raise ValueError("训练水平不在支持范围内。")
    if type(days) is not int or not 1 <= days <= 6:
        raise ValueError("每周训练次数需为 1–6 次。")
    if minutes not in MINUTE_CHOICES:
        raise ValueError("单次时长只支持 30 / 45 / 60 / 90 分钟。")
    rotation = FOCUS[level]
    sessions = []
    for index in range(days):
        title, detail = rotation[index % len(rotation)]
        warm = max(5, round(minutes * 0.15))
        cool = 3
        main = minutes - warm - cool
        multi, rally, body = _split(main, [0.5, 0.35, 0.15])
        sessions.append({
            "day_index": index, "title": f"{level} · {title}", "minutes": minutes,
            "blocks": [
                {"name": "热身与挥拍", "minutes": warm, "detail": "关节活动 + 徒手挥拍，手腕、肩、腰先活动开。"},
                {"name": "多球练习", "minutes": multi, "detail": detail + "；每组 20–30 球，组间休息 30 秒。"},
                {"name": "对练 / 组合", "minutes": rally, "detail": "把本日技术放进连续回合里，先求上台率再加速度。"},
                {"name": "专项体能", "minutes": body, "detail": "两点步法、核心或下肢力量，动作质量优先。"},
                {"name": "放松", "minutes": cool, "detail": "拉伸前臂、肩与小腿，记录今天最不顺的一板。"},
            ],
            "points": list(FOCUS_POINTS[level]),
            "equipment": ["球台", "球拍", "多球（推荐）"] + (["发球机或反弹板"] if index >= 2 else []),
        })
    return {"level": level, "days": days, "minutes": minutes, "sessions": sessions,
            "total_minutes": days * minutes,
            "notes": ["两次训练之间至少间隔一天，给手腕和肩部恢复。",
                      "多球是进步最快的方式；没有陪练时用反弹板或发球机替代对练环节。",
                      "出现肘、肩、腰、膝疼痛时停止当天训练，先处理疼痛再恢复。",
                      "本计划是学习框架，不承诺固定进步速度；比赛表现还受对手和临场状态影响。"]}


# --- 比分记录 ---
def parse_games(text):
    """把 "11-8 9-11 11-6" 这类文本解析成局分列表。"""
    tokens = [token for token in (text or "").replace(",", " ").replace("，", " ").replace("、", " ").replace(";", " ").split() if token]
    if not tokens:
        raise ValueError("请填写至少一局比分，例如 11-8 9-11 11-6。")
    games = []
    for token in tokens:
        normalized = token.replace(":", "-").replace("：", "-")
        parts = normalized.split("-")
        if len(parts) != 2 or not all(part.isdigit() for part in parts):
            raise ValueError(f"看不懂这局比分：{token}，请用 11-8 这样的写法。")
        me, opponent = int(parts[0]), int(parts[1])
        games.append({"me": me, "opp": opponent})
    validate_games(games)
    return games


def validate_games(games):
    """每局必须是先到 11 分且净胜 2 分的有效比分。"""
    if not isinstance(games, list) or not 1 <= len(games) <= 7:
        raise ValueError("局分需为 1–7 局。")
    for game in games:
        if not isinstance(game, dict) or type(game.get("me")) is not int or type(game.get("opp")) is not int:
            raise ValueError("局分格式不正确。")
        me, opponent = game["me"], game["opp"]
        if not 0 <= me <= 30 or not 0 <= opponent <= 30:
            raise ValueError("单局比分超出范围。")
        high, low = max(me, opponent), min(me, opponent)
        if high < 11 or high - low < 2:
            raise ValueError(f"这局比分不成立：{me}-{opponent}（需先到 11 分且净胜 2 分）。")
    return games


def match_result(games):
    won = sum(1 for game in games if game["me"] > game["opp"])
    lost = len(games) - won
    return {"won_games": won, "lost_games": lost, "won": won > lost}


def match_stats(matches):
    played = len(matches)
    won = sum(1 for match in matches if match.get("won"))
    recent = [bool(match.get("won")) for match in matches[:5]]
    return {"played": played, "won": won, "lost": played - won,
            "win_rate": (won / played) if played else None, "recent": recent}


# --- 多球计时 ---
def drill_timeline(sets=4, balls=30, seconds_per_ball=3, rest_seconds=45):
    """生成“练球—休息”交替的时间轴，供计时器使用。"""
    if type(sets) is not int or not 1 <= sets <= 20:
        raise ValueError("组数需为 1–20。")
    if type(balls) is not int or not 5 <= balls <= 200:
        raise ValueError("每组球数需为 5–200。")
    if type(seconds_per_ball) not in (int, float) or not 1 <= seconds_per_ball <= 10:
        raise ValueError("每球秒数需在 1–10 秒之间。")
    if type(rest_seconds) not in (int, float) or not 0 <= rest_seconds <= 300:
        raise ValueError("组间休息需在 0–300 秒之间。")
    work = float(balls) * float(seconds_per_ball)
    phases = []
    cursor = 0.0
    for index in range(sets):
        phases.append({"kind": "work", "set": index + 1, "start": cursor, "end": cursor + work})
        cursor += work
        if index < sets - 1 and rest_seconds:
            phases.append({"kind": "rest", "set": index + 1, "start": cursor, "end": cursor + float(rest_seconds)})
            cursor += float(rest_seconds)
    return {"phases": phases, "work_seconds": work, "total_seconds": cursor, "sets": sets,
            "balls": balls, "seconds_per_ball": seconds_per_ball, "rest_seconds": rest_seconds}


def phase_at(timeline, elapsed):
    """当前处于哪个阶段；已结束时返回 None。"""
    if elapsed >= timeline["total_seconds"]:
        return None
    for phase in timeline["phases"]:
        if phase["start"] <= elapsed < phase["end"]:
            return phase
    return None


def completed_sets(timeline, elapsed):
    return sum(1 for phase in timeline["phases"] if phase["kind"] == "work" and phase["end"] <= elapsed)


# --- 技术打卡统计 ---
def practice_stats(drills, today=None):
    from datetime import date, timedelta
    today = today or date.today()
    start = (today - timedelta(days=today.weekday())).isoformat()
    week = [row for row in drills if row.get("day", "") >= start]
    by_technique, last = {}, {}
    for row in drills:
        technique = row.get("technique")
        by_technique[technique] = by_technique.get(technique, 0) + 1
        day = row.get("day", "")
        if day and day > last.get(technique, ""):
            last[technique] = day
    stale = []
    for item in TECHNIQUES:
        day = last.get(item["id"])
        if not day:
            stale.append({"id": item["id"], "name": item["name"], "reason": "还没练过"})
        elif (today - date.fromisoformat(day)).days >= 14:
            stale.append({"id": item["id"], "name": item["name"], "reason": f"上次 {day}"})
    return {"week_count": len(week), "week_minutes": sum(row.get("minutes", 0) for row in week),
            "total_count": len(drills), "by_technique": by_technique, "last_by_technique": last, "stale": stale}


# --- 打卡日历、技术分布、比赛与技术联动 ---
def practice_heatmap(drills, weeks=8, today=None):
    """按周分列的打卡格子；每格是该日练习次数，未来日期留空。"""
    today = today or date.today()
    counts = {}
    for drill in drills:
        day = drill.get("day")
        if day:
            counts[day] = counts.get(day, 0) + 1
    start = today - timedelta(days=weeks * 7 - 1)
    start -= timedelta(days=start.weekday())
    columns, current = [], start
    while current <= today:
        column = []
        for offset in range(7):
            day = current + timedelta(days=offset)
            column.append(None if day > today else {"day": day.isoformat(), "count": counts.get(day.isoformat(), 0)})
        columns.append(column)
        current += timedelta(days=7)
    return columns


def technique_totals(drills):
    """各技术累计练习次数、组数与分钟，按分钟从多到少。"""
    totals = {}
    for drill in drills:
        item = totals.setdefault(drill.get("technique"), {"count": 0, "minutes": 0, "sets": 0})
        item["count"] += 1
        item["minutes"] += drill.get("minutes", 0)
        item["sets"] += drill.get("sets", 0)
    names = {technique["id"]: technique["name"] for technique in TECHNIQUES}
    return [{"id": tid, "name": names.get(tid, tid), **values}
            for tid, values in sorted(totals.items(), key=lambda pair: -pair[1]["minutes"])]


def focus_winrates(matches):
    """按“本场想练的技术”汇总场次与胜率；没填技术的比赛不计入。"""
    buckets = {}
    for match in matches:
        focus = match.get("focus")
        if not focus:
            continue
        item = buckets.setdefault(focus, {"played": 0, "won": 0})
        item["played"] += 1
        item["won"] += 1 if match.get("won") else 0
    names = {technique["id"]: technique["name"] for technique in TECHNIQUES}
    return [{"id": fid, "name": names.get(fid, fid), "played": values["played"], "won": values["won"],
             "rate": values["won"] / values["played"]}
            for fid, values in sorted(buckets.items(), key=lambda pair: (-pair[1]["played"], pair[0]))]
