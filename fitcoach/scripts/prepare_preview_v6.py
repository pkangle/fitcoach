"""独立演示数据库，不伪造完成记录，也不写正常使用数据库。"""
from dataclasses import asdict
from pathlib import Path
import sys,json

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coach.domain import Profile
from coach.journey import create_program
from coach.storage import Store


def main():
    store=Store(ROOT/"data"/"preview_v6.db")
    examples={
        "v6-gym":Profile(name="新手·健身房",goal="增肌",equipment="健身房",days=[0,2,5],minutes=60),
        "v6-home":Profile(name="新手·徒手",goal="减脂",equipment="徒手",days=[0,2,5],minutes=30),
        "v6-ppl":Profile(name="有经验·推拉腿",goal="增肌",experience="有经验",equipment="健身房",days=[0,1,2,3,4,5],minutes=60),
    }
    export={}
    for key,p in examples.items():
        plan=create_program(p,[])
        export[key]=plan
        if key not in store.profiles():
            store.save_profile(key,asdict(p));store.save_workspace(key,{"onboarded":True,"demo":True,"program":plan})
    (ROOT/"docs"/"TRAINING_EXAMPLES_V6.json").write_text(json.dumps(export,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("v6 preview prepared: separate database, three profile scenarios, no invented completions.")


if __name__=="__main__":main()
