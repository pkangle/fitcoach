"""二维动作观测：不推断肌肉发力、关节负荷、球或杠铃轨迹。"""
import math
from pathlib import Path

ACTIONS = {"深蹲": (23, 25, 27), "卧推": (11, 13, 15), "篮球投篮": (11, 13, 15)}


def angle(a, b, c):
    u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
    length = math.hypot(*u) * math.hypot(*v)
    if length < 1e-8:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / length))))


class CycleCounter:
    """完整伸展→屈曲→伸展才计数；遮挡时重置，防止跨缺失片段计数。"""
    def __init__(self, low=100, high=155):
        self.low, self.high = low, high
        self.phase = "unknown"
        self.count = 0
        self.candidate = None
        self.since = 0

    def update(self, value, t):
        if value is None:
            self.phase, self.candidate = "unknown", None
            return self.count
        candidate = "extended" if value >= self.high else "flexed" if value <= self.low else None
        if candidate != self.candidate:
            self.candidate, self.since = candidate, t
        if candidate and t - self.since >= 0.15:
            if candidate == "extended":
                if self.phase == "flexed":
                    self.count += 1
                self.phase = "extended"
            elif self.phase == "extended":
                self.phase = "flexed"
        return self.count


def analyze_video(path, action, side, model_path, progress=None):
    if action not in ACTIONS or side not in ["左侧", "右侧"]:
        raise ValueError("动作或拍摄侧不受支持")
    if not Path(model_path).is_file():
        raise ValueError("未找到姿态模型。请按README准备models/pose_landmarker_lite.task。")
    try:
        import cv2
        import mediapipe as mp
        import numpy as np
    except ImportError as exc:
        raise ValueError("视频功能需要安装mediapipe、opencv-python和numpy。") from exc
    capture = cv2.VideoCapture(str(path))
    images, rows = [], []
    try:
        if not capture.isOpened():
            raise ValueError("无法打开视频，请转为H.264编码MP4后重试。")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not math.isfinite(fps) or not 1 <= fps <= 240:
            raise ValueError("无法读取可靠的帧率；请转换为固定帧率MP4。")
        if frames > 0 and frames / fps > 120:
            raise ValueError("请上传不超过120秒的视频。")
        stride = max(1, round(fps / 10))
        ids = tuple(x + (1 if side == "右侧" else 0) for x in ACTIONS[action])
        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=2, min_pose_detection_confidence=0.6, min_tracking_confidence=0.6,
        )
        counter = CycleCounter()
        filtered = None
        index, valid, multiple = 0, 0, 0
        with mp.tasks.vision.PoseLandmarker.create_from_options(options) as detector:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                t = index / fps
                index += 1
                if t > 120:
                    raise ValueError("视频超过120秒，请裁剪后重试。")
                if (index - 1) % stride:
                    continue
                h, w = frame.shape[:2]
                if max(h, w) > 1280:
                    scale = 1280 / max(h, w)
                    frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
                h, w = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)), round(t * 1000))
                value, points = None, []
                if len(result.pose_landmarks) > 1:
                    multiple += 1
                if len(result.pose_landmarks) == 1:
                    landmarks = result.pose_landmarks[0]
                    selected = [landmarks[j] for j in ids]
                    if all(p.visibility >= 0.65 and p.presence >= 0.65 and 0.01 < p.x < 0.99 and 0.01 < p.y < 0.99 for p in selected):
                        # 先转像素坐标，避免视频宽高比扭曲关节角度。
                        points = [(p.x * w, p.y * h) for p in selected]
                        value = angle(*points)
                if value is None:
                    filtered = None
                else:
                    valid += 1
                    filtered = value if filtered is None else 0.4 * value + 0.6 * filtered
                if action != "篮球投篮":
                    counter.update(filtered, t)
                rows.append({"秒": round(t, 2), "角度": round(filtered, 1) if filtered is not None else None,
                             "可用": value is not None})
                if len(images) < 8 and value is not None and (not images or t - images[-1]["time"] >= 2):
                    for a, b in zip(points, points[1:]):
                        cv2.line(rgb, tuple(map(int, a)), tuple(map(int, b)), (30, 220, 160), 4)
                    for point in points:
                        cv2.circle(rgb, tuple(map(int, point)), 7, (255, 200, 40), -1)
                    cv2.putText(rgb, f'{t:.1f}s  {filtered:.0f} deg', (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 180, 40), 2)
                    images.append({"time": t, "image": rgb})
                if progress and len(rows) % 20 == 0:
                    progress(min(0.99, index / max(frames, index + 1)))
        if not rows:
            raise ValueError("视频没有可解码帧。")
        coverage = valid / len(rows)
        values = [row["角度"] for row in rows if row["角度"] is not None]
        reliable = coverage >= 0.65 and len(values) >= 10
        report = {"action": action, "side": side, "status": "可作观察参考" if reliable else "无法可靠判断",
                  "coverage": round(coverage, 3), "duration": round(index / fps, 1),
                  "count": counter.count if reliable and action != "篮球投篮" else None,
                  "angle_range": [min(values), max(values)] if reliable else None,
                  "multi_person_frames": multiple, "rows": rows,
                  "notes": ["需单人固定侧面机位，关键关节完整可见；系统未自动验证机位是否标准侧面。",
                            "100°/155°仅是演示计次阈值，不是动作合格标准；计数为连续可见片段的估计。",
                            "二维角度受视角、遮挡、衣物影响；不能确认实际发力、受伤风险或动作整体合格。"]}
        if action == "卧推":
            report["notes"].append("卧推仅观察肩-肘-腕角度；不检测杠铃、握距、肩胛稳定或保护措施，不用于增加重量决策。")
        elif action == "篮球投篮":
            report["notes"].append("篮球仅观察选定侧手臂伸展；没有球/篮筐检测，不判断出手时刻、命中率、球路或投篮正确性。")
        else:
            report["notes"].append("深蹲仅观察髋-膝-踝投影角度；不凭膝角判定蹲深是否合适或膝盖是否安全。")
        if not reliable:
            report["notes"].append("可见帧不足，已停止输出计次和角度结论。请改善光线与拍摄位置。")
        if progress:
            progress(1.0)
        return report, images
    finally:
        capture.release()
