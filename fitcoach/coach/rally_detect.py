"""视频回合切分：只统计画面运动强度，用来找“可能是一次回合”的时间段。

不做球体识别、不做落点判断，也不判分；结果只是给人工标注用的候选片段。
"""
from math import isfinite

SAMPLE_FPS = 4
WIDTH = 320
MAX_SECONDS = 900


def _percentile(values, ratio):
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(ratio * (len(ordered) - 1)))))
    return ordered[index]


def segment_rallies(series, min_rally=0.8, min_gap=1.2, sensitivity=2.5):
    """把 (时间, 运动强度) 序列切成候选回合。

    基线取 20 分位（球台周围大部分时间只是走动和捡球），阈值 = 基线 × 系数，
    这样同一段视频里运动帧占到一半也不会把阈值抬到天上。
    """
    if not series:
        return []
    scores = [score for _, score in series if isfinite(score)]
    if not scores:
        return []
    baseline = _percentile(scores, 0.2)
    threshold = max(1.5, sensitivity * max(baseline, 0.0))
    step = (series[-1][0] - series[0][0]) / max(1, len(series) - 1) or 0.25

    segments = []
    start = last = None
    for moment, score in series:
        if score >= threshold:
            if start is None:
                start = moment
            last = moment
        elif start is not None:
            segments.append((start, last))
            start = last = None
    if start is not None:
        segments.append((start, last))

    merged = []
    for begin, finish in segments:
        if merged and begin - merged[-1][1] < min_gap:
            merged[-1] = (merged[-1][0], finish)
        else:
            merged.append((begin, finish))

    rallies = []
    for begin, finish in merged:
        end = max(finish, begin + step)
        if end - begin < min_rally:
            continue
        rallies.append({"start": round(begin, 2), "end": round(end, 2), "duration": round(end - begin, 2)})
    return rallies


def motion_series(path, sample_fps=SAMPLE_FPS, width=WIDTH, max_seconds=MAX_SECONDS, progress=None):
    """抽取画面运动强度序列；24 fps 的视频按 4 fps 采样，降低解码与计算量。"""
    import cv2

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError("无法打开这个视频文件，请换一个 mp4 或 mov。")
    try:
        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        if not isfinite(fps) or fps <= 0:
            fps = 25.0
        step = max(1, int(round(fps / sample_fps)))
        limit = int(max_seconds * fps) if max_seconds else None
        series, previous, index = [], None, 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if index % step:
                index += 1
                continue
            if limit is not None and index > limit:
                break
            height = max(1, int(frame.shape[0] * width / frame.shape[1]))
            gray = cv2.cvtColor(cv2.resize(frame, (width, height)), cv2.COLOR_BGR2GRAY)
            if previous is not None:
                diff = cv2.absdiff(gray, previous)
                series.append((index / fps, float(diff.mean())))
            previous = gray
            index += 1
            if progress and index % (step * 50) == 0 and limit:
                progress(min(1.0, index / limit))
        return series
    finally:
        capture.release()


def find_rallies(path, **kwargs):
    progress = kwargs.pop("progress", None)
    series = motion_series(path, progress=progress, **kwargs)
    return {"series": series, "rallies": segment_rallies(series)}
