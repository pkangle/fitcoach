"""可替换的检索层：外置JSON，中文关键词检索，不冒充全文向量库。"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_sources(path=None):
    path = Path(path) if path else ROOT / "knowledge" / "sources.json"
    docs = json.loads(path.read_text(encoding="utf-8"))
    ids = set()
    for d in docs:
        for key in ("id", "title", "publisher", "url", "summary", "population", "limits", "tags", "reviewed_at"):
            if key not in d:
                raise ValueError(f"知识库条目缺少 {key}")
        if d["id"] in ids or not d["url"].startswith("https://"):
            raise ValueError("知识库ID重复或来源链接不是HTTPS")
        ids.add(d["id"])
    return [d for d in docs if d.get("approved") is True]


def retrieve(query, goal=None, limit=4):
    query = query.lower()
    scored = []
    for d in load_sources():
        score = sum(3 for tag in d["tags"] if tag.lower() in query)
        if goal and goal in d["tags"]:
            score += 2
        if score:
            scored.append((score, d))
    scored.sort(key=lambda item: (-item[0], item[1]["id"]))
    return [d for _, d in scored[:limit]]


def validate_citations(text, docs):
    """校验来源ID；真实性仍需人工审阅，不能靠ID检查证明。"""
    cited = set(re.findall(r"\[([A-Z][A-Z0-9-]+)\]", text))
    allowed = {d["id"] for d in docs}
    return bool(cited) and cited <= allowed and "http" not in text.lower()
