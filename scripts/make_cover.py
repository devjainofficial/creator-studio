#!/usr/bin/env python3
"""
Auto Cover / Thumbnail Extractor (scripts/make_cover.py)
Exports:
  1. 1080x1920 vertical cover frame (for YouTube Shorts & Instagram Reels)
  2. 1080x1350 center-cropped 4:5 preview (checks Instagram profile-grid crop safety!)
"""
import argparse
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", help="Input 1080x1920 MP4")
    ap.add_argument("--time", type=float, default=1.2, help="Timestamp in seconds for frame grab")
    ap.add_argument("--title", default="", help="Optional short overlay headline (2-5 words)")
    ap.add_argument("--out-dir", default=".")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_jpg = out_dir / "cover_raw.jpg"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{args.time:.2f}",
        "-i", args.video, "-frames:v", "1", "-q:v", "2", str(raw_jpg),
    ], check=True)

    im = Image.open(raw_jpg).convert("RGB").resize((1080, 1920), Image.Resampling.LANCZOS)
    if args.title.strip():
        draw = ImageDraw.Draw(im)
        font = load_font(92)
        text = args.title.strip().upper()
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=10)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x, y = (1080 - tw) // 2, 460 - th // 2  # Upper safe zone inside both 9:16 & 4:5 grid crop!
        draw.text((x, y), text, font=font, fill=(255, 255, 255), stroke_width=10, stroke_fill=(5, 5, 7))

    out_916 = out_dir / "cover_9x16.jpg"
    im.save(str(out_916), quality=92)

    # Instagram 4:5 grid center crop (1080x1350)
    top = (1920 - 1350) // 2
    out_45 = out_dir / "cover_grid_4x5.jpg"
    im.crop((0, top, 1080, top + 1350)).save(str(out_45), quality=92)
    raw_jpg.unlink(missing_ok=True)
    print(f"Saved: {out_916} & {out_45}")


if __name__ == "__main__":
    main()
