#!/usr/bin/env python3
"""chief_qa.py - Chief: automated QA gate & anti-slop auditor for Creator Studio OS.

Checks each episode in `data/pipeline.json` against `prompts/voice_profile.md`,
`data/brain.json`, `references/registry.json`, and YouTube/IG packaging rules
(reusing logic from `scripts/title.py`).

Usage:
    python3 scripts/chief_qa.py
    python3 scripts/chief_qa.py --ep ep002 --write --sync
    python3 scripts/chief_qa.py --json
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import brain as brain_mod  # noqa: E402
import title as title_mod  # noqa: E402

PIPELINE_PATH = ROOT / "data" / "pipeline.json"
VOICE_PATH = ROOT / "prompts" / "voice_profile.md"
REGISTRY_PATH = ROOT / "references" / "registry.json"

DEFAULT_BANNED = [
    "delve", "unlock", "unleash", "elevate", "game-changer", "revolutionize",
    "leverage", "harness", "seamlessly", "cutting-edge", "empower", "tapestry",
    "realm", "landscape", "pivotal", "transformative", "skyrocket", "supercharge",
    "effortless", "synergy",
]
BANNED_OPENERS = [
    "hey guys", "welcome back", "in today's fast-paced world",
    "have you ever wondered", "did you know that", "let's dive in",
    "aaj ki is video mein hum dekhenge",
]
NUM_RE = re.compile(r"(?:[₹$€]\s?\d[\d,.]*|\d[\d,.]*(?:%|x|×|cr|l|lakh|k|m|b|s|d)?)", re.I)


def load_banned_words() -> list[str]:
    if not VOICE_PATH.exists():
        return DEFAULT_BANNED
    txt = VOICE_PATH.read_text(encoding="utf-8")
    m = re.search(r"\*\*Buzzwords:\*\*\s*(.+)", txt)
    if not m:
        return DEFAULT_BANNED
    words = re.findall(r"`([^`]+)`", m.group(1))
    return [w.lower() for w in words] or DEFAULT_BANNED


def audit_episode(ep: dict, banned_words: list[str], valid_refs: set[str]) -> dict:
    checks = []
    script_lines = ep.get("script") or []
    spoken_all = " ".join(ln.get("line", "") for ln in script_lines)
    ig_cap = (ep.get("instagram") or {}).get("caption", "")
    ig_tags = (ep.get("instagram") or {}).get("hashtags") or []
    yt = ep.get("youtube") or {}
    yt_title = yt.get("title", "")
    yt_desc = yt.get("description", "")

    # 1. Hook timing
    first_t = (script_lines[0].get("t", "") if script_lines else "").strip()
    hook_ok = False
    if first_t:
        nums = re.findall(r"\d+(?:\.\d+)?", first_t)
        hook_ok = bool(nums) and float(nums[0]) == 0.0
    first_line = (script_lines[0].get("line", "") if script_lines else "").lower()
    opener_hit = [o for o in BANNED_OPENERS if o in first_line]
    checks.append({
        "id": "hook_fast",
        "label": "Hook lands at 0s (zero throat-clearing)",
        "severity": "blocker",
        "status": "pass" if (hook_ok and not opener_hit and script_lines) else "fail",
        "detail": (
            f"First beat '{first_t}' clean" if (hook_ok and not opener_hit and script_lines)
            else f"Issue: opener={opener_hit or 'missing 0s beat'}"
        ),
    })

    # 2. Zero AI-slop buzzwords
    corpus = f"{spoken_all}\n{ig_cap}\n{yt_title}\n{yt_desc}".lower()
    hits = [w for w in banned_words if re.search(rf"\b{re.escape(w)}\b", corpus)]
    checks.append({
        "id": "zero_slop",
        "label": "Zero banned AI-slop buzzwords",
        "severity": "blocker",
        "status": "pass" if not hits else "fail",
        "detail": "Clean Hinglish voice" if not hits else f"Found: {', '.join(hits)}",
    })

    # 3. Mute readability / beat word length
    long_beats = [ln.get("t", "?") for ln in script_lines if len(ln.get("line", "").split()) > 24]
    checks.append({
        "id": "mute_captions",
        "label": "Captions readable on mute (<=24 words/beat)",
        "severity": "warn",
        "status": "pass" if not long_beats else "warn",
        "detail": f"{len(script_lines)} beats concise" if not long_beats else f"Trim beat(s): {', '.join(long_beats)}",
    })

    # 4. Concrete number / figure
    found_nums = NUM_RE.findall(spoken_all + " " + yt_title)
    checks.append({
        "id": "concrete_number",
        "label": "Carries concrete number, date, or ₹/$ figure",
        "severity": "warn",
        "status": "pass" if found_nums else "warn",
        "detail": f"Figures: {', '.join(list(dict.fromkeys(x.strip() for x in found_nums))[:4])}" if found_nums else "No concrete figure detected",
    })

    # 5. Source credits for news / external sources
    is_news = "news" in (ep.get("pillar") or "").lower() or bool(ep.get("sources"))
    has_credit = bool(ep.get("credits")) or bool(ep.get("sources"))
    checks.append({
        "id": "source_credit",
        "label": "Source saved & credited (news/external footage)",
        "severity": "blocker",
        "status": "pass" if (not is_news or has_credit) else "fail",
        "detail": f"{len(ep.get('credits') or ep.get('sources') or [])} source(s) saved" if has_credit else "Original footage (no external source needed)",
    })

    # 6. IG hashtags rule (3-5)
    n_tags = len(ig_tags)
    checks.append({
        "id": "ig_hashtags",
        "label": "IG caption uses 3-5 niche hashtags",
        "severity": "warn",
        "status": "pass" if 3 <= n_tags <= 5 else "warn",
        "detail": f"{n_tags} hashtag(s)",
    })

    # 7. YouTube title length (reuse title.py)
    yt_check = title_mod.check(yt_title) if yt_title else {"length": 0, "issues": [["missing", "no title"]]}
    yt_len = yt_check.get("length", len(yt_title))
    checks.append({
        "id": "yt_title_len",
        "label": "YouTube Shorts title <= 70 chars",
        "severity": "warn",
        "status": "pass" if 0 < yt_len <= 70 else "warn",
        "detail": f"{yt_len} chars" + (" (<=60 desktop ideal)" if 0 < yt_len <= 60 else ""),
    })

    # 8. Valid reference template
    ref_id = ep.get("reference", "")
    ref_ok = ref_id in valid_refs
    checks.append({
        "id": "valid_ref",
        "label": "Style reference exists in registry.json",
        "severity": "blocker",
        "status": "pass" if ref_ok else "fail",
        "detail": ref_id if ref_ok else f"Unknown ref: {ref_id}",
    })

    blockers_failed = [c for c in checks if c["severity"] == "blocker" and c["status"] == "fail"]
    passed_count = sum(1 for c in checks if c["status"] == "pass")
    score = round(passed_count / len(checks) * 100)
    return {
        "passed": len(blockers_failed) == 0,
        "score": score,
        "passed_checks": passed_count,
        "total_checks": len(checks),
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "checks": checks,
    }


def run_qa(ep_id: str | None = None, write: bool = False, sync: bool = False) -> list[dict]:
    pipe = json.loads(PIPELINE_PATH.read_text(encoding="utf-8"))
    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    valid_refs = {r["id"] for r in reg.get("references", [])}
    banned = load_banned_words()

    results = []
    for ep in pipe.get("episodes", []):
        if ep_id and ep.get("id") != ep_id:
            continue
        qa = audit_episode(ep, banned, valid_refs)
        ep["chief_qa"] = qa
        results.append({"id": ep["id"], "title": ep["title"], **qa})

    if write:
        PIPELINE_PATH.write_text(json.dumps(pipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if sync:
        brain_mod.sync_docs()
    return results


def main() -> None:
    ap = argparse.ArgumentParser(description="Chief QA auditor for Creator Studio OS")
    ap.add_argument("--ep", help="Audit a single episode ID")
    ap.add_argument("--write", action="store_true", help="Write chief_qa results back into data/pipeline.json")
    ap.add_argument("--sync", action="store_true", help="Sync data/*.json into docs/data/")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    res = run_qa(ep_id=args.ep, write=args.write, sync=args.sync)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return
    if not res:
        sys.exit(f"No matching episode found for --ep {args.ep}")
    for r in res:
        badge = "PASS" if r["passed"] else "BLOCKED"
        print(f"\n[{badge}] {r['id'].upper()} — {r['title']} ({r['passed_checks']}/{r['total_checks']}, {r['score']}%)")
        for c in r["checks"]:
            icon = "OK" if c["status"] == "pass" else ("!!" if c["status"] == "fail" else "~ ")
            print(f"  [{icon}] {c['label']} — {c['detail']}")


if __name__ == "__main__":
    main()
