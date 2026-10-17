"""核对策展媒体原站页面和播放器标记；不下载视频，不把HTTP200当作已播放。

运行：python scripts/check_media.py --output data/media_audit.json
本脚本只作人工维护辅助，正常启动不会联网运行。
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import argparse
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coach.exercises import CATALOG, SUPPORT_GUIDES


def probe(item):
    label, url = item
    result = {"label": label, "url": url, "checked_at": datetime.now().isoformat(timespec="seconds"),
              "playback": "not_tested", "meaning": "仅核对原站HTML，实际播放须浏览器人工检查"}
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=18) as response:
            raw = response.read(2_000_000)
            charset = response.headers.get_content_charset() or "utf-8"
            html = raw.decode(charset, errors="replace")
            result.update(status=response.status, final_url=response.url)
            titles = re.findall(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
            result["title"] = re.sub(r"\s+", " ", titles[0]).strip() if titles else None
            # Marker only. Never fetch/derive protected streams or call player internals.
            result["player_marker"] = bool(re.search(r"<video|<iframe|showVsbVideo|var\s+guid\s*=|data-video-id", html, re.I))
            result["page"] = "readable"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        result.update(page="unavailable_from_this_network", error=str(exc)[:240])
        if isinstance(exc, urllib.error.HTTPError):
            result["status"] = exc.code
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    pages = {}
    for e in [*CATALOG.values(), *SUPPORT_GUIDES.values()]:
        pages.setdefault(e["media_page"], []).append(e.get("name", e.get("title")))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(probe, [(" / ".join(names), url) for url, names in pages.items()]))
    document = {"scope": "Chinese primary media pages, not video downloads or playback test", "results": results}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    for result in results:
        print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
