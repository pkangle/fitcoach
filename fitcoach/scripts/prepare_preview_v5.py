"""独立演示档案：同一条件对比三个目标，无伪造完成记录。"""
from dataclasses import asdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coach.domain import Profile
from coach.journey import create_program
from coach.storage import Store


def main():
    store = Store(ROOT / "data" / "preview_v5.db")
    for key, goal in [("v5-fat", "减脂"), ("v5-muscle", "增肌"), ("v5-keep", "维持")]:
        if key in store.profiles():
            continue
        p = Profile(name=goal + "体验", goal=goal, days=[0, 2, 5], minutes=40, equipment="健身房")
        store.save_profile(key, asdict(p))
        store.save_workspace(key, {"onboarded": True, "demo": True, "program": create_program(p, [])})
    print("Prepared isolated v5 preview: 3 goals, no fabricated workout records.")


if __name__ == "__main__":
    main()
