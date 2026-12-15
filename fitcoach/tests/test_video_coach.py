"""Video payload and short-clip validation without external API calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import cv2
import numpy as np

from coach.ai_config import AIConfig
from coach.video_coach import analyze_exercise_video, prepare_video


def sample_clip(seconds=3):
    with TemporaryDirectory() as temp:
        path = Path(temp) / "sample.mp4"
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 12, (320, 240))
        if not writer.isOpened():
            raise RuntimeError("Test video encoder unavailable")
        for index in range(12 * seconds):
            frame = np.zeros((240, 320, 3), dtype=np.uint8)
            cv2.circle(frame, (80 + index, 110), 20, (255, 255, 255), -1)
            writer.write(frame)
        writer.release()
        return path.read_bytes()


class VideoCoachTests(unittest.TestCase):
    def test_short_clip_is_sampled_without_persistence(self):
        frames, fps = prepare_video(sample_clip(), "camera.mp4")
        self.assertGreaterEqual(len(frames), 6)
        self.assertGreater(fps, 0)
        self.assertLess(sum(map(len, frames)), 7 * 1024 * 1024)
        self.assertTrue(all(frame.startswith(b"\xff\xd8") for frame in frames))

    def test_invalid_and_too_short_clips_are_rejected(self):
        with self.assertRaises(ValueError):
            prepare_video(b"not video", "camera.mp4")
        with self.assertRaises(ValueError):
            prepare_video(sample_clip(1), "camera.mp4")

    def test_api_receives_video_and_only_returns_feedback(self):
        config = AIConfig("project", "dashscope", "secret", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen3-vl-plus")
        fake = {"choices": [{"message": {"content": "约2秒时上身晃动；放慢下蹲。侧面视角有限。"}}]}
        with patch("coach.video_coach._send", return_value=fake) as send:
            answer, status = analyze_exercise_video(sample_clip(), "camera.mp4", "徒手深蹲", "脚跟着地", "检查躯干", config)
        self.assertEqual(status, "分析完成")
        self.assertIn("上身晃动", answer)
        payload = send.call_args.args[1]
        parts = payload["messages"][1]["content"]
        self.assertEqual(parts[1]["type"], "video")
        self.assertGreaterEqual(len(parts[1]["video"]), 6)
        self.assertTrue(parts[1]["video"][0].startswith("data:image/jpeg;base64,"))
        self.assertGreater(parts[1]["fps"], 0)
        self.assertNotIn("secret", str(payload))

    def test_text_only_model_is_not_called(self):
        config = AIConfig("project", "dashscope", "secret", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus")
        with patch("coach.video_coach._send") as send:
            answer, status = analyze_exercise_video(sample_clip(), "camera.mp4", "深蹲", "", "", config)
        self.assertIsNone(answer)
        self.assertIn("Qwen3-VL", status)
        send.assert_not_called()
