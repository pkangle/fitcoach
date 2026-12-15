import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
from uuid import uuid4

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "fitcoach.db"


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


class Store:
    """本地多档案演示；不是有认证隔离的多用户服务。"""
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("FITCOACH_DB_PATH", str(DEFAULT_DB)))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, profile_id TEXT, created TEXT, body TEXT);
            CREATE TABLE IF NOT EXISTS logs(profile_id TEXT, day TEXT, body TEXT, PRIMARY KEY(profile_id, day));
            CREATE TABLE IF NOT EXISTS workspaces(profile_id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workouts(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS intakes(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, day TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS measurements(profile_id TEXT, day TEXT, weight REAL NOT NULL, PRIMARY KEY(profile_id, day));
            CREATE TABLE IF NOT EXISTS pp_matches(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, day TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pp_drills(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, day TEXT NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pp_gear(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, day TEXT NOT NULL, body TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.path, timeout=10)
        try:
            with con:
                yield con
        finally:
            con.close()

    def profiles(self):
        with self.connect() as con:
            return {k: json.loads(v) for k, v in con.execute("SELECT id,body FROM profiles ORDER BY id")}

    def save_profile(self, key, body):
        with self.connect() as con:
            con.execute("INSERT OR REPLACE INTO profiles VALUES (?,?)", (key, json.dumps(body, ensure_ascii=False)))

    def save_report(self, key, report):
        with self.connect() as con:
            con.execute("INSERT INTO reports(profile_id,created,body) VALUES (?,?,?)",
                        (key, now(), json.dumps(report, ensure_ascii=False)))

    def reports(self, key):
        with self.connect() as con:
            return [{"id": row[0], "created": row[1], "report": json.loads(row[2])} for row in con.execute(
                "SELECT id,created,body FROM reports WHERE profile_id=? ORDER BY id DESC LIMIT 20", (key,))]

    def save_log(self, key, row):
        if date.fromisoformat(row["day"]) > datetime.fromisoformat(now()).date():
            raise ValueError("不能记录未来打卡")
        if not 0 <= row["fatigue"] <= 10 or not 0 <= row["minutes"] <= 300 or not 30 <= row["weight"] <= 200:
            raise ValueError("打卡数值超出范围")
        with self.connect() as con:
            con.execute("INSERT OR REPLACE INTO logs VALUES (?,?,?)", (key, row["day"], json.dumps(row, ensure_ascii=False)))

    def logs(self, key):
        from .exercises import CATALOG
        with self.connect() as con:
            rows = [json.loads(row[0]) for row in con.execute("SELECT body FROM logs WHERE profile_id=? ORDER BY day", (key,))]
        for w in self.workouts(key):
            if w["status"] in ("completed", "ended_early"):
                rows.append({"day": w["completed_on"], "minutes": w["actual_minutes"],
                             "fatigue": w["fatigue"], "pain": w["pain"], "note": w["note"],
                             "kind": w["title"], "session_id": w["id"], "weight_measured": False,
                             "type": w.get("session_type", "strength") if any(not CATALOG[i["exercise_id"]]["timed"] and any(s["status"] in ("done","checked") for s in i["sets"]) for i in w["items"]) else "cardio",
                             "focus": w.get("focus", "full")})
        return sorted(rows, key=lambda r: r["day"])

    def workouts(self, key):
        with self.connect() as con:
            return [json.loads(row[0]) for row in con.execute("SELECT body FROM workouts WHERE profile_id=? ORDER BY rowid DESC", (key,))]

    def delete_profile(self, key):
        with self.connect() as con:
            for table in ("logs", "reports", "workspaces", "workouts", "intakes", "measurements", "pp_matches", "pp_drills", "pp_gear"):
                con.execute(f"DELETE FROM {table} WHERE profile_id=?", (key,))
            con.execute("DELETE FROM profiles WHERE id=?", (key,))

    def workspace(self, key):
        with self.connect() as con:
            row = con.execute("SELECT body FROM workspaces WHERE profile_id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else {}

    def save_workspace(self, key, body):
        with self.connect() as con:
            con.execute("INSERT OR REPLACE INTO workspaces VALUES (?,?)", (key, json.dumps(body, ensure_ascii=False)))

    def save_intake(self,key,row):
        from .calories import validate_intake
        validate_intake(row)
        with self.connect() as con:
            if con.execute("SELECT id FROM intakes WHERE id=?",(row["id"],)).fetchone():raise ValueError("这餐已保存，不能重复提交。")
            con.execute("INSERT INTO intakes VALUES (?,?,?,?)",(row["id"],key,row["day"],json.dumps(row,ensure_ascii=False)))
            self._invalidate_food_day(con,key,row["day"])

    def intakes(self,key,include_void=False):
        with self.connect() as con:rows=[json.loads(r[0]) for r in con.execute("SELECT body FROM intakes WHERE profile_id=? ORDER BY day,rowid",(key,))]
        return rows if include_void else [r for r in rows if not r.get("void")]

    @staticmethod
    def _invalidate_food_day(con,key,day):
        row=con.execute("SELECT body FROM workspaces WHERE profile_id=?",(key,)).fetchone()
        if row:
            ws=json.loads(row[0]);ws["complete_food_days"]=[d for d in ws.get("complete_food_days",[]) if d!=day]
            con.execute("UPDATE workspaces SET body=? WHERE profile_id=?",(json.dumps(ws,ensure_ascii=False),key))

    def void_intake(self,key,entry_id,void=True):
        with self.connect() as con:
            row=con.execute("SELECT body FROM intakes WHERE id=? AND profile_id=?",(entry_id,key)).fetchone()
            if not row:raise ValueError("摄入记录不存在。")
            body=json.loads(row[0]);body["void"]=bool(void)
            con.execute("UPDATE intakes SET body=? WHERE id=? AND profile_id=?",(json.dumps(body,ensure_ascii=False),entry_id,key))
            self._invalidate_food_day(con,key,body["day"])

    def save_measurement(self,key,day,weight):
        from .domain import local_today
        from math import isfinite
        if date.fromisoformat(day)>local_today() or not isinstance(weight,(int,float)) or not isfinite(weight) or not 30<=weight<=200:raise ValueError("日期或体重不合法。")
        with self.connect() as con:con.execute("INSERT OR REPLACE INTO measurements VALUES (?,?,?)",(key,day,float(weight)))

    def measurements(self,key):
        with self.connect() as con:return [{"day":d,"weight":w} for d,w in con.execute("SELECT day,weight FROM measurements WHERE profile_id=? ORDER BY day",(key,))]

    # --- 乒乓球：比赛记录与技术打卡 ---
    def save_match(self,key,row):
        from .domain import local_today
        from .pingpong import match_result,validate_games
        if not isinstance(row,dict):raise ValueError("比赛记录格式不正确。")
        day=row.get("day") or local_today().isoformat()
        if date.fromisoformat(day)>local_today():raise ValueError("不能记录未来比赛。")
        games=row.get("games") or []
        validate_games(games)
        body={"id":row.get("id") or uuid4().hex,"day":day,"opponent":(row.get("opponent") or "").strip()[:30],
              "games":games,"note":(row.get("note") or "")[:300],"focus":row.get("focus") or ""}
        body.update(match_result(games))
        with self.connect() as con:con.execute("INSERT OR REPLACE INTO pp_matches VALUES (?,?,?,?)",(body["id"],key,day,json.dumps(body,ensure_ascii=False)))
        return body

    def matches(self,key):
        with self.connect() as con:return [json.loads(r[0]) for r in con.execute("SELECT body FROM pp_matches WHERE profile_id=? ORDER BY day DESC,rowid DESC",(key,))]

    def delete_match(self,key,mid):
        with self.connect() as con:con.execute("DELETE FROM pp_matches WHERE id=? AND profile_id=?",(mid,key))

    def save_drill(self,key,row):
        from .domain import local_today
        from .pingpong import TECHNIQUES
        if not isinstance(row,dict):raise ValueError("练习记录格式不正确。")
        day=row.get("day") or local_today().isoformat()
        if date.fromisoformat(day)>local_today():raise ValueError("不能记录未来练习。")
        if row.get("technique") not in {t["id"] for t in TECHNIQUES}:raise ValueError("请选择要记录的技术。")
        sets,minutes=row.get("sets"),row.get("minutes")
        if type(sets) is not int or not 1<=sets<=60:raise ValueError("练习组数需为 1–60。")
        if type(minutes) is not int or not 1<=minutes<=300:raise ValueError("练习分钟数需为 1–300。")
        balls=row.get("balls",0)
        if balls and (type(balls) is not int or not 1<=balls<=2000):raise ValueError("每组球数不合法。")
        body={"id":row.get("id") or uuid4().hex,"day":day,"technique":row["technique"],"sets":sets,
              "balls":balls or 0,"minutes":minutes,"note":(row.get("note") or "")[:300],
              "source":row.get("source") if row.get("source") in ("计时器","手动") else "手动"}
        with self.connect() as con:con.execute("INSERT OR REPLACE INTO pp_drills VALUES (?,?,?,?)",(body["id"],key,day,json.dumps(body,ensure_ascii=False)))
        return body

    def drills(self,key):
        with self.connect() as con:return [json.loads(r[0]) for r in con.execute("SELECT body FROM pp_drills WHERE profile_id=? ORDER BY day DESC,rowid DESC",(key,))]

    def delete_drill(self,key,did):
        with self.connect() as con:con.execute("DELETE FROM pp_drills WHERE id=? AND profile_id=?",(did,key))


    # --- 乒乓球：器材配置记录 ---
    def save_gear(self,key,row):
        from .domain import local_today
        if not isinstance(row,dict):raise ValueError("器材记录格式不正确。")
        blade=(row.get("blade") or "").strip()
        forehand=(row.get("forehand") or "").strip()
        backhand=(row.get("backhand") or "").strip()
        if not (blade or forehand or backhand):raise ValueError("至少填写一件器材。")
        day=row.get("day") or local_today().isoformat()
        if date.fromisoformat(day)>local_today():raise ValueError("不能记录未来日期。")
        body={"id":row.get("id") or uuid4().hex,"day":day,"blade":blade[:40],"forehand":forehand[:40],
              "backhand":backhand[:40],"note":(row.get("note") or "")[:300]}
        with self.connect() as con:con.execute("INSERT OR REPLACE INTO pp_gear VALUES (?,?,?,?)",(body["id"],key,day,json.dumps(body,ensure_ascii=False)))
        return body

    def gear(self,key):
        with self.connect() as con:return [json.loads(r[0]) for r in con.execute("SELECT body FROM pp_gear WHERE profile_id=? ORDER BY day DESC,rowid DESC",(key,))]

    def delete_gear(self,key,gid):
        with self.connect() as con:con.execute("DELETE FROM pp_gear WHERE id=? AND profile_id=?",(gid,key))
