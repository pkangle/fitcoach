"""可独立测试的业务规则。具体组次与10%能量调整为原型规则，不是指南原文。"""
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from math import isfinite
from datetime import datetime, timezone


def local_today():
    return datetime.now(timezone(timedelta(hours=8))).date()

DAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
GOALS = ["减脂", "增肌", "维持", "不确定"]
SKILLS = ["投篮", "运球", "防守脚步"]


@dataclass
class Profile:
    name: str = "同学"
    age: int = 21
    sex: str = "男"
    height: float = 175.0
    weight: float = 70.0
    goal: str = "维持"
    experience: str = "新手"
    activity: str = "轻度活动"
    days: list = field(default_factory=lambda: [0, 2, 5])
    minutes: int = 40
    equipment: str = "徒手"
    sport: str = "无"
    skill: str = "投篮"
    court: bool = False
    basketball: bool = False
    diet: str = "普通饮食"
    allergies: str = ""
    risk: bool = False
    gym_resources: list = field(default_factory=lambda: ["器械推胸", "高位下拉", "坐姿划船", "腿举", "腿弯举", "腿屈伸", "肩推器械", "龙门架", "哑铃", "杠铃与保护架", "训练凳", "单车", "椭圆机", "跑步机"])
    split: str = "自动"
    cardio: str = "自动"

    def validate(self):
        for value, low, high, label in [(self.age, 1, 100, "年龄"), (self.height, 120, 220, "身高"),
                                       (self.weight, 30, 200, "体重"), (self.minutes, 15, 90, "单次分钟数")]:
            if not isinstance(value, (int, float)) or not isfinite(value) or not low <= value <= high:
                raise ValueError(f"{label}超出输入范围")
        if self.goal not in GOALS or self.sex not in ["男", "女"]:
            raise ValueError("目标或公式参数不合法")
        if self.activity not in ["久坐", "轻度活动", "中度活动"] or self.experience not in ["新手", "有经验"]:
            raise ValueError("活动水平或训练经验不合法")
        if self.equipment not in ["徒手", "哑铃", "健身房"] or self.sport not in ["无", "篮球"]:
            raise ValueError("器材或运动项目不受支持")
        from .catalog_v6 import GYM_RESOURCES
        if self.split not in ("自动", "全身", "上下肢", "推拉腿") or self.cardio not in ("自动", "快走", "慢跑", "跑走结合", "单车", "椭圆机", "低冲击"):
            raise ValueError("分化或有氧偏好不合法")
        if not isinstance(self.gym_resources, list) or any(r not in GYM_RESOURCES for r in self.gym_resources):
            raise ValueError("器材清单不合法")
        if self.skill not in SKILLS or self.diet not in ["普通饮食", "素食"]:
            raise ValueError("专项能力或饮食选择不合法")
        if not self.days or len(self.days) > 6 or len(set(self.days)) != len(self.days):
            raise ValueError("请选择1–6个不同训练日，至少留一天休息")
        if any(type(d) is not int or d not in range(7) for d in self.days):
            raise ValueError("训练日不合法")
        return self


def metrics(p):
    p.validate()
    bmi = p.weight / (p.height / 100) ** 2
    bmr = 10 * p.weight + 6.25 * p.height - 5 * p.age + (5 if p.sex == "男" else -161)
    factor = {"久坐": 1.2, "轻度活动": 1.375, "中度活动": 1.55}[p.activity]
    return {"bmi": round(bmi, 1), "bmr": round(bmr), "tdee": round(bmr * factor),
            "note": "BMI不能代替体脂测量；Mifflin–St Jeor公式与活动系数只是能量估算。"}


def recent_logs(logs, today=None):
    today = today or local_today()
    result = []
    for row in logs:
        try:
            day = date.fromisoformat(row["day"])
            if today - timedelta(days=6) <= day <= today:
                result.append(row)
        except (ValueError, KeyError, TypeError):
            continue
    return sorted(result, key=lambda row: row["day"])


def screen(p, logs=()):
    p.validate()
    reasons = []
    if not 18 <= p.age <= 64:
        reasons.append("首版个性化计划仅覆盖18–64岁一般健康成年人。")
    if p.risk:
        reasons.append("你报告了伤病、运动相关症状、慢性病、孕期或饮食障碍等需专业评估的情况。")
    if any(row.get("pain") for row in recent_logs(logs)):
        reasons.append("最近7天记录了运动疼痛，请先明确原因，再恢复自动训练计划。")
    bmi = p.weight / (p.height / 100) ** 2
    if bmi < 18.5 or bmi >= 30:
        reasons.append("当前身高体重比超出本原型自动处方范围，需进一步个体评估；这不是诊断。")
    return reasons


def nutrition(p, m):
    from .calories import energy_budget
    b=energy_budget(p)
    return {"goal":b["goal"],"energy_kcal":b["target"],"protein_g":b["protein_g"],"protein_source":"ISSN-PROTEIN-2017",
            "notes":[b["method"],b["limits"],"饮食页可按实际食物记录热量范围或换算营养标签，不自动开一份通用食谱。"],
            "source_ids":["NIDDK-ENERGY","ISSN-PROTEIN-2017"]}


