#!/usr/bin/env python3
"""retention.py - read a YouTube Studio audience-retention CSV and find where viewers leave.

Adapted from Jakeschincariol/youtube-agent-skill (MIT License).
Reports three distinct leaks:
  HOOK LEAK  what you lost in the first 30 seconds (or first 10% without --duration)
  CLIFFS     steep single drops (optionally mapped to spoken cues via --transcript)
  SLIDE      steady bleed rate across the middle

Usage:
    python3 scripts/retention.py retention.csv
    python3 scripts/retention.py retention.csv --duration 600 --transcript transcript.srt
    python3 scripts/retention.py retention.csv --json
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transcript_io import load_cues  # noqa: E402


def load_csv(path: Path) -> list[tuple[float, float]]:
    rows = []
    with path.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
        for r in csv.reader(fh):
            vals = []
            for cell in r:
                cleaned = cell.strip().replace("%", "").replace(",", "")
                try:
                    vals.append(float(cleaned))
                except ValueError:
                    pass
            if len(vals) >= 2:
                rows.append((vals[0], vals[1]))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Diagnose Hook Leak, Cliffs, and Slide from YouTube Studio retention CSV.")
    ap.add_argument("csv_file", help="Exported Audience Retention CSV from YouTube Studio")
    ap.add_argument("--transcript", help="Optional .srt / .vtt / Whisper .json to quote what was said at each cliff")
    ap.add_argument("--duration", type=float, help="Video duration in seconds (recommended when CSV x-axis is %%)")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"file not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    rows = load_csv(csv_path)
    if len(rows) < 8:
        print("could not read at least 8 numeric data points from that csv", file=sys.stderr)
        sys.exit(1)

    xs = [r[0] for r in rows]
    ys = [r[1] for r in rows]
    pct_axis = max(xs) <= 100.5
    dur = args.duration

    def at(x: float) -> float:
        return (x / 100.0 * dur) if (pct_axis and dur) else x

    start = ys[0] if ys[0] else 100.0
    cutoff = 30.0 if not pct_axis else ((30.0 / dur * 100.0) if dur else 10.0)
    hook_end = min((y for x, y in rows if x <= cutoff), default=start)
    hook_leak = start - hook_end

    drops = []
    for i in range(1, len(rows)):
        d = ys[i - 1] - ys[i]
        span = (xs[i] - xs[i - 1]) or 1.0
        drops.append((d / span, xs[i - 1], xs[i], d))
    drops.sort(reverse=True)

    cliffs = [
        {
            "from": round(a1, 2),
            "to": round(b1, 2),
            "lost": round(d, 2),
            "at_seconds": round(at(a1), 1) if (not pct_axis or dur) else None,
        }
        for _, a1, b1, d in drops[:5]
        if d > 0.8
    ]

    mid = [rate for rate, x0, _, _ in drops if x0 > cutoff]
    slide = (sum(mid) / len(mid)) if mid else 0.0

    said: dict[str, str] = {}
    if args.transcript and Path(args.transcript).exists():
        cues = load_cues(args.transcript)
        for c in cliffs:
            if c["at_seconds"] is None:
                continue
            t = c["at_seconds"]
            near = [q[2] for q in cues if q[0] <= t + 4 and q[1] >= t - 4]
            said[str(c["from"])] = " ".join(near)[:140]

    out = {
        "points": len(rows),
        "start": round(start, 2),
        "hook_leak": round(hook_leak, 2),
        "end": round(ys[-1], 2),
        "cliffs": cliffs,
        "slide_per_unit": round(slide, 3),
        "said": said,
    }
    if args.as_json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return

    print(f"\n  {csv_path}   {len(rows)} points   {ys[0]:.1f}% -> {ys[-1]:.1f}%\n")
    verdict = "healthy" if hook_leak < 25 else "leaking" if hook_leak < 40 else "severe"
    print(f"  HOOK LEAK   {hook_leak:.1f}% lost in opening   [{verdict}]")
    print("              under 25% is healthy; tighten the first 15s before anything else.\n")
    print("  CLIFFS      steepest drops")
    for c in cliffs:
        where = f"{c['at_seconds']:.0f}s" if c["at_seconds"] is not None else f"{c['from']}"
        quote = f'   "{said[str(c["from"])]}"' if str(c["from"]) in said and said[str(c["from"])] else ""
        print(f"    -{c['lost']:5.1f}%  at {where:>8}{quote}")
    if not cliffs:
        print("    none steeper than 0.8% - loss is mostly flat slide")
    print(f"\n  SLIDE       {slide:.3f}% per axis unit across the middle")
    print("              flat slide = pacing issue; cut filler beats instead of rewriting.\n")


if __name__ == "__main__":
    main()
