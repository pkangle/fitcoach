"""小型策展动作库：教学来源与训练参数分开，组次为项目起步规则。"""
from copy import deepcopy

NHS = "https://www.nhs.uk/live-well/exercise/strength-exercises/"
NHS_VIDEO = "https://www.nhs.uk/live-well/exercise/strength-and-flex-exercise-plan-how-to-videos/"
MAYO = "https://www.mayoclinichealthsystem.org/hometown-health/speaking-of-health/pump-you-up-exercise-with-dumbbells-video"
CORE = "https://www.sport.gov.cn/n20001280/n20001265/n20066978/c24924877/content.html"
NHS_PLAYERS = {"chair_squat": "1763916272001", "squat": "1763919389001", "wall_push": "1763919379001"}


def entry(id, name, pattern, equipment, steps, cue, easier, source, video=None, timed=False):
    return {"id": id, "name": name, "pattern": pattern, "equipment": equipment,
            "steps": steps, "cue": cue, "easier": easier, "source": source,
            "video_page": video, "timed": timed, "checked": "2026-10-16",
            "player": ("https://players.brightcove.net/79855382001/EkC1XU82e_default/index.html?videoId=" + NHS_PLAYERS[id]) if id in NHS_PLAYERS else None,
            "media_mode": "原站观看；未取得转载授权，不下载搬运", "review": "公开资料中文简述，尚未经现场教练复核"}


CATALOG = {e["id"]: e for e in [
    entry("chair_squat", "坐站练习", "蹲", "徒手",
          ["使用靠墙、不滑动的椅子，双脚踩稳。", "身体略前倾，站起，再有控制地坐回。"],
          "不要向后跌坐；椅子不稳定时不要做。", "减少幅度，先熟悉起身过程。", NHS, NHS_VIDEO),
    entry("squat", "徒手深蹲", "蹲", "徒手",
          ["双脚稳定站立，留出舒适间距。", "屈髋屈膝下蹲，膝盖随脚尖方向，平稳站起。"],
          "脚跟保持着地；深度以稳定、无痛为限。", "换成坐站练习。",
          "https://www.sport.gov.cn/n20001280/n20001265/n20066978/c29401699/content.html", NHS_VIDEO),
    entry("wall_push", "墙面俯卧撑", "推", "徒手",
          ["面对墙壁，双手撑墙。", "身体保持整体移动，屈肘靠近墙，再推回。"],
          "不要塌腰或用头去够墙。", "靠近墙一些。", NHS, NHS_VIDEO),
    entry("knee_push", "跪姿俯卧撑", "推", "徒手",
          ["双膝着垫，双手支撑。", "肩髋膝保持稳定，屈肘降低，再推回。"],
          "不塌腰、不憋气；先控制幅度。", "换成墙面俯卧撑。",
          "https://www.mayoclinic.org/healthy-lifestyle/fitness/multimedia/modified-pushup/vid-20084674",
          "https://www.mayoclinic.org/healthy-lifestyle/fitness/multimedia/modified-pushup/vid-20084674"),
    entry("bridge", "仰卧臀桥", "髋伸", "徒手",
          ["仰卧屈膝，双脚着地。", "平稳抬起臀部，再缓慢放回。"],
          "不要为了抬高而过度挺腰。", "降低抬起幅度。", CORE),
    entry("calf", "扶椅提踵", "小腿", "徒手",
          ["扶住稳固椅背，站稳。", "缓慢抬起脚跟，再放下。"],
          "不要借反弹完成；椅子只用于平衡。", "减少抬起高度。", NHS),
    entry("side_leg", "站姿侧抬腿", "髋外展", "徒手",
          ["扶稳椅背，保持直立。", "一侧腿向侧方抬起后放回，两边都做。"],
          "不侧倒身体；次数按每侧记录。", "缩小活动范围。", NHS),
    entry("db_squat", "哑铃深蹲", "蹲", "哑铃",
          ["双手各持哑铃垂在身体两侧。", "平稳屈髋屈膝，再站回起始位置。"],
          "不以追求重量牺牲控制；公斤数按单只记录。", "换成徒手深蹲。", MAYO, MAYO),
    entry("db_row", "支撑式单臂哑铃划船", "拉", "哑铃",
          ["用稳固支撑保持躯干稳定，另一手持哑铃。", "屈肘拉起哑铃，再控制放下，两侧分别做。"],
          "避免扭腰甩动；次数按每侧、重量按单只记录。", "降低负重。",
          "https://www.mayoclinic.org/healthy-lifestyle/fitness/multimedia/bent-over-row/vid-20084680",
          "https://www.mayoclinic.org/healthy-lifestyle/fitness/multimedia/bent-over-row/vid-20084680"),
    entry("db_press", "哑铃卧推", "推", "哑铃",
          ["躺在稳固训练凳上，双脚稳定，双手持哑铃。", "平稳推起，再控制下降。"],
          "需要训练凳；无合适支撑时换墙面俯卧撑。重量按单只记录。", "降低负重或换墙面俯卧撑。", MAYO, MAYO),
    entry("curl", "哑铃弯举", "屈肘", "哑铃",
          ["站稳，双手握住哑铃。", "保持上臂稳定，屈肘举起，再缓慢放回。"],
          "不要后仰借力；重量按单只记录。", "降低负重。", MAYO, MAYO),
    entry("walk", "轻松步行", "有氧", "徒手",
          ["选平坦、安全的路线，先慢走。", "保持舒适节奏，结束前逐步放慢。"],
          "不需要冲刺；按实际秒数记录。", "缩短时间或休息。",
          "https://www.nhs.uk/live-well/exercise/walking-for-health/", timed=True),
]}


