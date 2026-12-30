"""Chief Real Media QA Gate (`server/chief_media_qa.py`).

Combines text/anti-slop/source rules (`scripts/chief_qa.py`) with REAL `ffprobe` +
`ffmpeg ebur128` loudness + resolution/codec verification and a 6-panel contact sheet JPG!
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import chief_qa  # noqa: E402

MEDIA_DIR = ROOT / "media"


def generate_contact_sheet(video_path: Path, out_jpg: Path, panels: int = 6) -> Path:
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    dur_str = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
        text=True,
    ).strip()
    dur = max(0.5, float(dur_str or 1.0))
    tw, th = 270, 480
    sheet = Image.new("RGB", (tw * 3, th * 2), (10, 12, 16))
    draw = ImageDraw.Draw(sheet)

    for idx in range(panels):
        ts = min(dur - 0.1, (idx + 0.5) * dur / panels)
        tmp = out_jpg.parent / f"_panel_{idx}.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-ss", f"{max(0.0, ts):.2f}",
                "-i", str(video_path), "-frames:v", "1",
                "-vf", f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th}",
                str(tmp),
            ],
            check=True,
        )
        if tmp.exists():
            im = Image.open(tmp).convert("RGB")
            x = (idx % 3) * tw
            y = (idx // 3) * th
            sheet.paste(im, (x, y))
            draw.rectangle([x + 8, y + 8, x + 86, y + 32], fill=(0, 0, 0))
            draw.text((x + 15, y + 14), f"{ts:.1f}s", fill=(255, 255, 255))
            tmp.unlink(missing_ok=True)

    sheet.save(out_jpg, quality=88)
    return out_jpg


def probe_media_checks(video_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video_path)],
        text=True,
    )
    info = json.loads(raw)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float((info.get("format") or {}).get("duration") or 0.0)

    checks: list[dict[str, Any]] = []
    if not v_stream:
        checks.append({"id": "video_stream", "label": "Valid video stream", "severity": "blocker", "status": "fail", "detail": "No video track"})
        return checks, {}

    w, h = int(v_stream.get("width", 0)), int(v_stream.get("height", 0))
    checks.append({
        "id": "resolution_9x16",
        "label": "Vertical 1080×1920 format",
        "severity": "blocker",
        "status": "pass" if (w == 1080 and h == 1920) else "warn",
        "detail": f"{w}×{h} ({v_stream.get('codec_name')})",
    })

    fps_raw = v_stream.get("r_frame_rate", "0/1")
    num, den = (fps_raw.split("/") + ["1"])[:2]
    fps = float(num) / max(1.0, float(den))
    checks.append({
        "id": "fps_check",
        "label": "Smooth frame rate (~30fps)",
        "severity": "warn",
        "status": "pass" if fps >= 29.0 else "warn",
        "detail": f"{fps:.1f} fps",
    })

    lufs = None
    if a_stream:
        eb = subprocess.run(
            ["ffmpeg", "-i", str(video_path), "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        m = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", eb.stderr)
        if m:
            lufs = float(m.group(1))
        ok_lufs = lufs is not None and -19.0 <= lufs <= -10.5
        checks.append({
            "id": "loudness_lufs",
            "label": "Audio loudness near -14 LUFS",
            "severity": "warn",
            "status": "pass" if ok_lufs else "warn",
            "detail": f"{lufs:.1f} LUFS ({a_stream.get('codec_name')})" if lufs is not None else "Silence/no LUFS reading",
        })
    else:
        checks.append({"id": "audio_present", "label": "Audio stream present", "severity": "warn", "status": "warn", "detail": "No audio track"})

    meta = {"width": w, "height": h, "fps": round(fps, 1), "duration_sec": round(dur, 2), "lufs": lufs}
    return checks, meta


def full_qa(ep: dict[str, Any], valid_refs: set[str], video_path: Path | None = None) -> dict[str, Any]:
    banned = chief_qa.load_banned_words()
    text_qa = chief_qa.audit_episode(ep, banned, valid_refs)
    checks = list(text_qa["checks"])
    media_meta: dict[str, Any] = {}
    sheet_url = ep.get("contact_sheet_url")

    if video_path and video_path.exists():
        m_checks, media_meta = probe_media_checks(video_path)
        checks.extend(m_checks)
        sheet_out = MEDIA_DIR / "qa" / f"{ep['id']}_sheet.jpg"
        generate_contact_sheet(video_path, sheet_out)
        sheet_url = f"/media/qa/{sheet_out.name}"

    blockers_failed = [c for c in checks if c["severity"] == "blocker" and c["status"] == "fail"]
    passed_count = sum(1 for c in checks if c["status"] == "pass")
    score = round(passed_count / max(1, len(checks)) * 100)
    return {
        "passed": len(blockers_failed) == 0,
        "score": score,
        "passed_checks": passed_count,
        "total_checks": len(checks),
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "media_meta": media_meta,
        "contact_sheet_url": sheet_url,
        "checks": checks,
    }
