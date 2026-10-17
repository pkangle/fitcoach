"""生成相同条件下的目标对照，仅输出方案，不写入用户数据库。"""
import json
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coach.domain import Profile, make_plan


def main():
    examples = {}
    for goal in ["减脂", "增肌", "维持"]:
        p = Profile(goal=goal, days=[0, 2, 5], minutes=40, equipment="健身房", experience="新手")
        examples[goal] = make_plan(p, today=date(2026, 10, 19))
    experienced = Profile(goal="增肌", days=[0, 1, 3, 4], minutes=60, equipment="健身房", experience="有经验")
    examples["有经验增肌4天"] = make_plan(experienced, today=date(2026, 10, 19))
    target = ROOT / "docs" / "TRAINING_EXAMPLES_V5.json"
    target.write_text(json.dumps(examples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for goal, plan in examples.items():
        summary = plan["weekly_summary"]
        print(goal, "strength_sessions=", summary["strength_sessions"], "cardio_minutes=", summary["cardio_minutes"], "sets=", sum(summary["pattern_sets"].values()))


if __name__ == "__main__":
    main()