def media(page, publisher, title, *, match="exact", notes="", duration=None,
          media_type="video", language="中文", player=None):
    """只登记已核对的原站，不猜测媒体流、时长或转载许可。"""
    return {"media_page": page, "video_page": page if media_type == "video" else None,
            "publisher": publisher, "media_title": title, "language": language,
            "duration": duration, "media_type": media_type, "video_match": match,
            "media_notes": notes, "player": player, "last_checked": "2026-10-16",
            "page_validation": "页面标题与发布者已核对",
            "playback_validation": "未逐条验证实际播放"}


# 国内中文原站优先。foundation 和 related_variant 必须向用户说明差别。
_DOMESTIC = {
    "chair_squat": media("https://ncncd.chinacdc.cn/jkzt_14579/shanghaiyf/202606/t20260605_1836520.htm", "中国疾控中心慢病中心", "预防老年人跌倒·8.坐站练习", notes="防跌倒系列坐站示范，可学习起坐步骤；视频面向老年人，本项目不照搬其训练量。原站可能限制自动访问。"),
    "squat": media("https://tv.cctv.com/2022/07/09/VIDE0ddSIeGuGhsJsIGEzR1s220709.shtml", "央视网·健康之路", "日常锻炼误区多（三）·深蹲", notes="中文深蹲讲解。演示者的深度不一定适合自己，以稳定、无痛幅度为准。"),
    "wall_push": media("https://news.cctv.com/2020/06/29/ARTIvFFMeYMv320ZSDgDbLxp200629.shtml", "央视网·新闻频道", "居家胸部力量分级指导", media_type="article", notes="国内文字资料明确介绍扶墙/扶椅俯卧撑；尚未找到经核对的中国官方同动作视频。英文示范保留为备用。"),
    "knee_push": media("https://www.sdjzu.edu.cn/tyjxb/info/1007/1671.htm", "山东建筑大学·体育教学部", "跪姿俯卧撑讲解示范", notes="大学体育教学部原站中文讲解；已核对页面含原站视频播放器，打开原站观看。"),
    "bridge": media("https://tv.cctv.com/2018/07/10/VIDE4vUWW09TMVRnADoBqM5m180710.shtml", "央视网·健身动起来", "世界杯居家健身系列·夹球臀桥", match="related_variant", notes="视频是夹球臀桥变式，增加了夹球要求。本项目为普通双腿臀桥，可参考抬髋过程，不需要夹球，也不照搬视频组数。"),
    "calf": media("https://ncncd.chinacdc.cn/jkzt_14579/shanghaiyf/202606/t20260605_1836517.htm", "中国疾控中心慢病中心", "预防老年人跌倒·5.提踵", notes="基础提踵示范；学习动作，不套用不同人群的训练量。原站可能限制自动访问。"),
    "side_leg": media("https://ncncd.chinacdc.cn/jkzt_14579/shanghaiyf/202606/t20260605_1836514.htm", "中国疾控中心慢病中心", "预防老年人跌倒·2.直腿侧抬", notes="站姿直腿侧抬示范，扶物保持平衡；不是侧卧抬腿。原站可能限制自动访问。"),
    "db_squat": media("https://tv.cctv.com/2022/07/09/VIDE0ddSIeGuGhsJsIGEzR1s220709.shtml", "央视网·健康之路", "先学徒手深蹲·基础动作", match="foundation", notes="这段中国视频讲徒手深蹲，不是双哑铃深蹲。先学习基础蹲姿；完全对应的负重版本见备用来源。"),
    "db_row": media("https://tv.cctv.com/2025/05/26/VIDExvy2lxyUBFelktgndhFi250526.shtml", "央视网·健身动起来", "郑少忠·壶铃屈体单臂划船", duration="05:18", match="related_variant", notes="视频使用壶铃、屈体站姿，与本项目支撑式哑铃划船的器材和支撑方式不同。可了解后拉路线，不照搬站姿、重量和组数。"),
    "db_press": media("https://peu.cuhk.edu.cn/page/279", "香港中文大学（深圳）·体育部", "健身器械使用指引", media_type="article", notes="国内大学自由重量注意事项，非哑铃卧推单动作视频。本动作暂缺经验证的国内官方完全对应视频，备用提供海外教学合集。"),
    "curl": media("https://tv.cctv.com/2018/10/15/VIDE6BXmfrjGFqXEwZhmjMNX181015.shtml", "央视网·健身动起来", "邹俊东·哑铃弯举教学", notes="中国教练中文弯举教学，原站观看；实际重量由控制能力决定。"),
    "walk": media("https://tv.cctv.com/2020/04/07/VIDER2P6ONje12S4tmpMIWg6200407.shtml", "央视网·健身动起来", "刘超、李明·正确的走路姿态", notes="中文走路姿态讲解；本项目为轻松步行，不需要照搬更高强度的要求。"),
}


