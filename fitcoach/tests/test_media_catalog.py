"""媒体溯源与动作替换边界，避免以相关视频冒充精确示范。"""
import unittest
from urllib.parse import urlparse

from coach.exercises import CATALOG, SUPPORT_GUIDES, available, alternatives, catalog


class MediaCatalogTests(unittest.TestCase):
    def test_primary_sources_are_chinese_with_traceable_media(self):
        domestic_hosts={"tv.cctv.com","ncncd.chinacdc.cn","www.sdjzu.edu.cn","news.cctv.com","peu.cuhk.edu.cn","www.bilibili.com"}
        for e in CATALOG.values():
            self.assertTrue(e["setup"] and e["steps"] and e["cue"])
            self.assertTrue(e.get("primary") is not None and e.get("secondary") is not None)
            if e.get("video_page"):
                self.assertIn(urlparse(e["video_page"]).hostname,domestic_hosts)
                self.assertEqual(e["language"],"中文")
                self.assertTrue(e["publisher"] and e["media_title"] and e["media_notes"])
        self.assertEqual(CATALOG["lat_pulldown"]["publisher"],"凯圣王")

    def test_related_demos_never_claim_exact_action(self):
        self.assertEqual(CATALOG["lat_pulldown"]["video_match"],"exact")
        self.assertEqual(CATALOG["barbell_press"]["video_match"],"exact")
        self.assertEqual(CATALOG["chest_press"]["video_match"],"exact")
        self.assertIsNone(CATALOG["prone_w"]["video_page"])
        self.assertIsNone(CATALOG["db_floor_press"]["video_page"])
        for guide in SUPPORT_GUIDES.values():
            self.assertEqual(guide["video_match"],"related_guidance")

    def test_replacements_stay_with_pattern_and_actual_equipment(self):
        for equipment in ("徒手", "哑铃", "健身房"):
            candidates = available(equipment)
            for eid, e in candidates.items():
                for alternative in alternatives(eid, equipment):
                    self.assertNotEqual(alternative["id"], eid)
                    self.assertEqual(alternative["pattern"], e["pattern"])
                    self.assertIn(alternative["id"], candidates)
            if equipment != "健身房":
                self.assertNotIn("db_press", candidates)
        self.assertIn("wall_push", [e["id"] for e in alternatives("knee_push", "徒手")])

    def test_readers_cannot_mutate_catalog(self):
        copied = catalog()
        copied["squat"]["steps"].clear()
        self.assertGreaterEqual(len(CATALOG["squat"]["steps"]), 4)


if __name__ == "__main__":
    unittest.main()
