#!/usr/bin/env python3
"""ping_dm.py - Ping: Auto-DM & comment-reply keyword matcher (Meta Graph API ready).

Reads trigger rules from `data/ping.json`, tests incoming comment text against active
keywords/aliases, rotates public reply variants (anti-spam), and prints dry-run Meta
Graph API payloads. Never stores or prints access tokens in git.

Usage:
    python3 scripts/ping_dm.py list
    python3 scripts/ping_dm.py test "Bhai SETUP bhejo"
    python3 scripts/ping_dm.py add-trigger PROMPTS "https://example.com" --dm "Here you go!"
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import brain as brain_mod  # noqa: E402

PING_PATH = ROOT / "data" / "ping.json"


def match_comment(comment_text: str, triggers: list[dict]) -> dict | None:
    low = comment_text.lower()
    for trig in triggers:
        if not trig.get("active", True):
            continue
        terms = [trig.get("keyword", "")] + list(trig.get("aliases") or [])
        for term in terms:
            t = term.strip().lower()
            if not t:
                continue
            if re.search(rf"\b{re.escape(t)}\b", low):
                replies = trig.get("public_replies") or ["Sent you a DM!"]
                chosen = random.choice(replies)
                return {
                    "matched": True,
                    "trigger_id": trig["id"],
                    "keyword": trig["keyword"],
                    "matched_term": t,
                    "public_reply_text": chosen,
                    "dm_message": trig.get("dm_message", ""),
                    "meta_api_dry_run": {
                        "comment_reply_endpoint": "POST https://graph.facebook.com/v21.0/{comment-id}/replies",
                        "comment_reply_body": {"message": chosen},
                        "private_reply_endpoint": "POST https://graph.facebook.com/v21.0/{ig-user-id}/messages",
                        "private_reply_body": {
                            "recipient": {"comment_id": "{comment-id}"},
                            "message": {"text": trig.get("dm_message", "")},
                        },
                    },
                }
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description="Ping: Auto-DM & comment reply matcher")
    ap.add_argument("--sync", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list")

    p_test = sub.add_parser("test")
    p_test.add_argument("comment")

    p_add = sub.add_parser("add-trigger")
    p_add.add_argument("keyword")
    p_add.add_argument("link")
    p_add.add_argument("--dm", required=True)
    p_add.add_argument("--reply", action="append", help="Public reply variant (repeatable)")
    p_add.add_argument("--alias", action="append", help="Optional alias keyword")

    args = ap.parse_args()
    data = brain_mod.load_json(PING_PATH)

    if args.cmd == "list":
        print(json.dumps(data.get("triggers", []), indent=2, ensure_ascii=False))
        return

    if args.cmd == "test":
        hit = match_comment(args.comment, data.get("triggers", []))
        if not hit:
            print(json.dumps({"matched": False, "comment": args.comment}, indent=2))
            return
        print(json.dumps(hit, indent=2, ensure_ascii=False))
        return

    if args.cmd == "add-trigger":
        kw = args.keyword.strip().upper()
        slug = re.sub(r"[^a-z0-9]+", "_", kw.lower()).strip("_")
        trig = {
            "id": f"trig_{slug}",
            "keyword": kw,
            "aliases": [a.lower() for a in (args.alias or [])],
            "episode_ref": None,
            "active": True,
            "public_replies": args.reply or [f"Bhej diya DM mein! Check karo 🚀", f"Sent — check your DMs for {kw}!"],
            "dm_message": args.dm.strip(),
            "link": args.link.strip(),
        }
        data.setdefault("triggers", []).append(trig)
        brain_mod.save_json(PING_PATH, data)
        if args.sync:
            brain_mod.sync_docs()
        print(json.dumps({"added": trig}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