def training_blocks(p, session, blueprint=None):
    from .programming import session_blueprint
    from .programming_v6 import exercise_seconds
    from .exercises import CATALOG
    blueprint = blueprint or session_blueprint(p, session)
    warm = blueprint.get("warmup_minutes", blueprint["specs"][0].get("warmup_minutes",6))
    items = [{"动作": "一般热身＋专项热身", "分钟": warm, "要求": "先提升体温、活动相关关节，再用轻重量试做主要动作；热身组不计正式组"}]
    for spec in blueprint["specs"]:
        eid = spec["exercise_id"]
        timed = CATALOG[eid]["timed"]
        duration = max(1, int(exercise_seconds(spec) // 60))
        requirement = blueprint["aerobic_intensity"] if timed else f'{spec["sets"]}组×{spec["target"]}次' + ("/侧" if eid in ("db_row", "side_leg") else "") + f'，组间休息{spec["rest"]}秒；{spec["rir"]}'
        items.append({"动作": CATALOG[eid]["name"], "分钟": duration, "要求": requirement})
    spare = session["minutes"] - warm - 3 - sum(i["分钟"] for i in items[1:])
    if spare > 0:
        items.append({"动作": "机动时间", "分钟": spare, "要求": "用于器材准备、动作学习或额外休息；提前完成可结束，不必加组凑时长"})
    items.append({"动作": "舒缓活动", "分钟": 3, "要求": "逐渐平稳呼吸，记录实际表现"})
    return items


def strength(p, minutes):
    return training_blocks(p, {"kind": "通用·力量", "minutes": minutes})


def sport_block(p, minutes):
    if not p.basketball:
        exercise = "低速防守滑步与停步练习（无球）"
        note = "原型练习：每轮20秒练习、40秒休息，动作稳定优先；补充篮球后才能练有球技能。"
    elif p.skill == "投篮" and not p.court:
        exercise = "原地控球与持球准备姿势"
        note = "没有篮筐，暂不安排投篮；获取场地后再做固定点命中率基线测试。"
    else:
        exercise, note = {
            "投篮": ("近距离定点投篮", "分组练习，每组5次并记录命中/出手；组间休息，不追求速度。"),
            "运球": ("原地左右手控球", "每轮左右手各20秒，再休息40秒；记录失误次数。"),
            "防守脚步": ("低速防守滑步与停步", "每轮20秒练习、40秒休息；保持可控制的速度。"),
        }[p.skill]
    return [{"动作": "轻松移动与热身", "分钟": 5, "要求": "避免突然冲刺"},
            {"动作": exercise, "分钟": minutes - 8, "要求": note},
            {"动作": "放松与能力记录", "分钟": 3, "要求": "记录命中/出手或失误，与自己的基线比较"}]


def make_plan(p, logs=(), mode="combined", today=None):
    from .programming import ENGINE_VERSION, week_schedule, session_blueprint, weekly_summary
    m = metrics(p)
    recent = recent_logs(logs, today)
    fatigue = sum(r.get("fatigue", 0) for r in recent) / len(recent) if recent else 0
    minutes = max(15, int(p.minutes * 0.8)) if fatigue >= 7 else p.minutes
    sessions, policy, notes = week_schedule(p, logs, today)
    for session in sessions:
        session["minutes"] = minutes
        blueprint = session_blueprint(p, session, today=today)
        session.update(planned_specs=blueprint["specs"], reason=blueprint["reason"],
                       cardio_minutes=blueprint["cardio_minutes"], session_type=blueprint["session_type"],
                       aerobic_intensity=blueprint["aerobic_intensity"], limits=blueprint["notes"])
        session["blocks"] = training_blocks(p, session, blueprint)
    notes += ["基础动作可以重合，目标差别体现在周频率、正式组量、余力、休息和有氧配比。",
              "具体组次、目标差异和进阶阈值属于项目的保守起步规则，并非从指南逐字复制的个人处方。",
              "每周150–300分钟中等强度有氧是长期目标，按可坚持的量逐步增加；力量分钟数不计作有氧。"]
    if fatigue >= 7:
        notes.append("最近7天平均疲劳≥7/10，本周期时间预算减少约20%；开始训练前仍会结合逐组表现检查。")
    return {"engine_version": ENGINE_VERSION, "metrics": m, "nutrition": nutrition(p, m),
            "sessions": sessions, "prescription": policy, "weekly_summary": weekly_summary(sessions), "notes": notes,
            "weekly_minutes": sum(s["minutes"] for s in sessions),
            "adjustment": "减量" if fatigue >= 7 else "目标对应的起步负荷", "profile_snapshot": asdict(p)}


def validate_plan(plan, p):
    if len(plan["sessions"]) > len(p.days):
        raise ValueError("训练日超出可用日历")
    for session in plan["sessions"]:
        if session["day_index"] not in p.days or session["minutes"] > p.minutes:
            raise ValueError("计划不满足用户时间限制")
        if sum(b["分钟"] for b in session["blocks"]) != session["minutes"]:
            raise ValueError("训练时间块不一致")
    return plan
