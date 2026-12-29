#!/usr/bin/env python3
"""brain.py - Manage the single page Brain (`data/brain.json`) shared by all 6 agents.

Usage:
    python3 scripts/brain.py show
    python3 scripts/brain.py learn "Shorter 3-word punch hooks hold 3s better" --source ep001
    python3 scripts/brain.py reject ep002 "Too long in the middle beat"
    python3 scripts/brain.py add-rule "Always mention self-reported metrics" --owner Chief --severity warn
    python3 scripts/brain.py sync-docs
"""
import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DATA_DIR = ROOT / "docs" / "data"
BRAIN_PATH = DATA_DIR / "brain.json"
REGISTRY_PATH = ROOT / "references" / "registry.json"

SYNC_FILES = [
    "pipeline.json",
    "analytics_log.json",
    "brain.json",
    "autopilot.json",
    "carousels.json",
    "ping.json",
    "clip_queue.json",
    "research_radar.json",
]


def today_iso() -> str:
    return date.today().isoformat()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict) -> None:
    if isinstance(data, dict) and "updated_at" in data:
        data["updated_at"] = today_iso()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sync_docs() -> list[str]:
    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    copied = []
    for name in SYNC_FILES:
        src = DATA_DIR / name
        if src.exists():
            shutil.copy2(src, DOCS_DATA_DIR / name)
            copied.append(name)
    if REGISTRY_PATH.exists():
        shutil.copy2(REGISTRY_PATH, DOCS_DATA_DIR / "registry.json")
        copied.append("registry.json")
    return copied


def record_reject(ep_id: str, reason: str) -> dict:
    brain = load_json(BRAIN_PATH)
    entry = {
        "date": today_iso(),
        "episode_id": ep_id,
        "reason": reason.strip(),
    }
    brain.setdefault("rejects", []).insert(0, entry)
    brain["updated_at"] = today_iso()
    save_json(BRAIN_PATH, brain)
    return entry


def main() -> None:
    ap = argparse.ArgumentParser(description="Manage Creator Studio OS Brain")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("show", help="Print current Brain summary JSON")

    p_learn = sub.add_parser("learn", help="Add a lesson learned from performance or edits")
    p_learn.add_argument("note")
    p_learn.add_argument("--source", default="manual")

    p_rej = sub.add_parser("reject", help="Log a rejected draft reason into Brain memory")
    p_rej.add_argument("episode_id")
    p_rej.add_argument("reason")

    p_rule = sub.add_parser("add-rule", help="Add a QA rule for Chief/Snip")
    p_rule.add_argument("label")
    p_rule.add_argument("--owner", default="Chief")
    p_rule.add_argument("--severity", choices=["blocker", "warn"], default="warn")

    sub.add_parser("sync-docs", help="Copy data/*.json + registry.json into docs/data/")

    args = ap.parse_args()
    if args.cmd == "show":
        print(json.dumps(load_json(BRAIN_PATH), indent=2, ensure_ascii=False))
    elif args.cmd == "learn":
        brain = load_json(BRAIN_PATH)
        entry = {"date": today_iso(), "source": args.source, "note": args.note.strip()}
        brain.setdefault("learned", []).insert(0, entry)
        save_json(BRAIN_PATH, brain)
        print(json.dumps({"added": "learned", "entry": entry}, indent=2, ensure_ascii=False))
    elif args.cmd == "reject":
        entry = record_reject(args.episode_id, args.reason)
        print(json.dumps({"added": "rejects", "entry": entry}, indent=2, ensure_ascii=False))
    elif args.cmd == "add-rule":
        brain = load_json(BRAIN_PATH)
        slug = "".join(ch if ch.isalnum() else "_" for ch in args.label.lower()).strip("_")[:28]
        entry = {
            "id": f"rule_{slug}",
            "label": args.label.strip(),
            "owner": args.owner,
            "severity": args.severity,
        }
        brain.setdefault("rules", []).append(entry)
        save_json(BRAIN_PATH, brain)
        print(json.dumps({"added": "rules", "entry": entry}, indent=2, ensure_ascii=False))
    elif args.cmd == "sync-docs":
        copied = sync_docs()
        print(json.dumps({"synced_to": str(DOCS_DATA_DIR), "files": copied}, indent=2))


if __name__ == "__main__":
    main()
