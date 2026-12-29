#!/usr/bin/env python3
"""
Option B — Official YouTube Data API v3 Shorts Uploader (scripts/publish_youtube.py)
Requires env vars (never commit or paste in chat!):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN

Safety default: uploads as privacyStatus='private' unless explicitly passed --privacy public|unlisted.
Supports --dry-run to validate package JSON without touching the network.
"""
import argparse
import json
import os
import sys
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
    ap.add_argument("video", help="Path to 1080x1920 MP4")
    ap.add_argument("package_json", help="Path to post_package.json")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], default=None)
    ap.add_argument("--publish-at", default=None, help="Optional RFC 3339 UTC schedule time (requires privacy=private)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    load_env(Path(".env"))
    video = Path(args.video)
    pkg = json.loads(Path(args.package_json).read_text(encoding="utf-8"))
    yt = pkg["youtube"]
    privacy = args.privacy or yt.get("privacy_status", "private")

    title = yt["title"].strip()
    if len(title) > 100:
        sys.exit(f"Title exceeds 100 chars ({len(title)}): {title}")
    desc = yt["description"].strip()
    if "#shorts" not in (title + " " + desc).lower():
        desc = desc + "\n\n#Shorts"

    body = {
        "snippet": {
            "title": title,
            "description": desc,
            "tags": yt.get("tags", []),
            "categoryId": str(yt.get("category_id", "28")),
        },
        "status": {
            "privacyStatus": "private" if args.publish_at else privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    if args.publish_at:
        body["status"]["publishAt"] = args.publish_at

    if args.dry_run:
        print("DRY RUN OK — YouTube upload payload:")
        print(json.dumps({"video": str(video), "exists": video.exists(), "body": body}, indent=2))
        return

    if not video.exists():
        sys.exit(f"Missing video file: {video}")
    for key in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"):
        if not os.environ.get(key):
            sys.exit(f"Missing env var {key}. Configure OAuth credentials in .env or secret store first.")

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    media = MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"Uploading... {int(status.progress() * 100)}%", flush=True)

    vid_id = resp["id"]
    print(f"UPLOADED: https://youtube.com/shorts/{vid_id} (privacy={body['status']['privacyStatus']})")


if __name__ == "__main__":
    main()
