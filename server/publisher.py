"""Publisher wrapper (`server/publisher.py`): Official IG Graph API v21 & YouTube Data API v3."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from server import db

ROOT = Path(__file__).resolve().parent.parent


def integration_status() -> dict[str, bool]:
    return {
        "gemini": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "instagram_publish": bool(os.getenv("IG_USER_ID", "").strip() and os.getenv("IG_ACCESS_TOKEN", "").strip()),
        "instagram_webhook": bool(os.getenv("META_VERIFY_TOKEN", "").strip() and os.getenv("META_APP_SECRET", "").strip()),
        "youtube_publish": bool(
            os.getenv("YT_CLIENT_ID", "").strip()
            and os.getenv("YT_CLIENT_SECRET", "").strip()
            and os.getenv("YT_REFRESH_TOKEN", "").strip()
        ),
    }


def _build_post_package(ep: dict[str, Any]) -> dict[str, Any]:
    ig = ep.get("instagram") or {}
    yt = ep.get("youtube") or {}
    return {
        "instagram": {
            "caption": (ig.get("caption", "") + "\n\n" + " ".join(ig.get("hashtags", []))).strip(),
        },
        "youtube": {
            "title": yt.get("title", ep.get("title", ""))[:100],
            "description": yt.get("description", ""),
            "tags": yt.get("tags", []),
            "privacyStatus": "private",
        },
    }


def publish_episode(ep: dict[str, Any], platform: str, public_video_url: str | None = None, live: bool = False) -> dict[str, Any]:
    ep_id = ep["id"]
    status_flags = integration_status()
    pkg = _build_post_package(ep)

    if platform == "instagram":
        has_creds = status_flags["instagram_publish"]
        can_live = live and has_creds and bool(public_video_url)
        if not can_live:
            why = (
                "dry-run requested" if not live
                else ("missing IG_USER_ID / IG_ACCESS_TOKEN" if not has_creds else "missing public HTTPS --video-url")
            )
            detail = f"Dry-run IG Reels package prepared ({why})."
            db.log_publish(ep_id, "instagram", "dry_run", "dry_run", detail)
            return {"ok": True, "platform": "instagram", "mode": "dry_run", "detail": detail, "package": pkg["instagram"]}

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(pkg, tf, ensure_ascii=False)
            pkg_path = Path(tf.name)
        try:
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "publish_instagram.py"), str(pkg_path), "--video-url", str(public_video_url)],
                capture_output=True, text=True, check=False,
            )
            ok = proc.returncode == 0
            detail = (proc.stdout or proc.stderr).strip()[:500]
            db.log_publish(ep_id, "instagram", "published" if ok else "failed", "live", detail)
            return {"ok": ok, "platform": "instagram", "mode": "live", "detail": detail}
        finally:
            pkg_path.unlink(missing_ok=True)

    if platform == "youtube":
        has_creds = status_flags["youtube_publish"]
        video_path = ep.get("video_path")
        can_live = live and has_creds and bool(video_path and Path(video_path).exists())
        if not can_live:
            why = (
                "dry-run requested" if not live
                else ("missing YT OAuth env vars" if not has_creds else "render MP4 first before YT upload")
            )
            detail = f"Dry-run YT Shorts upload prepared (privacyStatus=private; {why})."
            db.log_publish(ep_id, "youtube", "dry_run", "dry_run", detail)
            return {"ok": True, "platform": "youtube", "mode": "dry_run", "detail": detail, "package": pkg["youtube"]}

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(pkg, tf, ensure_ascii=False)
            pkg_path = Path(tf.name)
        try:
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "publish_youtube.py"), str(video_path), str(pkg_path)],
                capture_output=True, text=True, check=False,
            )
            ok = proc.returncode == 0
            detail = (proc.stdout or proc.stderr).strip()[:500]
            db.log_publish(ep_id, "youtube", "published" if ok else "failed", "live", detail)
            return {"ok": ok, "platform": "youtube", "mode": "live", "detail": detail}
        finally:
            pkg_path.unlink(missing_ok=True)

    return {"ok": False, "platform": platform, "mode": "error", "detail": f"Unsupported platform: {platform}"}
