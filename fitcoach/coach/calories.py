"""能量账本：缺口目标与完整摄入记录分开，不把未记的一餐当作没吃。"""
from datetime import date,timedelta
from math import isfinite
from statistics import mean
from uuid import uuid4
from .domain import metrics,local_today


def energy_budget(p,ratio=None):
    m=metrics(p);goal="维持" if p.goal=="不确定" else p.goal
    ratio={"减脂":-.15,"增肌":.05,"维持":0}[goal] if ratio is None else ratio
    low,high={"减脂":(-.2,0),"增肌":(0,.1),"维持":(0,0)}[goal]
    if type(ratio) not in (int,float) or not isfinite(ratio) or not low<=ratio<=high:raise ValueError("能量调整超出当前目标范围。")
    target=round(m["tdee"]*(1+ratio));floor=1500 if p.sex=="男" else 1200
    return {**m,"goal":goal,"ratio":ratio,"target":max(target,floor),"adjustment_kcal":max(target,floor)-m["tdee"],
        "limited":target<floor,"protein_g":[round(p.weight*1.4),round(p.weight*2)],
        "method":"Mifflin–St Jeor静息代谢估算 × 日常活动系数；活动水平已包含通常训练，不再加回运动消耗。",
        "limits":"起始估算，不是实测消耗或固定减重承诺；结合连续2–4周体重均值与记录复核。"}


def label_energy(energy,unit,base_amount,portion):
    if any(type(v) not in (int,float) or not isfinite(v) for v in (energy,base_amount,portion)) or energy<0 or base_amount<=0 or portion<=0:raise ValueError("标签与份量需为有效数值。")
    if unit not in ("kcal","kJ"):raise ValueError("请选择kcal或kJ。")
    return round(energy/(4.184 if unit=="kJ" else 1)*portion/base_amount)


def validate_intake(row):
    if not isinstance(row,dict) or not row.get("id") or not row.get("name","").strip():raise ValueError("请填写这餐名称。")
    if date.fromisoformat(row["day"])>local_today():raise ValueError("不能记录未来摄入。")
    lo,hi=row["kcal_low"],row["kcal_high"]
    if any(type(v) not in (int,float) or not isfinite(v) for v in (lo,hi)) or not 0<=lo<=hi<=10000:raise ValueError("热量范围不合法。")
    if row.get("source") not in ("营养标签","手动输入","AI估算待校正","AI照片估算"):raise ValueError("摄入来源不合法。")
    return row


def intake_row(name,scene,lo,hi,source,day=None,note="",entry_id=None):
    if type(lo) not in (int,float) or type(hi) not in (int,float):raise ValueError("请填写热量，不能把留空当作零摄入。")
    return validate_intake(dict(id=entry_id or uuid4().hex,day=(day or local_today()).isoformat(),name=name.strip()[:100],scene=scene,
        kcal_low=round(lo),kcal_high=round(hi),source=source,note=note[:500]))


def day_summary(rows,target,tdee,complete=False,day=None):
    day=(day or local_today()).isoformat();selected=[r for r in rows if r["day"]==day]
    lo=sum(r["kcal_low"] for r in selected);hi=sum(r["kcal_high"] for r in selected)
    return {"entries":len(selected),"low":lo,"high":hi,"remaining_low":target-hi,"remaining_high":target-lo,
            "estimated_gap":[tdee-hi,tdee-lo] if complete and selected else None,"complete":complete}


def weight_trend(rows,today=None):
    today=today or local_today()
    a=[r["weight"] for r in rows if today-timedelta(days=13)<=date.fromisoformat(r["day"])<=today-timedelta(days=7)]
    b=[r["weight"] for r in rows if today-timedelta(days=6)<=date.fromisoformat(r["day"])<=today]
    if len(a)<3 or len(b)<3:return {"ready":False,"note":"前后两个7天各至少记录3次体重再比较均值，不根据单日涨跌改热量。"}
    return {"ready":True,"previous":round(mean(a),2),"current":round(mean(b),2),"change":round(mean(b)-mean(a),2),"note":"变化包含水分、糖原及测量波动，不等同脂肪变化。"}


def estimate_meal(text,scene,api_key="",model=""):
    from .llm import structured_coach
    result,status=structured_coach('估算所描述的一餐，输出{"kcal_low":500,"kcal_high":800,"assumptions":["份量和用油假设"],"missing":["待确认信息"]}。'
        '只估算描述的食物，分量和油酱不明时给范围；不冒充食物检测或品牌营养标示。信息太少返回{"insufficient":true}。不虚构用户已吃食物，不开食谱。',
        {"description":text[:2000],"scene":scene},api_key,model)
    if not isinstance(result,dict) or result.get("insufficient"):return None,status+"；请补充食物、大小/克数、做法与饮料。"
    lo,hi=result.get("kcal_low"),result.get("kcal_high")
    if type(lo) not in (int,float) or type(hi) not in (int,float) or not isfinite(lo) or not isfinite(hi) or not 0<=lo<=hi<=5000 or not isinstance(result.get("assumptions"),list) or not result["assumptions"]:return None,status+"；估算未通过检查。"
    return result,status