_TEACHING = {
    "chair_squat": {
        "setup": "选无轮、不会滑动的椅子，靠墙放置；地面留出站起空间。",
        "steps": ["坐在椅面前半部，双脚踩实，脚距取舒适宽度。", "身体稍向前倾，让重心来到脚上，用双脚把地面推开。", "平稳站直并站稳，不需要猛甩手臂。", "臀部向后找椅面，有控制地落座；坐稳算完成一次。"],
        "breathing": "站起自然呼气，坐回吸气；不要屏气硬起身。",
        "common_errors": ["向后跌坐 → 放慢坐回速度。", "椅子滑动 → 先换稳固椅子。"],
        "easier": "使用有扶手的稳固椅子，双手辅助起身；仍吃力就暂停。",
        "progression": "连续几次训练能平稳起坐，再逐步减少手的辅助，不急着负重。"},
    "squat": {
        "setup": "双脚取约肩宽的舒适距离，全脚掌着地，前方留出伸手空间。",
        "steps": ["站稳后轻收腹，目视前方，双臂可向前伸帮助平衡。", "髋和膝一起弯曲，想象往身后椅子坐。", "膝盖随脚尖方向，全脚掌保持稳定。", "到能控制、没有疼痛的深度，再平稳蹬地站起。", "站直结束一次，不额外挺腰后仰；站稳再做下一次。"],
        "breathing": "下蹲吸气，起身呼气，保持自然节奏。",
        "common_errors": ["脚跟抬起 → 先蹲浅一点，重新找稳定脚掌。", "膝内扣或躯干失控 → 减小幅度，换坐站练习。"],
        "easier": "换坐站练习，用稳固椅面确定坐回位置。",
        "progression": "先让幅度和节奏一致，再考虑增加次数；负重前先熟悉徒手动作。"},
    "wall_push": {
        "setup": "选牢固墙面，脚底防滑；双手约肩高撑墙，距离取能控制的位置。",
        "steps": ["面对墙站稳，双手约肩宽或稍宽撑墙。", "脚向后退少许，身体形成轻微斜线。", "腹部轻收，身体整体靠近墙，肘部自然弯曲。", "双手推墙回起始位置，肩部不耸起，头、胸、髋一起移动。"],
        "breathing": "靠近墙吸气，推离墙呼气。",
        "common_errors": ["头先伸向墙 → 身体整体移动。", "塌腰或耸肩 → 靠近墙一些。"],
        "easier": "站得更靠近墙，减小倾斜和屈肘幅度。",
        "progression": "稳定完成后再稍离墙远一点，不直接跳到地面俯卧撑。"},
    "knee_push": {
        "setup": "双膝着防滑垫，双手撑地；膝下可加薄垫，腕部取舒适位置。",
        "steps": ["双手约肩宽或稍宽，肩、髋、膝保持自然斜线。", "轻收腹，身体整体下降，肘部弯曲。", "到肩腕舒适、能控制的幅度即可，不用鼻子够地。", "推地回到起始位置，肩、髋一起上升，不先抬臀。"],
        "breathing": "下降吸气，推起呼气。",
        "common_errors": ["腰腹下坠 → 减小幅度或换墙面俯卧撑。", "臀部先抬 → 肩、髋一起推起。"],
        "easier": "换墙面俯卧撑；膝盖不适就不继续跪姿。",
        "progression": "先保证同样控制和幅度，再加次数；标准俯卧撑需要另外学习。"},
    "bridge": {
        "setup": "仰卧垫上，双膝弯曲、双脚踩稳，双手自然放在身体两侧。",
        "steps": ["双脚取舒适间距，全程脚掌接触地面。", "轻收腹，臀部发力缓慢抬髋。", "到躯干与大腿自然延伸的位置，不为高度挺腰。", "停稳片刻，再控制放回；调整呼吸后开始下一次。"],
        "breathing": "抬髋呼气，放下吸气。",
        "common_errors": ["腰过度拱起 → 少抬一些，保持肋骨和骨盆稳定。", "脚滑或腿抽筋 → 放下休息，重设脚的位置。"],
        "easier": "减小抬髋幅度，先练缓慢、可控制的双腿版本。",
        "progression": "先稳定双腿版本；单腿、夹球或负重版本需要新的教学。"},
    "calf": {
        "setup": "双脚踩平地，扶稳固椅背或墙面，支撑物只帮助平衡。",
        "steps": ["身体站直，重心在双脚之间，不全压在椅背上。", "慢慢抬起双脚脚跟，前脚掌保持着地。", "到能站稳的位置，停稳片刻。", "缓慢放下脚跟，回到地面再开始下一次。"],
        "breathing": "全程自然呼吸，不屏气。",
        "common_errors": ["反弹快速起落 → 放慢上下过程。", "脚踝歪向两侧 → 降低高度、握稳支撑。"],
        "easier": "缩小抬起高度，双手扶稳支撑，不在台阶边缘练。",
        "progression": "稳定后再减少支撑依赖，保护物仍触手可及，不直接改单脚。"},
    "side_leg": {
        "setup": "侧方留出空间，一手扶牢固椅背或墙面，双脚站稳。",
        "steps": ["保持直立，重心平稳移到支撑腿。", "另一腿慢慢向侧方抬，脚尖自然朝前。", "只抬到躯干不需要侧倒的高度。", "有控制地放回，站稳再重复；两边分别完成。"],
        "breathing": "抬腿呼气、放回吸气，保持轻松呼吸。",
        "common_errors": ["上身向另一边倒 → 减小抬腿高度。", "甩腿或脚尖外转 → 放慢，重新朝前站稳。"],
        "easier": "缩小侧抬幅度，双手扶稳；先练重心转移。",
        "progression": "稳定后减少手的支撑，不靠甩得更高增加难度。"},
    "db_squat": {
        "setup": "先能控制徒手蹲；双手各握轻哑铃，地面保持空旷。",
        "steps": ["双脚踩稳，双手持铃垂在腿的两侧。", "轻收腹，同时屈髋屈膝，像徒手蹲一样下降。", "全脚掌稳定，哑铃不向前甩，只到能控制的深度。", "平稳蹬地站直，不向后挺腰。", "结束后站稳，再屈髋屈膝把哑铃放到安全位置。"],
        "breathing": "下降吸气，起身呼气，轻负重不屏气硬顶。",
        "common_errors": ["弓背或晃动 → 减重或回到徒手深蹲。", "脚跟离地 → 减小深度，重设脚掌。"],
        "easier": "放下哑铃，改徒手深蹲或坐站练习。",
        "progression": "不按体重推算哑铃重量；先让每次稳定，再考虑小幅调整。"},
    "db_row": {
        "setup": "一手扶牢固训练凳或稳固支撑，双脚站稳，另一手持轻哑铃。",
        "steps": ["屈髋俯身，躯干保持稳定，持铃手自然向下。", "肘部向身体后方移动，把哑铃拉向腰侧。", "不为拉高而扭腰、转身或耸肩。", "有控制地伸肘放回，让哑铃缓慢下降。", "一侧完成后放稳哑铃、换边；次数按每侧记录。"],
        "breathing": "拉起呼气，放下吸气。",
        "common_errors": ["扭腰甩铃 → 减重，保持躯干朝向。", "支撑物晃动 → 停下更换支撑。"],
        "easier": "减轻重量，先徒手练肘向后的路线；没有稳固支撑就跳过。",
        "progression": "先控制下降和躯干稳定，再考虑重量，不以拉得更高作标准。"},
    "db_press": {
        "setup": "需要稳固平训练凳；不熟悉持铃躺下和收铃时先请现场教练示范。",
        "steps": ["仰卧训练凳，头与上背有支撑，双脚稳稳接触地面。", "双手持轻哑铃，手腕自然，前臂支撑住铃。", "控制向上推起，不让两只铃在顶端碰撞。", "慢慢下降到肩部舒适、可控制的位置，不追求更低。", "结束时控制收铃，不向两侧抛下哑铃。"],
        "breathing": "推起呼气，下降吸气。",
        "common_errors": ["手腕折弯或耸肩 → 减重并重设支撑。", "臀离凳、猛挺腰 → 停下，降低难度。"],
        "easier": "减重；没有训练凳或不熟悉收铃时换墙面俯卧撑。",
        "progression": "全程稳定、能安全收铃后再调整重量，初学者不试最大重量。"},
    "curl": {
        "setup": "双脚站稳，膝盖自然，双手握轻哑铃垂在两侧。",
        "steps": ["手腕保持自然，肩放松，上臂留在身体侧方。", "弯曲肘部，把哑铃向上带起。", "到能控制的位置，不后仰、不用肩把铃往前甩。", "慢慢伸肘放下，保持控制；回到起始位置再重复。"],
        "breathing": "弯举呼气，放下吸气。",
        "common_errors": ["后仰甩铃 → 减轻重量，站稳再做。", "肘向前跑很多 → 上臂回到身体侧方。"],
        "easier": "降低重量，或先徒手熟悉屈肘路线。",
        "progression": "同样重量下先做到一致节奏，再考虑小幅增重，不靠摆动补次数。"},
    "walk": {
        "setup": "选平坦不拥挤路线、合脚的鞋，先确认天气和路面。",
        "steps": ["先慢走，让呼吸和步伐逐渐适应。", "自然直立，看前方，双臂随步伐轻摆。", "取能轻松说话的节奏，不强求步频或跨大步。", "结束前渐渐放慢，按实际持续时间记录。"],
        "breathing": "自然呼吸，以能轻松说话的节奏为准，不屏气。",
        "common_errors": ["低头看手机走 → 停稳后再操作。", "突然加速赶目标 → 回到舒适速度，必要时缩短时间。"],
        "easier": "缩短时间，选择更平坦的路线，必要时休息。",
        "progression": "先建立规律再延长时间，不同时增加速度和时间。"},
}

