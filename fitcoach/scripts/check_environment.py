"""环境验收：模型推理与页面加载；使用临时数据库，不调用付费API。"""
import sys
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import cv2
    import mediapipe as mp
    import numpy as np
    from streamlit.testing.v1 import AppTest
    from coach.storage import Store

    model = ROOT / "models" / "pose_landmarker_lite.task"
    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
    )
    with mp.tasks.vision.PoseLandmarker.create_from_options(options) as detector:
        result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,
                                                    data=np.zeros((256, 256, 3), dtype=np.uint8)), 0)
        assert not result.pose_landmarks
    print("MediaPipe model inference OK; OpenCV", cv2.__version__)
    with tempfile.TemporaryDirectory(prefix="fitcoach-smoke-") as folder:
        store = Store(Path(folder) / "smoke.db")
        with patch("coach.storage.Store", lambda: store), patch.dict(os.environ, {"FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""}):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            assert not app.exception, app.exception
            app.button(key="demo_preview").click().run()
            assert not app.exception, app.exception
            for page in ["app_pages/coach.py", "app_pages/week.py", "app_pages/progress.py", "app_pages/library.py", "app_pages/nutrition.py", "app_pages/pingpong.py"]:
                app.switch_page(page).run()
                assert not app.exception, (page, app.exception)
    print("Onboarding and all 7 pages loaded successfully with an isolated database.")


if __name__ == "__main__":
    main()
