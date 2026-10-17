"""根据日历、器材和肌群编排；训练目标改变配比，不改变肌肉解剖。"""
from copy import deepcopy
from datetime import date, timedelta
from math import ceil
from .catalog_v6 import MUSCLES, filter_catalog

FOCUS_GROUPS = {"full": {"胸","背","腿","前肩","后肩","二头","三头"},
    "upper": {"胸","背","前肩","后肩","二头","三头"}, "lower":{"腿"},
    "push":{"胸","前肩","三头"}, "pull":{"背","后肩","二头"}, "legs":{"腿"}, "cardio":set()}


def profile_signature(p):
    from dataclasses import asdict
    import hashlib, json
    return hashlib.sha256(json.dumps(asdict(p),sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def goal_policy(p):
    goal="维持" if p.goal=="不确定" else p.goal
    novice=p.experience=="新手"
    return {"goal":goal,"novice":novice,"sets":2 if novice or goal=="维持" else 3,
        "strength_days":2 if goal=="维持" else 3,"target":10,"rest":120,"rep_min":8,"rep_max":15,
        "rir":"约3次余力，先学会动作" if novice else "约2次余力，动作质量优先",
        "cardio_finish":15 if goal=="减脂" else 8,"warmup_minutes":8 if novice else 6,"cooldown_minutes":3,
        "source_ids":["ACSM-RT-2026","NSCA-FREQUENCY","ACSM-WEIGHT-2024","WHO-ACTIVITY-2020","CDC-INTENSITY"],
        "strategy": {"减脂":"减脂保留覆盖全身的力量训练，以饮食热量缺口为主，结合达到目标强度的有氧；不把力量课改成无限高次数。",
        "增肌":"按可用天数选择分化，覆盖胸背腿肩及手臂，优先可恢复的训练量，再根据实际表现增加次数或阻力。",
        "维持":"保持主要肌群的规律训练和心肺活动；在时间有限时优先复合动作，辅助动作轮换。"}[goal]}


def week_schedule(p, logs=(), today=None):
    from .domain import local_today, DAYS
    from .programming import select_strength_days, _split_schedule
    today=today or local_today()
    policy=goal_policy(p)
    days=sorted(p.days)
    notes=[]
    split=p.split
    if policy["novice"]:
        if split not in ("自动", "全身") or len(days)>3:
            notes.append("新手先用每周2–3次全身训练建立动作基础；其余可用日安排有氧，不因空闲日多就增加力量频率。")
        split="全身"
    if split=="自动":
        split="推拉腿" if len(days)==6 and not policy["novice"] and p.minutes>=40 else "上下肢" if len(days)>=4 and p.minutes>=30 else "全身"
    assigned={}
    if split=="推拉腿":
        if len(days)<5 or p.minutes<30:
            notes.append("当前天数/时长不适合安排高频推拉腿，已选择全身交替重点，避免一周只覆盖一次部位。")
            split="全身"
        else:
            assigned={d:["push","pull","legs"][i%3] for i,d in enumerate(days)}
            if len(days)==5:
                # 五天以全身三次＋上下肢补充避免某部位长期掉队。
                assigned={d:f for d,f in zip(days,["push","pull","legs","upper","lower"])}
                notes.append("五天使用推/拉/腿＋上/下补充，避免只给部分肌群安排第二次刺激。")
    if split=="上下肢":
        assigned=_split_schedule(days)
        if not assigned:
            notes.append("可用日期无法保持同部位恢复间隔，已改为间隔开的全身课。")
            split="全身"
    if split=="全身":
        assigned={d:"full" for d in select_strength_days(days,policy["strength_days"])}
    # 如果五天混合分化发生相邻同部位，降为可恢复的四日上下肢。
    from itertools import combinations
    if any(FOCUS_GROUPS[a]&FOCUS_GROUPS[b] and min(abs(x-y),7-abs(x-y))<2 for (x,a),(y,b) in combinations(assigned.items(),2)):
        assigned=_split_schedule(days) or {d:"full" for d in select_strength_days(days,3)}
        split="上下肢" if any(f!="full" for f in assigned.values()) else "全身"
        notes.append("已按真实可用日期调整分化，同部位不安排相邻训练日。")
    policy.update(split=split,strength_days=len(assigned))
    counts={};sessions=[]
    for day in sorted(days,key=lambda d:(d-today.weekday())%7):
        focus=assigned.get(day,"cardio")
        scheduled=today+timedelta(days=(day-today.weekday())%7)
        conflict=False
        for row in logs:
            try:gap=(scheduled-date.fromisoformat(row["day"])).days
            except (KeyError,TypeError,ValueError):continue
            if row.get("type") in ("strength","mixed") and 0<=gap<2 and FOCUS_GROUPS.get(row.get("focus","full"),FOCUS_GROUPS["full"])&FOCUS_GROUPS[focus]:conflict=True
        if conflict:focus="cardio"
        count=counts.get(focus,0);counts[focus]=count+1
        variant=["A","B","C"][count%3]
        label={"full":"全身交替重点","upper":"上肢","lower":"下肢","push":"胸肩三头 · 推","pull":"背后二头 · 拉","legs":"下肢 · 腿","cardio":"心肺训练"}[focus]
        sessions.append(dict(day=DAYS[day],day_index=day,kind="通用·轻松有氧" if focus=="cardio" else "通用·力量",
            title=f'{policy["goal"]} · {label}'+("" if focus=="cardio" else variant),focus=focus,variant=variant,goal=policy["goal"],
            minutes=p.minutes,session_type="cardio" if focus=="cardio" else "strength",recovery_note="近期同部位力量训练过近，本次只安排低强度恢复。" if conflict else ""))
    if len(assigned)<2:notes.append("可用日期不足以安排每周至少两次力量训练；不会把缺少的课挤在同一天。")
    if p.equipment=="徒手":notes.append("纯徒手条件无法充分提供背阔肌、二头等拉类阻力。会安排低阻力控制练习并标记局限，不能称为完整健身房增肌方案。")
    return sessions,policy,notes


def exercise_seconds(spec):
    from .exercises import CATALOG
    e=CATALOG[spec["exercise_id"]]
    active=spec["target"] if e["timed"] else spec["target"]*e.get("seconds_per_rep",4)
    return 45+spec.get("ramp_seconds",0)+spec["sets"]*active+max(0,spec["sets"]-1)*spec["rest"]


def estimate_specs(specs):
    warm=specs[0].get("warmup_minutes",6) if specs else 6
    return ceil(warm+3+sum(exercise_seconds(s) for s in specs)/60)


def _choose(allowed,*ids):
    return next((eid for eid in ids if eid in allowed),None)


def _slots(p,session,allowed):
    novice=p.experience=="新手"
    pick=lambda *ids:_choose(allowed,*ids)
    chest=pick("chest_press","db_floor_press","incline_push","knee_push","wall_push") if novice else pick("barbell_press","chest_press","db_floor_press","knee_push","incline_push","wall_push")
    row=pick("seated_row","db_row","prone_w")
    lat=pick("lat_pulldown","db_row","prone_w")
    quad=pick("leg_press","db_squat","squat","chair_squat")
    hinge=pick("leg_curl","db_rdl","bridge") if novice else pick("db_rdl","leg_curl","bridge")
    shoulder=pick("machine_shoulder","db_shoulder","prone_y")
    side=pick("lateral_raise","prone_y")
    rear=pick("reverse_fly","prone_w")
    curl=pick("cable_curl","curl","self_curl")
    tri=pick("triceps_pushdown","db_triceps","close_knee_push")
    focus=session.get("focus","full");v=session.get("variant","A")
    if novice and focus=="full" and v=="B":
        hinge=pick("bridge")
    if not novice and v=="B":
        chest=pick("incline_db_press",chest)
    if focus=="upper":ids=([chest,lat,row,side,shoulder,curl,tri] if v=="A" else [row,chest,shoulder,lat,rear,tri,curl])
    elif focus in ("lower","legs"):
        # A膝主导、B髋主导；腿弯举不能代替髋伸，避免重复安排同一个动作。
        hip=pick("db_rdl","bridge")
        ids=([quad,hip,pick("leg_curl","bridge"),pick("leg_extension","split_squat"),"calf","dead_bug"] if v=="A"
             else [hip,quad,pick("leg_curl","bridge"),pick("split_squat","leg_extension"),"calf","dead_bug"])
    elif focus=="push":ids=[chest,pick("incline_db_press","db_press", "incline_push"),shoulder,side,tri]
    elif focus=="pull":ids=[lat,row,rear,curl,"dead_bug"]
    elif v=="A":ids=[quad,chest,lat,hinge,side,tri,"dead_bug"]
    elif v=="B":ids=[hinge,row,chest,quad,shoulder,curl]
    else:ids=[quad,chest,row,hinge,rear,curl,tri,"calf"]
    return list(dict.fromkeys(eid for eid in ids if eid and eid in allowed))


def cardio_id(p,allowed,recovery=False):
    if recovery:return "walk"
    preferred={"快走":"brisk_walk","慢跑":"jog","跑走结合":"run_walk","单车":"cycle","椭圆机":"elliptical","低冲击":"low_impact"}.get(p.cardio)
    if preferred=="jog" and p.experience=="新手":preferred="run_walk"
    if preferred in allowed:return preferred
    return _choose(allowed,"elliptical","cycle","brisk_walk","low_impact")


def session_blueprint(p,session,history=(),today=None):
    from .domain import local_today
    from .exercises import CATALOG
    from .programming import _progress
    today=today or local_today();policy=goal_policy(p)
    equipment=session.get("equipment",p.equipment)
    resources=session.get("gym_resources",p.gym_resources)
    allowed=filter_catalog(CATALOG,equipment,resources,copy_values=False)
    focus=session.get("focus","full");budget=session["minutes"];notes=[]
    recovery=bool(session.get("recovery_note")) or session["kind"].startswith("恢复")
    intensity="RPE约5–6/10：能说话但不能唱歌；不以器械速度数字代替自身强度。"
    if recovery:intensity="低强度恢复：可轻松交谈，不计入中高强度有氧目标。"
    if p.cardio=="慢跑" and p.experience=="有经验" and not recovery:intensity="先以可持续的配速跑；若只能说几个词，属于较高强度，缩短时长并充分恢复。"
    warm=policy["warmup_minutes"]
    cardio=0
    if session["kind"]!="通用·力量":
        eid=cardio_id(p,allowed,recovery)
        duration=max(3,min(budget-warm-4,15 if recovery else 25 if policy["novice"] else 40))
        past=[]
        for w in history:
            try:gap=(today-date.fromisoformat(w["completed_on"])).days
            except (ValueError,KeyError,TypeError):continue
            if 0<=gap<=13 and w.get("session_type")=="cardio":past.append(w)
        past.sort(key=lambda w:(w["completed_on"],w.get("started_at",0)),reverse=True)
        if not recovery and past:
            pairs=[]
            for w in past[:2]:
                sets=[s for i in w.get("items",[]) if i["exercise_id"]==eid for s in i["sets"]]
                pairs.append((w,sets))
            good=len(pairs)==2 and all(w.get("status")=="completed" and not w.get("pain") and w.get("fatigue",10)<=5 and sets and all(s["status"]=="done" and s.get("actual",0)>=s["target"] for s in sets) for w,sets in pairs)
            if good:
                duration=min(budget-warm-4,45,min(sum(s["actual"] for s in sets)//60 for _,sets in pairs)+5)
                notes.append("最近两次同类有氧完整完成且可承受，最多增加5分钟，受本次时间预算限制。")
            else:
                last,sets=pairs[0]
                actual=sum(s.get("actual") or 0 for s in sets if s["status"]=="done")//60
                if actual:duration=min(duration,actual)
                notes.append("当前记录不足以进阶，保持或参考实际完成时间减少，不把仅打卡当作完成了目标分钟。")
        specs=[dict(exercise_id=eid,sets=1,target=duration*60,rest=0,warmup_minutes=warm)]
        cardio=duration
    else:
        specs=[]
        for index,eid in enumerate(_slots(p,session,allowed)):
            e=CATALOG[eid];compound=e.get("compound",False)
            spec=dict(exercise_id=eid,sets=policy["sets"],target=10 if compound else 12,rest=120 if compound else 60,
                      rep_min=8 if compound else 10,rep_max=12 if compound else 15,rir=policy["rir"],warmup_minutes=warm,
                      primary=e["primary"],secondary=e["secondary"])
            spec["ramp_seconds"]=60 if index>0 and compound and e["equipment"]!="徒手" else 0
            specs.append(_progress(spec,history,today))
        # 短课先保留前四项主要模式的完整组数，避免七八个动作各做一组。
        reserve=min(10,budget//5) if policy["goal"]=="减脂" and budget>=35 else 0
        while len(specs)>4 and estimate_specs(specs)+reserve+1>budget:
            gone=specs.pop()
            notes.append(CATALOG[gone["exercise_id"]]["name"]+"本次不单独安排；优先主要动作，辅助部位在其他训练日轮换。")
        # 有氧不能挤掉主要力量组；剩余时长不足时放到其他日补充。
        while estimate_specs(specs)>budget and any(s["sets"]>2 for s in specs):
            next(s for s in reversed(specs) if s["sets"]>2)["sets"]-=1
        if len(specs)==4 and estimate_specs(specs)>budget:
            covered={m for s in specs[:3] for m in CATALOG[s["exercise_id"]]["primary"]}
            if focus!="full" or {"胸","背","腿"}<=covered:
                gone=specs.pop()
                notes.append(CATALOG[gone["exercise_id"]]["name"]+"留到其他训练日，本次保留前三项的完整组数。")
        while estimate_specs(specs)>budget and any(s["sets"]>1 for s in specs):
            candidates=[s for s in reversed(specs) if s["sets"]>1]
            candidates[0]["sets"]-=1
        while estimate_specs(specs)>budget and len(specs)>1:
            gone=specs.pop()
            notes.append(CATALOG[gone["exercise_id"]]["name"]+"因本次时间不足未安排，周覆盖统计会反映缺项。")
        if not specs or estimate_specs(specs)>budget:raise ValueError("当前时长无法容纳基本热身与可用动作。")
        if any(s["sets"]<policy["sets"] for s in specs):notes.append("本次时间只够较低训练量，已减少正式组并保留组间休息；这不是完整增肌训练量。")
        spare=budget-estimate_specs(specs)-1
        cardio=min(policy["cardio_finish"],spare) if spare>=5 else 0
        if cardio:
            specs.append(dict(exercise_id=cardio_id(p,allowed),sets=1,target=cardio*60,rest=0,warmup_minutes=warm))
            while estimate_specs(specs)>budget:specs[-1]["target"]-=60;cardio-=1
    if p.cardio=="慢跑" and policy["novice"]:notes.append("新手选择慢跑时先使用跑走结合，熟悉连续运动后再逐步提高跑步占比。")
    if equipment=="徒手":notes.append("背与二头仅为低阻力控制/自我阻力练习，缺少可量化的拉类负荷；可考虑补充哑铃或拉力器材。")
    if p.cardio!="自动" and not recovery:
        expected={"单车":"cycle","椭圆机":"elliptical"}.get(p.cardio)
        if expected and expected not in allowed:notes.append("当前器材清单不含所选有氧设备，已改为快走或低冲击踏步。")
    personal=f'{p.experience}，每周可用{len(p.days)}天、每次{budget}分钟，使用{equipment}。'
    return dict(specs=specs,title=session.get("title") or f'{policy["goal"]} · 全身训练',policy=policy,
        session_type="mixed" if cardio and session["kind"]=="通用·力量" else "cardio" if session["kind"]!="通用·力量" else "strength",
        focus=focus,variant=session.get("variant","A"),cardio_minutes=cardio,aerobic_intensity=intensity,
        warmup_minutes=warm,cooldown_minutes=3,reason=session.get("recovery_note") or personal+policy["strategy"],notes=notes)


def weekly_summary(sessions):
    from .exercises import CATALOG
    primary={m:0 for m in MUSCLES};secondary={m:0 for m in MUSCLES};frequency={m:0 for m in MUSCLES};patterns={}
    cardio=moderate=0
    for session in sessions:
        involved=set()
        for spec in session.get("planned_specs",[]):
            e=CATALOG[spec["exercise_id"]]
            if e["timed"]:
                cardio+=spec["target"]//60
                if e["id"]!="walk":moderate+=spec["target"]//60
                continue
            for m in e["primary"]:primary[m]+=spec["sets"];involved.add(m)
            for m in e["secondary"]:secondary[m]+=spec["sets"];involved.add(m)
            patterns[e["pattern"]]=patterns.get(e["pattern"],0)+spec["sets"]
        for m in involved:frequency[m]+=1
    missing=[m for m in MUSCLES[:6] if not primary[m] and not secondary[m]]
    return dict(strength_sessions=sum(s["kind"]=="通用·力量" for s in sessions),cardio_minutes=cardio,moderate_cardio_minutes=moderate,
        moderate_gap_minutes=max(0,150-moderate),pattern_sets=patterns,muscle_sets=primary,secondary_sets=secondary,muscle_frequency=frequency,missing_muscles=missing,
        missing_direct=[m for m in MUSCLES[:6] if primary[m]==0],
        count_note="主练组与辅助参与组分别列出，不叠加成所谓有效组；纯徒手拉类阻力有限。有氧为计划时间，实际强度不能由运动名称保证。")
