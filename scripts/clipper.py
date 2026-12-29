#!/usr/bin/env python3
"""clipper.py - Snip: Find viral 25-58s vertical clip moments from a long video/podcast transcript.

Reuses `scripts/transcript_io.py` (zero-dependency SRT / VTT / Whisper JSON parser).
Optionally renders 9:16 vertical clips via ffmpeg when source video + ffmpeg exist.

Usage:
    python3 scripts/clipper.py podcast.srt --top 3
    python3 scripts/clipper.py podcast.json --top 3 --save-queue --sync
    python3 scripts/clipper.py podcast.srt --video podcast.mp4 --render-top 1 --out exports/clips
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import brain as brain_mod  # noqa: E402
from transcript_io import load_cues  # noqa: E402

CLIP_QUEUE_PATH = ROOT / "data" / "clip_queue.json"

HOOK_WORDS = re.compile(
    r"\b(secret|mistake|truth|stop|never|problem|catch|reality|why|how|money|salary|debt|"
    r"startup|ai|agent|crore|lakh|rupee|free|zero|band|galti|sach|asli|bill|double|triple|"
    r"fail|hack|rule|actually|honestly|shocking)\b",
    re.I,
)
NUM_RE = re.compile(r"(?:[₹$€]\s?\d[\d,.]*|\d[\d,.]*(?:%|x|×|cr|lakh|k|m|b)?)", re.I)


def fmt_ts(sec: float) -> str:
    m, s = divmod(max(0, int(round(sec))), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def score_window(text: str, dur: float) -> tuple[float, list[str]]:
    words = text.split()
    if len(words) < 25:
        return 0.0, []
    reasons = []
    score = 0.0

    # Ideal spoken pace ~2.2-3.0 words/sec
    wps = len(words) / max(1.0, dur)
    if 2.0 <= wps <= 3.3:
        score += 22
        reasons.append(f"tight pace ({wps:.1f} wps)")
    else:
        score += 8

    # Numbers & proof figures
    nums = NUM_RE.findall(text)
    if nums:
        pts = min(28, len(nums) * 10)
        score += pts
        reasons.append(f"numbers ({', '.join(list(dict.fromkeys(nums))[:3])})")

    # Hook & tension vocabulary
    hooks = HOOK_WORDS.findall(text)
    if hooks:
        pts = min(28, len(set(h.lower() for h in hooks)) * 7)
        score += pts
        reasons.append("high-tension words")

    # Opening question or contrast
    first_sent = text.split(".")[0][:120]
    if "?" in first_sent or re.search(r"\b(but|par|except|actually|wrong|never|stop)\b", first_sent, re.I):
        score += 18
        reasons.append("strong hook opener")

    # Ideal clip duration 30-52s
    if 28 <= dur <= 52:
        score += 10
    return round(min(99.0, score), 1), reasons


def find_clips(cues: list[tuple[float, float, str]], min_dur: float, max_dur: float, top_n: int) -> list[dict]:
    candidates = []
    n = len(cues)
    for i in range(n):
        start = cues[i][0]
        parts = []
        end = start
        for j in range(i, n):
            end = cues[j][1]
            parts.append(cues[j][2])
            dur = end - start
            if dur < min_dur:
                continue
            if dur > max_dur:
                break
            text = " ".join(parts)
            sc, reasons = score_window(text, dur)
            if sc > 0:
                hook_line = text[:110].rsplit(" ", 1)[0] + ("..." if len(text) > 110 else "")
                candidates.append({
                    "start": round(start, 2),
                    "end": round(end, 2),
                    "duration": round(dur, 1),
                    "range_label": f"{fmt_ts(start)}–{fmt_ts(end)}",
                    "score": sc,
                    "reasons": reasons,
                    "hook_preview": hook_line,
                    "transcript": text,
                })

    # Greedy non-overlapping top selection
    candidates.sort(key=lambda c: c["score"], reverse=True)
    picked = []
    for c in candidates:
        if any(not (c["end"] <= p["start"] or c["start"] >= p["end"]) for p in picked):
            continue
        picked.append(c)
        if len(picked) >= top_n:
            break
    return picked


def render_clip(video: Path, clip: dict, out_mp4: Path) -> None:
    if not shutil.which("ffmpeg"):
        print(f"Skipping render (ffmpeg not installed): {out_mp4}", file=sys.stderr)
        return
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{clip['start']:.2f}", "-t", f"{clip['duration']:.2f}",
        "-i", str(video),
        "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    print(f"Rendered clip: {out_mp4}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Snip: Podcast/long-video clip finder")
    ap.add_argument("transcript", help="Path to .srt, .vtt, or Whisper .json transcript")
    ap.add_argument("--min-dur", type=float, default=25.0)
    ap.add_argument("--max-dur", type=float, default=58.0)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--save-queue", action="store_true")
    ap.add_argument("--sync", action="store_true")
    ap.add_argument("--video", help="Optional source video to render 9:16 clips")
    ap.add_argument("--render-top", type=int, default=0)
    ap.add_argument("--out", default="exports/clips")
    args = ap.parse_args()

    cues = load_cues(args.transcript)
    if not cues:
        sys.exit(f"No transcript cues parsed from {args.transcript}")
    clips = find_clips(cues, args.min_dur, args.max_dur, args.top)

    if args.save_queue:
        q = brain_mod.load_json(CLIP_QUEUE_PATH)
        src_name = Path(args.transcript).name
        for idx, c in enumerate(clips, 1):
            q.setdefault("clips", []).insert(0, {
                "id": f"clip_{Path(args.transcript).stem}_{idx}",
                "source": src_name,
                "status": "CANDIDATE",
                **{k: v for k, v in c.items() if k != "transcript"},
            })
        brain_mod.save_json(CLIP_QUEUE_PATH, q)
        if args.sync:
            brain_mod.sync_docs()

    if args.video and args.render_top > 0:
        for idx, c in enumerate(clips[: args.render_top], 1):
            render_clip(Path(args.video), c, Path(args.out) / f"clip_{idx:02d}_{int(c['start'])}s.mp4")

    print(json.dumps({"source": args.transcript, "total_cues": len(cues), "clips": clips}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
