#!/usr/bin/env python3
"""auto_edit.py - Snip: Plan & run Talking-Head Auto-Edit and Faceless B-Roll Reels.

Bridges Creator Studio OS episodes (`data/pipeline.json`) with:
  - Talking-head raw takes (`01_RAW_INBOX` / local MP4) + `raw-video-animator` templates
  - Faceless B-Roll reels (script beats + `fetch_broll.py` live captures & Pexels clips)
  - Optional `ffmpeg` silence-trim / loudness normalization (-14 LUFS, 1080x1920, 30fps)

Usage:
    python3 scripts/auto_edit.py plan ep001 --input raw.mp4
    python3 scripts/auto_edit.py plan ep003 --mode faceless --write-manifest exports/ep003_manifest.json
    python3 scripts/auto_edit.py silence-cut raw.mp4 --out exports/cut.mp4 --dry-run
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPELINE_PATH = ROOT / "data" / "pipeline.json"
REGISTRY_PATH = ROOT / "references" / "registry.json"
CLIP_QUEUE_PATH = ROOT / "data" / "clip_queue.json"


def load_episode(ep_id: str) -> dict:
    pipe = json.loads(PIPELINE_PATH.read_text(encoding="utf-8"))
    for ep in pipe.get("episodes", []):
        if ep["id"] == ep_id:
            return ep
    sys.exit(f"Episode '{ep_id}' not found in data/pipeline.json")


def build_plan(ep: dict, mode_override: str | None, input_path: str | None) -> dict:
    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    ref_map = {r["id"]: r for r in reg.get("references", [])}
    ref_id = ep.get("reference", reg.get("default_reference"))
    ref = ref_map.get(ref_id, {})
    mode = mode_override or ep.get("mode", "talking-head")
    sources = ep.get("sources") or []

    steps = []
    if mode == "talking-head":
        steps = [
            {"step": 1, "tool": "drive_sync.py check", "action": f"Pull raw take ({input_path or '01_RAW_INBOX'}) without overwriting source"},
            {"step": 2, "tool": "ffmpeg + faster-whisper", "action": "Conform VFR->CFR 30fps SDR, -16 LUFS voice, cut dead air (10ms RMS) & retakes w/ 30ms fades"},
        ]
        if sources:
            steps.append({
                "step": 3,
                "tool": "fetch_broll.py capture-page",
                "action": f"Capture live scrolling proof clip of {sources[0].get('url')} + contact-sheet QA",
            })
        steps.extend([
            {"step": len(steps) + 1, "tool": ref.get("files", {}).get("template", "reference_template.py"), "action": f"Render Playwright 1080x1920 frames -> ffmpeg stdin (libx264, yuv420p, -14 LUFS, +faststart)"},
            {"step": len(steps) + 2, "tool": "make_cover.py + contact-sheet", "action": "Export 9:16 + 4:5 cover & visually QA 6-panel contact sheet before Pilot approval"},
        ])
    else:
        steps = [
            {"step": 1, "tool": "fetch_broll.py capture-page", "action": f"Capture live HD proof clips for {len(sources) or 1} source URL(s) + stamp Source badges"},
            {"step": 2, "tool": "fetch_broll.py download-pexels", "action": "Fetch royalty-free vertical/16:9 B-roll clips & verify via fetch_broll.py contact-sheet"},
            {"step": 3, "tool": "TTS / voiceover", "action": "Attach clean Hinglish voiceover track normalized to -16 LUFS (zero robotic pacing)"},
            {"step": 4, "tool": ref.get("files", {}).get("template", "reference_template.py"), "action": "Composite split-screen captions, stat cards & motion graphics at 1080x1920 30fps"},
            {"step": 5, "tool": "chief_qa.py + pilot.py", "action": "Verify facts, credits & contact sheet, then queue in Drafts for approval"},
        ]

    return {
        "episode_id": ep["id"],
        "title": ep["title"],
        "mode": mode,
        "reference": ref_id,
        "resolution": "1080x1920",
        "fps": 30,
        "audio_target_lufs": -14,
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "input_file": input_path,
        "beats": ep.get("script", []),
        "sources": sources,
        "steps": steps,
    }


def silence_cut(inp: Path, out: Path, noise_db: int, min_dur: float, dry_run: bool) -> None:
    cmd = [
        "ffmpeg", "-y", "-i", str(inp),
        "-af", f"silenceremove=start_periods=1:start_threshold={noise_db}dB:stop_periods=-1:stop_duration={min_dur}:stop_threshold={noise_db}dB,loudnorm=I=-14:TP=-1.5:LRA=11",
        "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", str(out),
    ]
    if dry_run or not shutil.which("ffmpeg"):
        reason = "dry-run" if dry_run else "ffmpeg not installed (run bash setup.sh)"
        print(json.dumps({"executed": False, "reason": reason, "command": " ".join(cmd)}, indent=2))
        return
    if not inp.exists():
        sys.exit(f"Input video not found: {inp}")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    print(json.dumps({"executed": True, "out": str(out), "size_kb": round(out.stat().st_size / 1024, 1)}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser(description="Snip: Talking-head & faceless auto-edit planner/runner")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan", help="Generate execution manifest for an episode")
    p_plan.add_argument("episode_id")
    p_plan.add_argument("--mode", choices=["talking-head", "faceless"])
    p_plan.add_argument("--input")
    p_plan.add_argument("--write-manifest")

    p_cut = sub.add_parser("silence-cut", help="Fast ffmpeg silence-trim + 9:16 conform + -14 LUFS")
    p_cut.add_argument("input")
    p_cut.add_argument("--out", required=True)
    p_cut.add_argument("--noise-db", type=int, default=-35)
    p_cut.add_argument("--min-dur", type=float, default=0.35)
    p_cut.add_argument("--dry-run", action="store_true")

    args = ap.parse_args()
    if args.cmd == "plan":
        ep = load_episode(args.episode_id)
        plan = build_plan(ep, args.mode, args.input)
        if args.write_manifest:
            mp = Path(args.write_manifest)
            mp.parent.mkdir(parents=True, exist_ok=True)
            mp.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    elif args.cmd == "silence-cut":
        silence_cut(Path(args.input), Path(args.out), args.noise_db, args.min_dur, args.dry_run)


if __name__ == "__main__":
    main()
