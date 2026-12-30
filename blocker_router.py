"""Turn synthetic blockers into a read-only review packet."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path


FIELDS = {"description", "priority", "human_required", "ai_read_only", "next_step"}
PRIORITIES = {"P0", "P1", "P2", "P3"}
PAYLOADS = {
    "ai": "next_smallest_action",
    "human": "human_question",
    "waiting": "waiting_for",
    "external_dependency": "waiting_for",
}


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def normalize_text(value):
    return re.sub(r"\s+", " ", value).strip()


def validate(row):
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("expected exactly five input fields")
    priority = row["priority"]
    if not isinstance(priority, str) or priority not in PRIORITIES:
        raise ValueError("invalid priority")
    for name in ("human_required", "ai_read_only"):
        if type(row[name]) is not bool:
            raise ValueError("expected boolean flag")
    for name in ("description", "next_step"):
        text = row[name]
        if not isinstance(text, str) or not text.strip() or len(text) > 240:
            raise ValueError("expected short non-empty text")
    return {**row, "description": normalize_text(row["description"]),
            "next_step": normalize_text(row["next_step"])}


def infer_route(priority, human_required, ai_read_only, next_step):
    if priority == "P0" or human_required:
        return "human"
    if next_step.startswith(("等待", "待回填", "待提供", "待返回")):
        return "waiting"
    if ai_read_only:
        return "ai"
    return "external_dependency"


def compress_to_single_route(route, next_step):
    if route == "human":
        return "是否确认" + next_step.rstrip("。?？") + "？"
    return next_step


def candidate(row, number):
    route = infer_route(row["priority"], row["human_required"],
                        row["ai_read_only"], row["next_step"])
    return {
        "row": number,
        "status": "candidate",
        "priority": row["priority"],
        "description": row["description"],
        "route": route,
        PAYLOADS[route]: compress_to_single_route(route, row["next_step"]),
    }


def review_packet(rows):
    """Coalesce identical facts only. Keep conflicting instructions visible."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a non-empty list")
    seen = {}
    candidates = []
    duplicates = []
    for number, item in enumerate(rows, 1):
        row = validate(item)
        key = tuple(sorted(row.items()))
        if key in seen:
            duplicates.append({"row": number, "kept_row": seen[key]})
            continue
        seen[key] = number
        candidates.append(candidate(row, number))
    counts = Counter(item["route"] for item in candidates)
    return {
        "mode": "dry-run",
        "dispatch_authorized": False,
        "summary": {
            "candidate_count": len(candidates),
            "duplicate_count": len(duplicates),
            "routes": {route: counts[route] for route in PAYLOADS},
        },
        "candidates": candidates,
        "duplicates": duplicates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    packet = commands.add_parser("packet", help="preview synthetic blockers")
    packet.add_argument("--fixture", required=True, type=Path)
    path = parser.parse_args().fixture
    try:
        rows = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        result = review_packet(rows)
    except (ValueError, OSError, RecursionError):
        parser.exit(2, "Invalid or unreadable fixture. Check the five required fields.\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
