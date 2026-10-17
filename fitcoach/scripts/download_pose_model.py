"""由用户主动运行；应用本身不自动联网下载模型。"""
from pathlib import Path
from urllib.request import urlopen
import zipfile

URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
TARGET = Path(__file__).resolve().parents[1] / "models" / "pose_landmarker_lite.task"


def main():
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        print("模型已存在，未覆盖：", TARGET)
        return
    temporary = TARGET.with_suffix(".part")
    try:
        with urlopen(URL, timeout=90) as source, temporary.open("wb") as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)
        if not zipfile.is_zipfile(temporary):
            raise ValueError("下载结果不是有效的MediaPipe任务包，请检查网络或手动下载。")
        temporary.replace(TARGET)
        print("已保存：", TARGET)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
