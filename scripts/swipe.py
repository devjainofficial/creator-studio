#!/usr/bin/env python3
"""swipe.py - rank collected YouTube videos by multiple over each channel's own median.

Adapted from Jakeschincariol/youtube-agent-skill (MIT License).
Enhancements: accepts normalized JSON arrays OR raw `yt-dlp --flat-playlist -J` dumps
(single or multiple files), filters by `--min`, and maps titles to `prompts/hooks.json`.

Usage:
    python3 scripts/swipe.py collected.json --min 2.0
    python3 scripts/swipe.py chan1.json chan2.json --min 1.8 --top 20 --json
"""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS_PATH = ROOT / "prompts" / "hooks.json"
FORMULAS = json.loads(HOOKS_PATH.read_text(encoding="utf-8"))["hooks"]


def classify(title: str) -> str:
    scored = []
    for f in FORMULAS:
        n = sum(1 for p in f["match"] if re.search(p, title, re.I))
        if n:
            scored.append((n, f["name"]))
    scored.sort(reverse=True)
    return scored[0][1] if scored else "Unclassified"


def load_rows(paths: list[str]) -> list[dict]:
    rows: list[dict] = []
    for raw_path in paths:
        p = Path(raw_path)
        if not p.exists():
            print(f"warning: file not found: {p}", file=sys.stderr)
            continue
        data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        if isinstance(data, list):
            rows.extend(data)
        elif isinstance(data, dict) and "entries" in data:
            # Raw `yt-dlp --flat-playlist -J` playlist/channel dump
            ch_name = data.get("channel") or data.get("uploader") or data.get("title") or p.stem
            for e in data.get("entries") or []:
                if not isinstance(e, dict) or not e.get("title"):
                    continue
                vid_id = e.get("id") or ""
                url = e.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
                if url and not url.startswith("http"):
                    url = f"https://www.youtube.com/watch?v={url}"
                rows.append({
                    "channel": e.get("channel") or e.get("uploader") or ch_name,
                    "title": e.get("title", ""),
                    "views": e.get("view_count") or e.get("views") or 0,
                    "url": url,
                    "duration": e.get("duration") or 0,
                })
        elif isinstance(data, dict) and "videos" in data:
            rows.extend(data["videos"])
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Rank YouTube outlier videos by own-channel median multiple.")
    ap.add_argument("files", nargs="+", help="Normalized JSON array file(s) or raw yt-dlp -J JSON dump(s)")
    ap.add_argument("--min", dest="min_mult", type=float, default=1.5, help="Minimum multiple vs channel median (default: 1.5)")
    ap.add_argument("--min-videos", type=int, default=4, help="Minimum videos per channel to compute median (default: 4)")
    ap.add_argument("--top", type=int, default=25, help="Max outliers to print in text mode (default: 25)")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    rows = load_rows(args.files)
    if not rows:
        print("no videos loaded from input file(s)", file=sys.stderr)
        sys.exit(1)

    by_ch: dict[str, list[dict]] = {}
    for r in rows:
        by_ch.setdefault(str(r.get("channel", "?")), []).append(r)

    out, thin = [], []
    for ch, vids in by_ch.items():
        if len(vids) < args.min_videos:
            thin.append((ch, len(vids)))
            continue
        views = [float(v.get("views", 0) or 0) for v in vids]
        med = statistics.median(views) if views else 0
        for v in vids:
            v_views = float(v.get("views", 0) or 0)
            mult = (v_views / med) if med else 0
            out.append({
                "channel": ch,
                "title": v.get("title", ""),
                "views": int(v_views),
                "median": int(med),
                "multiple": round(mult, 2),
                "formula": classify(v.get("title", "")),
                "duration": int(v.get("duration") or 0),
                "url": v.get("url", ""),
            })

    out = [r for r in out if r["multiple"] >= args.min_mult]
    out.sort(key=lambda r: (-r["multiple"], -r["views"]))

    if args.as_json:
        print(json.dumps({"outliers": out, "skipped_thin_channels": thin, "total_videos": len(rows)}, indent=2))
        return

    print(f"\n  {len(rows)} videos across {len(by_ch)} channels, outliers >= {args.min_mult:.2f}x\n")
    for r in out[: args.top]:
        print(f"    {r['multiple']:5.2f}x  {r['views']:>10,}  vs {r['median']:>9,} med   {r['channel'][:22]:<22} {r['title']}")
        print(f"            [{r['formula']}]  {r['url']}")
    if not out:
        print("    nothing cleared the threshold - collect more videos per channel or lower --min")
    if thin:
        print(f"\n  skipped {len(thin)} channel(s) with under {args.min_videos} videos: "
              + ", ".join(f"{c} ({n})" for c, n in thin[:8]))

    counts: dict[str, int] = {}
    for r in out:
        counts[r["formula"]] = counts.get(r["formula"], 0) + 1
    if counts:
        print("\n  formulas among the outliers")
        for f, n in sorted(counts.items(), key=lambda x: -x[1]):
            print(f"    {n:2d}x  {f}")
    print()


if __name__ == "__main__":
    main()
