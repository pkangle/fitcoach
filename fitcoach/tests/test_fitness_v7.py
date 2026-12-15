"""照片服务及新的组记录协议；不调用真实付费接口。"""
from copy import deepcopy
from dataclasses import asdict
from io import BytesIO
import json,os,tempfile,unittest
from urllib.error import HTTPError
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from streamlit.testing.v1 import AppTest
from coach.ai_config import AIConfig,PROVIDERS
from coach.food_vision import prepare_photo,validate_estimate,estimate_photo,vision_config
from coach.domain import Profile,local_today
from coach.storage import Store
from coach.journey import create_program
from coach.training import draft,start,mutate

ROOT=Path(__file__).resolve().parents[1]
RESULT={"foods":[{"name":"米饭","portion":"熟米饭约150g","kcal_low":170,"kcal_high":210},{"name":"鸡腿","portion":"带皮鸡腿一只","kcal_low":200,"kcal_high":300}],"assumptions":["酱汁及用油无法准确判断"],"missing":["米饭实际克数"]}


def photo_bytes():
    buffer=BytesIO();Image.new("RGB",(180,180),"white").save(buffer,format="PNG");return buffer.getvalue()


class PhotoTests(unittest.TestCase):
    def test_preprocess_strips_metadata_and_enforces_limits(self):
        result=prepare_photo(photo_bytes())
        with Image.open(BytesIO(result)) as image:self.assertEqual(image.format,"JPEG");self.assertFalse(image.getexif())
        for value in (b'not an image',b'x'*(10*1024*1024+1),b''):
            with self.assertRaises(ValueError):prepare_photo(value)
        buffer=BytesIO();Image.new("RGB",(32,32)).save(buffer,format="PNG")
        with self.assertRaises(ValueError):prepare_photo(buffer.getvalue())

    def test_food_ranges_are_validated_and_total_is_computed(self):
        result=validate_estimate({**RESULT,"kcal_low":1,"kcal_high":2})
        self.assertEqual((result["kcal_low"],result["kcal_high"]),(370,510))
        for malformed in ({"insufficient":True},{**RESULT,"foods":[]},{**RESULT,"assumptions":[]},
                          {**RESULT,"foods":[{**RESULT["foods"][0],"kcal_low":float('nan')}]},
                          {**RESULT,"foods":[{**RESULT["foods"][0],"kcal_high":100}]}):
            with self.assertRaises(ValueError):validate_estimate(malformed)

    def test_vision_key_is_not_borrowed_from_different_provider(self):
        with patch.dict(os.environ,{"FITCOACH_AI_PROVIDER":"deepseek","FITCOACH_AI_API_KEY":"text-secret"},clear=True):
            config=vision_config({});self.assertEqual(config.api_key,"");self.assertFalse(config.configured)
            with patch.dict(os.environ,{"FITCOACH_VISION_API_KEY":"image-secret"}):
                config=vision_config({});self.assertTrue(config.configured);self.assertNotIn("image-secret",repr(config))
            mine=vision_config({"vision_mode":"byok","vision_key":"own","vision_model":"qwen-vl-plus"})
            self.assertEqual(mine.api_key,"own");self.assertFalse(vision_config({"vision_mode":"offline"}).enabled)

    def test_image_payload_failure_and_no_automatic_network_when_offline(self):
        config=AIConfig("byok","dashscope","synthetic-key",PROVIDERS["dashscope"]["base_url"],"qwen-vl-plus")
        reply={"choices":[{"message":{"content":json.dumps(RESULT)}}]}
        with patch('coach.food_vision._send',return_value=reply) as send:
            result,status=estimate_photo(photo_bytes(),"米饭吃一半",config)
            self.assertEqual(result["kcal_high"],510)
            payload=send.call_args.args[1];parts=payload["messages"][1]["content"]
            self.assertTrue(parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
            self.assertIn("米饭吃一半",parts[0]["text"]);self.assertNotIn("synthetic-key",json.dumps(payload))
        with patch('coach.food_vision._send') as send:
            self.assertIsNone(estimate_photo(photo_bytes(),"",AIConfig("offline","dashscope",enabled=False))[0]);send.assert_not_called()
        with patch('coach.food_vision._send',return_value={"choices":[{"message":{"content":"not JSON"}}]}):
            self.assertIsNone(estimate_photo(photo_bytes(),"",config)[0])

    def test_missing_vision_model_has_specific_safe_error(self):
        config=AIConfig("byok","dashscope","synthetic-key",PROVIDERS["dashscope"]["base_url"],"qwen3-vl-plus")
        body=BytesIO(json.dumps({"error":{"code":"model_not_found","message":"Model not exist."}}).encode())
        error=HTTPError(config.endpoint,404,"Not Found",{},body)
        with patch('coach.food_vision._send',side_effect=error):
            result,status=estimate_photo(photo_bytes(),"",config)
        self.assertIsNone(result)
        self.assertIn("图片模型",status)
        self.assertIn("业务空间",status)
        self.assertNotIn("synthetic-key",status)


class WorkoutTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.store=Store(Path(tmp.name)/"test.db");self.p=Profile(goal="增肌",equipment="健身房",minutes=60)
        self.store.save_profile("u",asdict(self.p));program=create_program(self.p,[])
        self.store.save_workspace("u",{"onboarded":True,"program":program})
        cache=draft(self.p,program["sessions"][0],[]);cache["source_revision"]=program["revision"]
        w=start(self.store,"u",cache,self.p);self.w=mutate(self.store,"u",w["id"],w["version"],"warmup")

    def test_per_set_weights_and_reversible_record(self):
        i=self.w["items"][0];records=[{"id":s["id"],"actual":10-n,"weight":20+n*5,"completed":True} for n,s in enumerate(i["sets"])]
        w=mutate(self.store,"u",self.w["id"],self.w["version"],"save_sets",item_id=i["id"],records=records)
        self.assertEqual([s["weight"] for s in w["items"][0]["sets"]],[r["weight"] for r in records])
        empty=[{"id":s["id"],"actual":None,"weight":None,"completed":False} for s in i["sets"]]
        w=mutate(self.store,"u",w["id"],w["version"],"save_sets",item_id=i["id"],records=empty)
        self.assertTrue(all(s["status"]=="pending" and s["actual"] is None for s in w["items"][0]["sets"]))

    def test_invalid_rows_are_atomic_and_versions_are_enforced(self):
        i=self.w["items"][0];s=i["sets"][0];row={"id":s["id"],"actual":10,"weight":20.,"completed":True}
        for records in ([row,row],[row,{"id":"foreign","actual":10}], [{**row,"weight":float('inf')}],[{**row,"actual":0}]):
            with self.assertRaises(ValueError):mutate(self.store,"u",self.w["id"],self.w["version"],"save_sets",item_id=i["id"],records=records)
            self.assertEqual(self.store.workouts("u")[0],self.w)
        w=mutate(self.store,"u",self.w["id"],self.w["version"],"save_sets",item_id=i["id"],records=[row])
        with self.assertRaises(ValueError):mutate(self.store,"u",w["id"],self.w["version"],"save_sets",item_id=i["id"],records=[row])

    def test_completion_tiles_are_idempotent_and_restore_entered_values(self):
        i=self.w["items"][0];s=i["sets"][0]
        w=mutate(self.store,"u",self.w["id"],self.w["version"],"save_sets",item_id=i["id"],records=[{"id":s["id"],"actual":8,"weight":25.,"rir":2,"completed":True}])
        w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=False)
        self.assertEqual(w["items"][0]["sets"][0]["status"],"pending")
        self.assertIsNone(w["items"][0]["sets"][0]["actual"])
        w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=True)
        restored=w["items"][0]["sets"][0]
        self.assertEqual((restored["status"],restored["actual"],restored["weight"],restored["rir"]),("done",8,25.,2))
        w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=True)
        self.assertEqual(w["items"][0]["sets"][0],restored)
        with self.assertRaises(ValueError):mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id="foreign",completed=True)

    def test_set_tile_starts_rest_once_and_manual_timer_survives_undo(self):
        i=self.w["items"][0];s=i["sets"][0];w=self.w
        with patch('coach.training.time.time',return_value=1000.):
            w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=True)
        self.assertEqual(w["rest_until"],1000+s["rest"])
        with patch('coach.training.time.time',return_value=1010.):
            w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=True)
        self.assertEqual(w["rest_until"],1000+s["rest"])
        w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=False)
        self.assertEqual(w["rest_until"],0)
        with patch('coach.training.time.time',return_value=1020.):
            w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=True)
            w=mutate(self.store,"u",w["id"],w["version"],"rest",seconds=90)
            w=mutate(self.store,"u",w["id"],w["version"],"set_completed",item_id=i["id"],set_id=s["id"],completed=False)
        self.assertEqual(w["rest_until"],1110.)


