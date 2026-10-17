"""计划与实际共用同一动作肌群定义，完成打卡与次数记录分别统计。"""
from .catalog_v6 import MUSCLES
from .exercises import CATALOG


def muscle_comparison(plan,workouts):
    summary=plan.get("weekly_summary",{})
    actual={m:0 for m in MUSCLES};checked={m:0 for m in MUSCLES}
    for w in workouts:
        if w.get("status") not in ("completed","ended_early","in_progress","paused"):continue
        day=w.get("completed_on",w.get("created_on",""))
        if not plan.get("start",day)<=day<=plan.get("end",day):continue
        for i in w.get("items",[]):
            e=CATALOG[i["exercise_id"]]
            for m in e.get("primary",[]):
                actual[m]+=sum(s["status"]=="done" for s in i["sets"])
                checked[m]+=sum(s["status"]=="checked" for s in i["sets"])
    return [{"肌群":m,"计划主练组":summary.get("muscle_sets",{}).get(m,0),"计划辅助参与组":summary.get("secondary_sets",{}).get(m,0),
             "每周参与次数":summary.get("muscle_frequency",{}).get(m,0),"实际有次数记录组":actual[m],"实际仅打卡组":checked[m]} for m in MUSCLES]


def sync_draft(plan,session,p,workout):
    from .domain import training_blocks
    from .programming import weekly_summary
    specs=[]
    for i in workout["items"]:
        specs.append(dict(exercise_id=i["exercise_id"],sets=len(i["sets"]),target=i["sets"][0]["target"],rest=i["sets"][0]["rest"],
                          rir=i.get("rir","保留余力"),warmup_minutes=workout.get("warmup_minutes",6),ramp_seconds=i.get("ramp_seconds",0)))
    session.update(planned_specs=specs,minutes=workout["budget"],cardio_minutes=workout.get("cardio_minutes",0),session_type=workout["session_type"],limits=workout.get("limits",[]))
    session["blocks"]=training_blocks(p,session,{"specs":specs,"warmup_minutes":workout.get("warmup_minutes",6),"aerobic_intensity":workout["aerobic_intensity"]})
    plan["weekly_summary"]=weekly_summary(plan["sessions"])