for _id, _e in CATALOG.items():
    # 原版英文来源仅保留在用户主动展开的备用项。
    _fallback = []
    if _e.get("video_page"):
        _fallback.append(media(_e["video_page"], "英国 NHS" if "nhs.uk" in _e["video_page"] else "Mayo Clinic", "海外备用教学", language="英文", player=_e.get("player"), match="collection" if _e["video_page"] in (NHS_VIDEO, MAYO) else "exact", notes="海外原站可能不可用；合集需查找相应动作，不作为默认入口。"))
    _e.update(_TEACHING[_id])
    _e["regression"] = _e["easier"]
    _e["content_source"] = _e["source"]
    _e.update(_DOMESTIC[_id])
    _e["source"] = _e["media_page"]
    _e["fallback_videos"] = _fallback
    _e["media_mode"] = "国内原站优先，版权归原发布者，不下载搬运"
    _e["review"] = "公开教学资料的中文学习笔记，尚未经现场教练逐条复核"
    _e["source_population"] = "一般健身教学"
    if _id in ("chair_squat", "calf", "side_leg"):
        _e["source_population"] = "中老年防跌倒教学"
        _e["media_notes"] += " 基础动作演示参考，训练组次按本项目起步规则，不直接套用原课强度。"

CATALOG["knee_push"]["duration"] = "00:20"
CATALOG["knee_push"]["playback_validation"] = "2026-10-16 浏览器原站播放通过，已观察视频推进至5秒，无播放器错误"
CATALOG["db_squat"]["fallback_videos"] = [media(
    "https://www.mayoclinic.org/zh-hans/healthy-lifestyle/fitness/multimedia/squat/vid-20084682",
    "妙佑医疗国际", "利用哑铃深蹲", language="英文视频／中文文字",
    notes="海外原站，双手哑铃深蹲示范，中文文字配英文演示。")]


