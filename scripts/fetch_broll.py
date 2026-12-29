#!/usr/bin/env python3
"""
Dynamic Fresh B-Roll & Latest-News Visual Fetcher (scripts/fetch_broll.py)

Supports 3 modes for keeping Reels packed with REAL, UP-TO-DATE internet footage:
  1. capture-page: Opens any live URL (breaking news article, official launch blog, GitHub repo,
     docs page) in headless Chromium, scrolls smoothly, and pipes HD 30fps frames straight into
     ffmpeg MP4 — perfect for latest-news proof clips with zero copyright risk!
  2. download-pexels: Downloads royalty-free watermark-free Pexels stock video IDs, trims &
     conforms to 1080px-wide 30fps CFR yuv420p (-an), and updates a broll_sources.json manifest.
  3. contact-sheet: Builds a visual QA strip across all MP4s in a broll directory to catch
     watermarks, stray YouTube titles, or baked-in subtitles before rendering.

Examples:
  python3 scripts/fetch_broll.py capture-page https://github.com/SYSTRAN/faster-whisper \
      --out broll/live_whisper.mp4 --w 920 --h 560 --dur 3.5 --scroll 480
  python3 scripts/fetch_broll.py download-pexels 18419932 --out broll/neon.mp4 --start 1.5 --dur 4.0
  python3 scripts/fetch_broll.py contact-sheet broll/ --out /tmp/broll_qa.jpg
"""
import argparse
import json
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def capture_page(url: str, out_mp4: Path, w: int, h: int, dur: float, scroll_px: int, fps: int, wait_ms: int):
    from playwright.sync_api import sync_playwright

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    n_frames = max(1, int(round(dur * fps)))
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "-",
        "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-movflags", "+faststart", str(out_mp4),
    ], stdin=subprocess.PIPE)

    try:
        with sync_playwright() as p:
            b = p.chromium.launch(
                executable_path="/usr/bin/google-chrome",
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            ctx = b.new_context(
                viewport={"width": w, "height": h},
                device_scale_factor=1,
                user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            )
            pg = ctx.new_page()
            pg.goto(url, wait_until="domcontentloaded", timeout=30000)
            pg.wait_for_timeout(wait_ms)
            # Clean away common non-blocking cookie/signup banners softly without bypassing auth
            pg.evaluate("""() => {
              for (const el of document.querySelectorAll('[role="dialog"], .cookie-banner, #cookie-banner')) {
                const txt = (el.innerText || '').toLowerCase();
                if (txt.includes('cookie') || txt.includes('privacy')) el.remove();
              }
            }""")
            for fi in range(n_frames):
                u = fi / max(1, n_frames - 1)
                # Smooth easeInOut scroll
                ease = 3 * u * u - 2 * u * u * u
                y = int(round(scroll_px * ease))
                pg.evaluate(f"window.scrollTo(0, {y})")
                jpg = pg.screenshot(type="jpeg", quality=90, animations="disabled")
                ff.stdin.write(jpg)
            b.close()
    finally:
        ff.stdin.close()
        ff.wait()

    print(json.dumps({
        "mode": "capture-page",
        "url": url,
        "out": str(out_mp4),
        "size_kb": round(out_mp4.stat().st_size / 1024, 1),
        "frames": n_frames,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }))


def download_pexels(pexels_id: int, out_mp4: Path, start: float, dur: float, width: int, manifest: Path | None):
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_raw = out_mp4.with_suffix(".raw.mp4")
    dl_url = f"https://www.pexels.com/download/video/{pexels_id}/"
    req = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        ctype = resp.headers.get("Content-Type", "")
        if "video" not in ctype and "octet-stream" not in ctype:
            sys.exit(f"Unexpected Content-Type '{ctype}' from {dl_url} — refusing to bypass or parse non-video response.")
        tmp_raw.write_bytes(resp.read())

    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}",
        "-i", str(tmp_raw),
        "-vf", f"scale={width}:-2,fps=30,format=yuv420p",
        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "21",
        "-movflags", "+faststart", str(out_mp4),
    ], check=True)
    tmp_raw.unlink(missing_ok=True)

    entry = {
        "file": out_mp4.name,
        "pexels_id": pexels_id,
        "download_url": dl_url,
        "trim": {"start": start, "dur": dur},
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    if manifest:
        data = json.loads(manifest.read_text()) if manifest.exists() else {"clips": []}
        data.setdefault("clips", []).append(entry)
        manifest.write_text(json.dumps(data, indent=2))
    print(json.dumps({"mode": "download-pexels", **entry, "size_kb": round(out_mp4.stat().st_size / 1024, 1)}))


def make_contact_sheet(broll_dir: Path, out_jpg: Path):
    mp4s = sorted(p for p in broll_dir.glob("*.mp4") if not p.name.endswith(".raw.mp4"))
    if not mp4s:
        sys.exit(f"No .mp4 files in {broll_dir}")
    tw, th, pad = 320, 180, 8
    sheet = Image.new("RGB", (3 * tw + 4 * pad, len(mp4s) * (th + pad) + pad), (14, 15, 20))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", 15)
    except Exception:
        font = ImageFont.load_default()
    for r, fp in enumerate(mp4s):
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(fp)], text=True
        ).strip())
        for c, frac in enumerate((0.15, 0.5, 0.85)):
            tmp = Path(f"/tmp/fb_qa_{r}_{c}.jpg")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{dur * frac:.2f}",
                            "-i", str(fp), "-frames:v", "1", "-q:v", "4", str(tmp)], check=True)
            im = Image.open(tmp).convert("RGB")
            im.thumbnail((tw, th), Image.Resampling.LANCZOS)
            bg = Image.new("RGB", (tw, th), (24, 24, 30))
            bg.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
            sheet.paste(bg, (pad + c * (tw + pad), pad + r * (th + pad)))
            tmp.unlink(missing_ok=True)
        label = f"{fp.name[:24]} ({dur:.1f}s)"
        draw.rectangle([pad + 4, pad + r * (th + pad) + 4, pad + 265, pad + r * (th + pad) + 28], fill=(0, 0, 0))
        draw.text((pad + 10, pad + r * (th + pad) + 8), label, fill=(255, 224, 102), font=font)
    sheet.save(str(out_jpg), quality=88)
    print(f"Saved contact sheet: {out_jpg} ({len(mp4s)} clips)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_cp = sub.add_parser("capture-page")
    p_cp.add_argument("url")
    p_cp.add_argument("--out", required=True)
    p_cp.add_argument("--w", type=int, default=1080)
    p_cp.add_argument("--h", type=int, default=608)
    p_cp.add_argument("--dur", type=float, default=3.5)
    p_cp.add_argument("--scroll", type=int, default=420)
    p_cp.add_argument("--fps", type=int, default=30)
    p_cp.add_argument("--wait-ms", type=int, default=1800)

    p_dl = sub.add_parser("download-pexels")
    p_dl.add_argument("pexels_id", type=int)
    p_dl.add_argument("--out", required=True)
    p_dl.add_argument("--start", type=float, default=1.0)
    p_dl.add_argument("--dur", type=float, default=4.0)
    p_dl.add_argument("--width", type=int, default=1080)
    p_dl.add_argument("--manifest", default=None)

    p_cs = sub.add_parser("contact-sheet")
    p_cs.add_argument("broll_dir")
    p_cs.add_argument("--out", required=True)

    args = ap.parse_args()
    if args.cmd == "capture-page":
        capture_page(args.url, Path(args.out), args.w, args.h, args.dur, args.scroll, args.fps, args.wait_ms)
    elif args.cmd == "download-pexels":
        download_pexels(args.pexels_id, Path(args.out), args.start, args.dur, args.width, Path(args.manifest) if args.manifest else None)
    elif args.cmd == "contact-sheet":
        make_contact_sheet(Path(args.broll_dir), Path(args.out))


if __name__ == "__main__":
    main()
