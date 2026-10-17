"""独立的演示数据库；不写用户的 fitcoach.db，不伪造训练成绩。"""
import sys
from pathlib import Path
from dataclasses import asdict
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coach.storage import Store
from coach.domain import Profile, local_today
from coach.journey import create_program

store = Store(ROOT / "data" / "preview_v4.db")
if "v4-demo" not in store.profiles():
    p = Profile(name="体验者", days=sorted([local_today().weekday(), (local_today().weekday()+2)%7]), minutes=30)
    store.save_profile("v4-demo", asdict(p))
    store.save_workspace("v4-demo", {"onboarded": True, "demo": True, "program": create_program(p, [])})
print("Independent preview database ready.")