SUPPORT_GUIDES = {
    "warmup": {"title": "开始前：先活动，再试练", "minutes": 5,
               "steps": ["慢走或原地踏步约2分钟，逐渐暖起来。", "轻柔活动肩、肘、髋、膝、踝约1分钟，取舒适幅度。", "余下约2分钟徒手试练今天第一个动作；负重动作先用更轻重量熟悉。"],
               **media("https://tv.cctv.com/2020/11/22/VIDEbENHJ8bDa59VrQsHD3Qb201122.shtml", "央视网·健康之路", "健步走前的热身运动也很重要", match="related_guidance", notes="视频为健步走前热身，可了解原则；上方5分钟是项目起步安排，不是视频原处方。")},
    "cooldown": {"title": "结束后：慢下来，轻松放松", "minutes": 3,
                 "steps": ["慢走或缓步约1分钟，让呼吸逐渐平稳。", "在不疼痛的范围轻柔放松今天练过的部位，避免弹震和强压。", "收好器材、少量饮水，再填写实际训练感受。"],
                 **media("https://tv.cctv.com/2020/07/13/VIDEwzf6OBalmri2iNmdbF1d200713.shtml", "央视网·健身动起来", "50+晨练营·姚宁拉伸训练", match="related_guidance", notes="节目面向50+人群；基础拉伸供学习，不把整段视频自动当成你的放松处方。")},
}


def catalog():
    return deepcopy(CATALOG)


def available(equipment):
    # 家有哑铃不代表有训练凳；卧推只在健身房候选内。
    from .catalog_v6 import filter_catalog
    return filter_catalog(CATALOG, equipment)


def alternatives(exercise_id, equipment):
    original = CATALOG[exercise_id]
    return [e for e in available(equipment).values() if e["id"] != exercise_id and e["pattern"] == original["pattern"]]


from .catalog_v6 import extend
extend(CATALOG)
from .coaching_notes import apply_notes
apply_notes(CATALOG)
