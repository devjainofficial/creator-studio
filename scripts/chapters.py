#!/usr/bin/env python3
"""chapters.py - draft YouTube chapters from a timestamped transcript and enforce YT rules.

Adapted from Jakeschincariol/youtube-agent-skill (MIT License).
Enhancement: Roman-script Hinglish stopwords so drafted titles pick real tech/business nouns.

YouTube rules enforced:
  1. First chapter starts at 0:00
  2. At least 3 chapters
  3. Each chapter is >= 10 seconds long

Usage:
    python3 scripts/chapters.py transcript.srt --target 7
    python3 scripts/chapters.py whisper.json --target 8 --json
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transcript_io import load_cues  # noqa: E402

STOP = set((
    # English
    "the a an of for to in on and or is are was were be been with this that it as at by from "
    "you your i my we our they them he she but so if then than there here what which who how "
    "when where why not no yes do does did just really very like about into over out up down "
    "can could will would should have has had get got make made go going went one two that's "
    "don't going mean right okay yeah actually basically literally "
    # Hinglish (Roman)
    "aur lekin par phir abhi yahan wahan hum aap tum mera meri mere apna apni karna kiya "
    "hota hoti hote raha rahi rahe wala wali wale bahut zyada thoda bilkul sirf jaise agar "
    "iska uska unko inhe nahi kyun kaise matlab dekho bhai yaar toh hain mein"
).split())


def keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z']{4,}", text.lower()) if w not in STOP}


def mmss(t: float) -> str:
    sec = int(t)
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def main() -> None:
    ap = argparse.ArgumentParser(description="Draft YouTube chapters from SRT/VTT/Whisper JSON and validate rules.")
    ap.add_argument("transcript", help="Path to .srt, .vtt, or Whisper .json transcript")
    ap.add_argument("--target", type=int, default=7, help="Target chapter count (default: 7)")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    p = Path(args.transcript)
    if not p.exists():
        print(f"file not found: {p}", file=sys.stderr)
        sys.exit(1)

    cues = load_cues(p)
    if len(cues) < 6:
        print("too few cues to draft chapters (need at least 6)", file=sys.stderr)
        sys.exit(1)

    dur = cues[-1][1]
    cand = []
    for i in range(1, len(cues)):
        gap = cues[i][0] - cues[i - 1][1]
        before = " ".join(c[2] for c in cues[max(0, i - 12):i])
        after = " ".join(c[2] for c in cues[i:i + 12])
        kb, ka = keywords(before), keywords(after)
        shift = 1.0 - (len(kb & ka) / len(kb | ka)) if (kb | ka) else 0.0
        cand.append((gap * 1.6 + shift * 3.2, cues[i][0]))
    cand.sort(reverse=True)

    picked, min_len = [0.0], 10.0
    for _, t in cand:
        if len(picked) >= args.target:
            break
        if all(abs(t - x) >= min_len for x in picked) and (dur - t) >= min_len:
            picked.append(t)
    picked.sort()

    chapters = []
    for idx, t in enumerate(picked):
        end = picked[idx + 1] if idx + 1 < len(picked) else dur
        text = " ".join(c[2] for c in cues if c[0] >= t and c[1] <= end)
        kw = sorted(keywords(text), key=lambda w: -text.lower().count(w))
        title = " ".join(w.capitalize() for w in kw[:3]) or "Section"
        chapters.append({
            "start": round(t, 2),
            "label": mmss(t),
            "draft_title": title,
            "seconds": round(end - t, 2),
        })

    ok = len(chapters) >= 3 and chapters[0]["start"] == 0 and all(c["seconds"] >= min_len for c in chapters)
    if args.as_json:
        print(json.dumps({"valid": ok, "chapters": chapters}, indent=2, ensure_ascii=False))
        return

    print()
    for c in chapters:
        print(f"  {c['label']} {c['draft_title']}")
    suffix = "" if ok else "  -- INVALID: YouTube needs 3+, 0:00 start, and >=10s each"
    print(f"\n  {len(chapters)} chapters{suffix}")
    print("  Retitle every line before pasting. These are topic words, not final titles.\n")


if __name__ == "__main__":
    main()
