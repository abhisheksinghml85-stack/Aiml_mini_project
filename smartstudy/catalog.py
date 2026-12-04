"""Load and validate the editable subject catalogues before saving them to SQLite."""

from __future__ import annotations

import json
import re
from pathlib import Path

from smartstudy.topic_model import DEFAULT_TOPIC_MODEL, rank_topics

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SUBJECT_ORDER = ("DBMS", "OS", "CN", "ML")
SEARCH_WORD = re.compile(r"[^\W_]+")


def load_catalog(directory: Path = DATA_DIR) -> list[dict]:
    catalogs = []
    all_ids: set[str] = set()
    for path in sorted(directory.glob("*.json")):
        catalog = json.loads(path.read_text(encoding="utf-8"))
        if "subject" not in catalog or "topics" not in catalog:
            continue
        validate_catalog(catalog)
        for topic in catalog["topics"]:
            if topic["id"] in all_ids:
                raise ValueError(f"Duplicate topic ID across catalogues: {topic['id']}")
            all_ids.add(topic["id"])
        catalogs.append(catalog)
    if not catalogs:
        raise ValueError("No subject catalogues found in data/.")
    codes = [c["subject"]["code"] for c in catalogs]
    if len(codes) != len(set(codes)):
        raise ValueError("Subject codes must be unique.")
    return sorted(catalogs, key=lambda c: (SUBJECT_ORDER.index(c["subject"]["code"]) if c["subject"]["code"] in SUBJECT_ORDER else 99))


def validate_catalog(catalog: dict) -> None:
    subject = catalog["subject"]
    code = subject["code"]
    if not code or not subject.get("name"):
        raise ValueError("A subject needs a code and a name.")
    topics = catalog["topics"]
    required = {"id", "subject", "name", "unit", "aliases", "difficulty", "full_minutes", "prerequisites", "summary", "key_points", "example", "remember", "check_question", "check_answer"}
    ids = [t.get("id") for t in topics]
    if not topics or len(ids) != len(set(ids)):
        raise ValueError(f"{code}: topic IDs must be nonempty and unique.")
    by_id = {t["id"]: t for t in topics}
    for topic in topics:
        missing = required - topic.keys()
        if missing:
            raise ValueError(f"{topic.get('id')}: missing {sorted(missing)}")
        if topic["subject"] != code:
            raise ValueError("A topic cannot belong to a different subject.")
        if isinstance(topic["difficulty"], bool) or topic["difficulty"] not in range(1, 6):
            raise ValueError("Difficulty must be 1–5.")
        if type(topic["full_minutes"]) is not int or topic["full_minutes"] < 1:
            raise ValueError("Study duration must be a positive integer.")
        if not isinstance(topic["aliases"], list) or not isinstance(topic["prerequisites"], list):
            raise ValueError("Aliases and prerequisites must be lists.")
        if not isinstance(topic["key_points"], list) or len(topic["key_points"]) < 3:
            raise ValueError("Every topic needs substantive built-in notes.")
        for field in ("name", "summary", "example", "remember", "check_question", "check_answer"):
            if not isinstance(topic[field], str) or not topic[field].strip():
                raise ValueError(f"{topic['id']}: empty {field}")
        for dependency in topic["prerequisites"]:
            if dependency not in by_id:
                raise ValueError(f"{topic['id']}: missing prerequisite {dependency}")
    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(topic_id: str) -> None:
        if topic_id in visiting:
            raise ValueError(f"Prerequisite cycle at {topic_id}")
        if topic_id in visited:
            return
        visiting.add(topic_id)
        for dependency in by_id[topic_id]["prerequisites"]:
            visit(dependency)
        visiting.remove(topic_id)
        visited.add(topic_id)

    for topic_id in by_id:
        visit(topic_id)


def search_topics(
    topics: list[dict], query: str = "", unit: str = "All units", *, model: str = DEFAULT_TOPIC_MODEL,
) -> list[dict]:
    """Match names, aliases and units first, then try trained relevance ranking."""
    candidates = topics if unit == "All units" else [topic for topic in topics if topic["unit"] == unit]
    words = SEARCH_WORD.findall(query.casefold())
    if not words:
        return list(candidates) if not query.strip() else []
    phrase = " ".join(words)
    compact = "".join(words)
    found = []
    for topic in candidates:
        names = [" ".join(SEARCH_WORD.findall(name.casefold())) for name in [topic["name"], *topic["aliases"]]]
        tokens = " ".join([*names, topic["unit"].casefold()]).split()
        if phrase in names:
            rank = 0
        elif any(name.startswith(phrase) or name.replace(" ", "").startswith(compact) for name in names):
            rank = 1
        elif all(any(token.startswith(word) for token in tokens) for word in words):
            rank = 2
        elif all(any(word in token for token in tokens) for word in words):
            rank = 3
        else:
            continue
        found.append((rank, topic))
    if found:
        return [topic for _, topic in sorted(found, key=lambda match: match[0])]
    return rank_topics(topics, query, unit, model)


def related_topics(topics: list[dict], target: dict, selected_ids: set[str]) -> list[dict]:
    """Prioritize foundations, then direct applications and topics in the same unit."""
    prerequisites = target.get("prerequisites", [])
    target_id = target["id"]
    candidates = [topic for topic in topics if topic["id"] not in selected_ids and topic["id"] != target_id]
    positions = {key: index for index, key in enumerate(prerequisites)}
    foundations = sorted(
        (topic for topic in candidates if topic["id"] in positions),
        key=lambda topic: positions[topic["id"]],
    )
    applications = [topic for topic in candidates if target_id in topic.get("prerequisites", [])]
    included = {topic["id"] for topic in [*foundations, *applications]}
    same_unit = [topic for topic in candidates if topic["unit"] == target["unit"] and topic["id"] not in included]
    return foundations + applications + same_unit
