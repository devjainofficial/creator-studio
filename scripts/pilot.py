#!/usr/bin/env python3
"""pilot.py - Pilot: Draft approval queue, 10-approval Autopilot safety gate & scheduler.

Rules (matching Katran safety model):
  - Every draft starts waiting for human approval.
  - Approving increments `approval_streak`. Rejecting logs the reason into Brain and resets streak to 0.
  - Instagram Autopilot is HARD-LOCKED until `approval_streak >= 10`.
  - YouTube uploads ALWAYS wait for human approval (`youtube_autopilot_allowed` stays false).

Usage:
    python3 scripts/pilot.py status
    python3 scripts/pilot.py approve ep001 --note "Looks sharp, ready for 19:30 slot"
    python3 scripts/pilot.py reject ep002 --reason "Middle beat drags slightly"
    python3 scripts/pilot.py autopilot on
    python3 scripts/pilot.py pause
    python3 scripts/pilot.py resume
    python3 scripts/pilot.py schedule ep001 2026-12-29T19:30:00+05:30
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import brain as brain_mod  # noqa: E402

PIPELINE_PATH = ROOT / "data" / "pipeline.json"
AUTO_PATH = ROOT / "data" / "autopilot.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state() -> tuple[dict, dict]:
    return brain_mod.load_json(PIPELINE_PATH), brain_mod.load_json(AUTO_PATH)


def save_state(pipe: dict, auto: dict, sync: bool = False) -> None:
    brain_mod.save_json(PIPELINE_PATH, pipe)
    brain_mod.save_json(AUTO_PATH, auto)
    if sync:
        brain_mod.sync_docs()


def find_ep(pipe: dict, ep_id: str) -> dict:
    for ep in pipe.get("episodes", []):
        if ep.get("id") == ep_id:
            return ep
    sys.exit(f"Episode '{ep_id}' not found in data/pipeline.json")


def main() -> None:
    ap = argparse.ArgumentParser(description="Pilot scheduler & 10-approval Autopilot gate")
    ap.add_argument("--sync", action="store_true", help="Mirror JSON updates to docs/data/")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")

    p_app = sub.add_parser("approve")
    p_app.add_argument("episode_id")
    p_app.add_argument("--note", default="Approved for publishing")

    p_rej = sub.add_parser("reject")
    p_rej.add_argument("episode_id")
    p_rej.add_argument("--reason", required=True)

    p_ap = sub.add_parser("autopilot")
    p_ap.add_argument("state", choices=["on", "off"])

    sub.add_parser("pause")
    sub.add_parser("resume")

    p_sch = sub.add_parser("schedule")
    p_sch.add_argument("episode_id")
    p_sch.add_argument("iso_time")

    args = ap.parse_args()
    pipe, auto = load_state()

    if args.cmd == "status":
        eps = pipe.get("episodes", [])
        pending = [e["id"] for e in eps if (e.get("approval") or {}).get("status", "pending") == "pending"]
        print(json.dumps({
            "approval_streak": auto["approval_streak"],
            "unlock_threshold": auto["unlock_threshold"],
            "unlocked": auto["approval_streak"] >= auto["unlock_threshold"],
            "instagram_autopilot_enabled": auto["instagram_autopilot_enabled"],
            "youtube_autopilot_allowed": False,
            "paused": auto["paused"],
            "pending_drafts": pending,
            "schedule_slots": auto["schedule_slots"],
        }, indent=2))
        return

    if args.cmd == "approve":
        ep = find_ep(pipe, args.episode_id)
        ep["approval"] = {"status": "approved", "note": args.note, "decided_at": now_iso()}
        if ep.get("stage") in ("READY", "EDITED"):
            ep["stage"] = "SCHEDULED"
        auto["approval_streak"] = int(auto.get("approval_streak", 0)) + 1
        auto.setdefault("approval_log", []).insert(0, {
            "at": now_iso(), "episode_id": ep["id"], "decision": "approved", "note": args.note,
        })
        save_state(pipe, auto, args.sync)
        print(f"Approved {ep['id']}. Streak: {auto['approval_streak']}/{auto['unlock_threshold']}")
        return

    if args.cmd == "reject":
        ep = find_ep(pipe, args.episode_id)
        ep["approval"] = {"status": "rejected", "note": args.reason, "decided_at": now_iso()}
        auto["approval_streak"] = 0
        auto["instagram_autopilot_enabled"] = False
        auto.setdefault("approval_log", []).insert(0, {
            "at": now_iso(), "episode_id": ep["id"], "decision": "rejected", "note": args.reason,
        })
        brain_mod.record_reject(ep["id"], args.reason)
        save_state(pipe, auto, args.sync)
        print(f"Rejected {ep['id']} (logged to Brain). Streak reset to 0/{auto['unlock_threshold']}.")
        return

    if args.cmd == "autopilot":
        if args.state == "on":
            streak = int(auto.get("approval_streak", 0))
            need = int(auto.get("unlock_threshold", 10))
            if streak < need:
                sys.exit(
                    f"LOCKED: Instagram Autopilot requires {need} consecutive approvals "
                    f"(current streak: {streak}/{need}). YouTube always requires manual approval."
                )
            auto["instagram_autopilot_enabled"] = True
            auto["paused"] = False
        else:
            auto["instagram_autopilot_enabled"] = False
        save_state(pipe, auto, args.sync)
        print(f"Instagram Autopilot: {'ON' if auto['instagram_autopilot_enabled'] else 'OFF'} (YouTube remains manual)")
        return

    if args.cmd in ("pause", "resume"):
        auto["paused"] = args.cmd == "pause"
        save_state(pipe, auto, args.sync)
        print(f"Pilot posting is now {'PAUSED' if auto['paused'] else 'ACTIVE'}.")
        return

    if args.cmd == "schedule":
        ep = find_ep(pipe, args.episode_id)
        ep["scheduled_for"] = args.iso_time
        save_state(pipe, auto, args.sync)
        print(f"Scheduled {ep['id']} for {args.iso_time}.")


if __name__ == "__main__":
    main()