class PhotoUITests(unittest.TestCase):
    def test_confirm_edit_save_invalidate_and_day_history(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{"FITCOACH_DB_PATH":str(Path(folder)/"test.db"),"FITCOACH_VISION_API_KEY":"synthetic-key"}):
            store=Store();p=Profile();store.save_profile("u",asdict(p));store.save_workspace("u",{"onboarded":True,"program":create_program(p,[])})
            raw=BytesIO(photo_bytes());raw.name="test.png";raw.size=len(raw.getvalue())
            with patch('streamlit.file_uploader',return_value=raw),patch('coach.nutrition_screen.estimate_photo',return_value=(validate_estimate(RESULT),"测试识别")):
                app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30)
                app.query_params["profile"]="u"
                app.run().switch_page("app_pages/nutrition.py").run()
                app.button(key="analyze_photo").click().run();self.assertFalse(app.exception)
                self.assertEqual(store.intakes("u"),[])
                app.text_input(key="photo_description").set_value("只吃一半").run()
                self.assertFalse(any(b.key=="save_photo_meal" for b in app.button))
                app.button(key="analyze_photo").click().run();self.assertFalse(app.exception)
                next(n for n in app.number_input if str(n.key).startswith("photo_low_")).set_value(250)
                next(n for n in app.number_input if str(n.key).startswith("photo_high_")).set_value(320)
                app.button(key="save_photo_meal").click().run();self.assertFalse(app.exception)
                rows=store.intakes("u");self.assertEqual(len(rows),1);self.assertEqual((rows[0]["kcal_low"],rows[0]["kcal_high"]),(250,320))
                self.assertNotIn("base64",json.dumps(rows));self.assertNotIn("synthetic-key",json.dumps(rows))
                app.run();self.assertEqual(len(store.intakes("u")),1)
                app.switch_page("app_pages/progress.py").run();app.button_group(key="record_kind").set_value("饮食").run();self.assertFalse(app.exception)
                self.assertTrue(any("米饭" in m.value for m in app.markdown))
