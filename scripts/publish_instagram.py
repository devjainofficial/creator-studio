#!/usr/bin/env python3
"""
Option B — Official Meta Instagram Graph API Reels Publisher (scripts/publish_instagram.py)
Requires env vars (never commit or paste in chat!):
  IG_USER_ID, IG_ACCESS_TOKEN, optional IG_GRAPH_VERSION (default v22.0)

Important Meta requirement:
  --video-url MUST be a publicly reachable HTTPS MP4 URL (Meta servers pull the video).
  Private Google Drive links do NOT work directly — use Cloudflare R2, GCS signed URL, or S3.
Supports --dry-run to validate caption & payload without making network calls.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path


def load_env(env_path: Path):
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("package_json", help="Path to post_package.json")
    ap.add_argument("--video-url", required=True, help="Public HTTPS URL of the 1080x1920 MP4")
    ap.add_argument("--cover-url", default="", help="Optional public HTTPS URL of cover image")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    load_env(Path(".env"))
    pkg = json.loads(Path(args.package_json).read_text(encoding="utf-8"))
    ig = pkg["instagram"]
    hashtags = " ".join(ig.get("hashtags", []))
    caption = (ig["caption"].strip() + (f"\n\n{hashtags}" if hashtags else "")).strip()
    if len(caption) > 2200:
        sys.exit(f"Caption exceeds Instagram 2200-char limit ({len(caption)}).")

    ver = os.environ.get("IG_GRAPH_VERSION", "v22.0")
    params = {
        "media_type": "REELS",
        "video_url": args.video_url,
        "caption": caption,
        "share_to_feed": "true" if ig.get("share_to_feed", True) else "false",
    }
    if args.cover_url:
        params["cover_url"] = args.cover_url

    if args.dry_run:
        print("DRY RUN OK — Instagram Reels container payload:")
        print(json.dumps({"graph_version": ver, "params": params}, indent=2))
        return

    uid = os.environ.get("IG_USER_ID")
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not uid or not token:
        sys.exit("Missing IG_USER_ID or IG_ACCESS_TOKEN. Configure them in .env or secret store first.")

    import requests
    base = f"https://graph.facebook.com/{ver}"
    # Step 1: Create Reels media container
    r = requests.post(f"{base}/{uid}/media", data={**params, "access_token": token}, timeout=60)
    r.raise_for_status()
    creation_id = r.json()["id"]
    print(f"Created IG container: {creation_id} — polling processing status...", flush=True)

    # Step 2: Poll until FINISHED
    for attempt in range(30):
        st = requests.get(f"{base}/{creation_id}", params={"fields": "status_code,status", "access_token": token}, timeout=30)
        st.raise_for_status()
        info = st.json()
        code = info.get("status_code")
        print(f"  [{attempt+1}/30] status={code}", flush=True)
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram processing failed: {info}")
        time.sleep(6)
    else:
        sys.exit("Timed out waiting for Instagram container processing.")

    # Step 3: Publish container
    pub = requests.post(f"{base}/{uid}/media_publish", data={"creation_id": creation_id, "access_token": token}, timeout=60)
    pub.raise_for_status()
    media_id = pub.json()["id"]
    print(f"PUBLISHED TO INSTAGRAM REELS! Media ID: {media_id}")


if __name__ == "__main__":
    main()
