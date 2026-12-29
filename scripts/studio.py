#!/usr/bin/env python3
"""studio.py - Unified CLI orchestrator for Creator Studio OS (Katran-style 6-agent hub).

Usage:
    python3 scripts/studio.py status
    python3 scripts/studio.py board
    python3 scripts/studio.py qa --write --sync
    python3 scripts/studio.py sync
    python3 scripts/studio.py ask "check autopilot status"
    python3 scripts/studio.py ask "run qa on ep002"
    python3 scripts/studio.py ask "test comment Bhai SETUP bhejo"
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import brain as brain_mod  # noqa: E402
import chief_qa  # noqa: E402
import ping_dm  # noqa: E402

DATA = ROOT / "data"


def print_status() -> None:
    pipe = brain_mod.load_json(DATA / "pipeline.json")
    auto = brain_mod.load_json(DATA / "autopilot.json")
    car = brain_mod.load_json(DATA / "carousels.json")
    ping = brain_mod.load_json(DATA / "ping.json")
    br = brain_mod.load_json(DATA / "brain.json")

    eps = pipe.get("episodes", [])
    needs = [e for e in eps if (e.get("approval") or {}).get("status", "pending") == "pending" and e.get("stage") in ("READY", "SCRIPTED", "IDEA")]
    print("=== Creator Studio OS Status ===")
    print(f"Episodes:    {len(eps)} ({len(needs)} awaiting review)")
    print(f"Carousels:   {len(car.get('carousels', []))}")
    print(f"Autopilot:   streak {auto['approval_streak']}/{auto['unlock_threshold']} · IG={'ON' if auto['instagram_autopilot_enabled'] else 'LOCKED/OFF'} · YT=MANUAL")
    print(f"Brain notes: {len(br.get('learned', []))} learned · {len(br.get('rejects', []))} rejects · {len(br.get('rules', []))} QA rules")
    print(f"Ping DMs:    {sum(1 for t in ping.get('triggers', []) if t.get('active'))} active trigger(s)")


def print_board() -> None:
    pipe = brain_mod.load_json(DATA / "pipeline.json")
    eps = pipe.get("episodes", [])
    buckets = {"Needs You": [], "Making": [], "Scheduled / Posted": []}
    for ep in eps:
        st = ep.get("stage", "IDEA")
        if st in ("SCHEDULED", "POSTED"):
            buckets["Scheduled / Posted"].append(ep)
        elif st in ("RECORDED", "EDITED", "MAKING"):
            buckets["Making"].append(ep)
        else:
            buckets["Needs You"].append(ep)
    for col, items in buckets.items():
        print(f"\n[{col} · {len(items)}]")
        if not items:
            print("  (empty)")
        for e in items:
            qa = f"{e['chief_qa']['score']}%" if e.get("chief_qa") else "QA pending"
            print(f"  - {e['id']} [{e.get('mode', 'talking-head')} · {e['stage']}] {e['title']} ({qa})")


def route_ask(query: str) -> None:
    q = query.lower().strip()
    if any(k in q for k in ("qa", "chief", "slop", "check")):
        m = re.search(r"\b(ep\d+)\b", q)
        res = chief_qa.run_qa(ep_id=m.group(1) if m else None, write=False, sync=False)
        for r in res:
            print(f"[{'PASS' if r['passed'] else 'BLOCKED'}] {r['id']} ({r['passed_checks']}/{r['total_checks']}, {r['score']}%)")
    elif any(k in q for k in ("autopilot", "pilot", "streak", "schedule")):
        auto = brain_mod.load_json(DATA / "autopilot.json")
        print(f"Pilot streak: {auto['approval_streak']}/{auto['unlock_threshold']} · IG autopilot={'ON' if auto['instagram_autopilot_enabled'] else 'OFF/LOCKED'} · YT=ALWAYS MANUAL")
        for s in auto.get("schedule_slots", []):
            print(f"  - {s['label']}: {s['cadence']} ({s['mode']}, ask_first={s['ask_first']})")
    elif any(k in q for k in ("comment", "ping", "dm")):
        ping = brain_mod.load_json(DATA / "ping.json")
        hit = ping_dm.match_comment(query, ping.get("triggers", []))
        print(json.dumps(hit or {"matched": False, "tip": "Try including SETUP, MEESHO, or GUIDE"}, indent=2, ensure_ascii=False))
    elif "board" in q:
        print_board()
    elif "brain" in q:
        br = brain_mod.load_json(DATA / "brain.json")
        print(json.dumps({"niche": br["page"]["niche"], "learned": br["learned"], "rejects": br["rejects"]}, indent=2, ensure_ascii=False))
    elif "sync" in q:
        print(json.dumps({"synced": brain_mod.sync_docs()}, indent=2))
    else:
        print_status()
        print("\nTry: 'run qa on ep002', 'board', 'autopilot status', 'brain', 'test comment SETUP', 'sync'")


def main() -> None:
    ap = argparse.ArgumentParser(description="Creator Studio OS unified CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("board")
    p_qa = sub.add_parser("qa")
    p_qa.add_argument("--ep")
    p_qa.add_argument("--write", action="store_true")
    p_qa.add_argument("--sync", action="store_true")
    sub.add_parser("sync")
    p_ask = sub.add_parser("ask")
    p_ask.add_argument("query")
    args = ap.parse_args()

    if args.cmd == "status":
        print_status()
    elif args.cmd == "board":
        print_board()
    elif args.cmd == "qa":
        res = chief_qa.run_qa(ep_id=args.ep, write=args.write, sync=args.sync)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "sync":
        print(json.dumps({"synced": brain_mod.sync_docs()}, indent=2))
    elif args.cmd == "ask":
        route_ask(args.query)


if __name__ == "__main__":
    main()
