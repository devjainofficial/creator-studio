#!/usr/bin/env python3
"""
Google Drive Inbox <-> Master Style References <-> Outbox Sync Utility (drive_sync.py)
Includes automatic retry with exponential backoff for transient Drive API rate limits.

Commands:
  python3 drive_sync.py init
  python3 drive_sync.py check
  python3 drive_sync.py list-refs
  python3 drive_sync.py sync-refs
  python3 drive_sync.py upload-to <folder_key> <file1> [file2 ...]
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

STUDIO = Path("/home/antigravity/raw-video-studio")
REFS_DIR = STUDIO / "references"
CFG_PATH = STUDIO / "drive_config.json"
STATE_PATH = STUDIO / "processed_ids.json"
INBOX_LOCAL = STUDIO / "inbox"
INBOX_LOCAL.mkdir(parents=True, exist_ok=True)
VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".webm", ".m4v")


def gdrive_call(args: list, retries: int = 6) -> str:
    last_err = ""
    for attempt in range(retries):
        p = subprocess.run(["gdrive"] + args, capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout.strip()
        last_err = (p.stderr or p.stdout).strip()
        if any(k in last_err for k in ("rateLimitExceeded", "RATE_LIMIT_EXCEEDED", "403", "429", "503")):
            wait = 8 * (attempt + 1)
            print(f"  [Drive backoff {wait}s on retry {attempt+1}/{retries}]", flush=True)
            time.sleep(wait)
            continue
        raise RuntimeError(f"gdrive {' '.join(args)} failed: {last_err}")
    raise RuntimeError(f"gdrive {' '.join(args)} exhausted retries: {last_err}")


def find_or_mkdir(name: str, parent_id: str | None = None) -> dict:
    raw = gdrive_call(["readonly", "search", "--name-exact", name, "--type", "folder", "--json"])
    items = json.loads(raw) if raw else []
    if parent_id:
        items = [x for x in items if parent_id in x.get("parents", []) and not x.get("trashed")]
    else:
        items = [x for x in items if not x.get("trashed")]
    if items:
        fid = items[0]["id"]
    else:
        cmd = ["mutate", "mkdir", name]
        if parent_id:
            cmd += ["--parent", parent_id]
        gdrive_call(cmd)
        time.sleep(1.0)
        raw = gdrive_call(["readonly", "search", "--name-exact", name, "--type", "folder", "--json"])
        items = json.loads(raw) if raw else []
        if parent_id:
            items = [x for x in items if parent_id in x.get("parents", []) and not x.get("trashed")] or items
        fid = items[0]["id"]
    url = gdrive_call(["readonly", "url", fid])
    return {"id": fid, "name": name, "url": url}


def list_children(folder_id: str) -> dict[str, dict]:
    raw = gdrive_call(["readonly", "ls", folder_id, "--max", "100", "--json"])
    items = json.loads(raw) if raw else []
    return {it["name"]: it for it in items if not it.get("trashed")}


def upsert_file(local_path: Path, parent_id: str, existing: dict[str, dict] | None = None) -> str:
    if existing is None:
        existing = list_children(parent_id)
    if local_path.name in existing:
        fid = existing[local_path.name]["id"]
        out = gdrive_call(["mutate", "update", fid, str(local_path)])
        print(f"  Updated {local_path.name} ({fid})")
        return out
    out = gdrive_call(["mutate", "upload", str(local_path), "--parent", parent_id])
    print(f"  Uploaded {local_path.name}: {out}")
    time.sleep(0.5)
    return out


def cmd_init():
    root = find_or_mkdir("Antigravity Video Studio")
    cfg = {"root": root}
    for sub in ["01_RAW_INBOX", "02_EDITED_EXPORTS", "03_SCRIPTS_AND_BRIEFS", "04_BRAND_AND_BROLL", "05_STYLE_REFERENCES"]:
        cfg[sub] = find_or_mkdir(sub, root["id"])
        time.sleep(0.5)
    CFG_PATH.write_text(json.dumps(cfg, indent=2))
    print("Saved:", CFG_PATH)
    print(json.dumps(cfg, indent=2))
    return cfg


def load_cfg() -> dict:
    if not CFG_PATH.exists():
        return cmd_init()
    return json.loads(CFG_PATH.read_text())


def list_inbox_videos(cfg: dict) -> list:
    raw = gdrive_call(["readonly", "ls", cfg["01_RAW_INBOX"]["id"], "--max", "50", "--json"])
    items = json.loads(raw) if raw else []
    done = set(json.loads(STATE_PATH.read_text())) if STATE_PATH.exists() else set()
    return [it for it in items if it.get("name", "").lower().endswith(VIDEO_EXTS) and it["id"] not in done]


def cmd_list_refs():
    reg = json.loads((REFS_DIR / "registry.json").read_text())
    print(json.dumps(reg, indent=2))


def cmd_sync_refs():
    cfg = load_cfg()
    if "05_STYLE_REFERENCES" not in cfg:
        cfg["05_STYLE_REFERENCES"] = find_or_mkdir("05_STYLE_REFERENCES", cfg["root"]["id"])
        cfg.pop("05_BENCHMARK_SAMPLES", None)
        CFG_PATH.write_text(json.dumps(cfg, indent=2))
    ref_root_id = cfg["05_STYLE_REFERENCES"]["id"]
    print(f"Syncing {REFS_DIR} -> Drive 05_STYLE_REFERENCES ({ref_root_id})")
    root_existing = list_children(ref_root_id)
    for top in sorted(REFS_DIR.iterdir()):
        if top.is_file():
            upsert_file(top, ref_root_id, root_existing)
        elif top.is_dir():
            sub = find_or_mkdir(top.name, ref_root_id)
            sub_existing = list_children(sub["id"])
            for f in sorted(top.iterdir()):
                if f.is_file():
                    upsert_file(f, sub["id"], sub_existing)
    print("DONE syncing references:", cfg["05_STYLE_REFERENCES"]["url"])
    return cfg["05_STYLE_REFERENCES"]


def cmd_upload(folder_key: str, files: list[str]):
    cfg = load_cfg()
    fid = cfg[folder_key]["id"]
    for f in files:
        p = Path(f)
        if not p.exists():
            print("Missing:", p)
            continue
        out = gdrive_call(["mutate", "upload", str(p), "--parent", fid])
        print(f"Uploaded {p.name} -> {folder_key}: {out}")
        time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("check")
    sub.add_parser("list-refs")
    sub.add_parser("sync-refs")
    p_up = sub.add_parser("upload-to")
    p_up.add_argument("folder_key")
    p_up.add_argument("files", nargs="+")
    args = ap.parse_args()
    if args.cmd == "init":
        cmd_init()
    elif args.cmd == "check":
        cfg = load_cfg()
        vids = list_inbox_videos(cfg)
        print(json.dumps({"inbox_url": cfg["01_RAW_INBOX"]["url"], "new_videos": vids}, indent=2))
    elif args.cmd == "list-refs":
        cmd_list_refs()
    elif args.cmd == "sync-refs":
        cmd_sync_refs()
    elif args.cmd == "upload-to":
        cmd_upload(args.folder_key, args.files)


if __name__ == "__main__":
    main()
