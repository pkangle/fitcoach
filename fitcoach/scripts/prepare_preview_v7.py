"""单独的v7体验数据库，不修改日常数据库。"""
from dataclasses import asdict
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coach.domain import Profile
from coach.storage import Store
from coach.journey import create_program


def main():
    store=Store(ROOT/"data"/"preview_v7.db")
    examples={
        "v7-gym":Profile(name="健身房训练",goal="增肌",equipment="健身房",days=[0,2,5],minutes=60),
        "v7-home":Profile(name="居家训练",goal="减脂",equipment="徒手",days=[0,2,5],minutes=30),
        "v7-ppl":Profile(name="推拉腿训练",goal="增肌",experience="有经验",equipment="健身房",days=[0,1,2,3,4,5],minutes=60),
    }
    for key,p in examples.items():
        if key not in store.profiles():
            store.save_profile(key,asdict(p));store.save_workspace(key,{"onboarded":True,"demo":True,"program":create_program(p,[])})
    print("v7 preview ready. Existing data untouched.")


if __name__=="__main__":main()
