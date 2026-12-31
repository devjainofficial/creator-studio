#!/usr/bin/env python3
"""ref_compare.py — Measure how closely a Creator Studio render matches its reference frame-by-frame.

Adapted from kunguma-vishnu/reanimate `scripts/compare.py` (MIT License) with
optional Gaussian-blurred MAD (`--blur-mad`, inspired by NiazMorshed2007/reanimate)
for textured paper/grain/particle comparisons and `--min-ssim` QA gate support.

Both videos are sampled at matching times, fitted (`crop`, `stretch`, `pad`), and scored:
  MAD   mean absolute RGB difference (0 = identical, 255 = opposite)
  SSIM  structural similarity on greyscale (1.0 = identical, ~0 = unrelated)

Writes into OUTDIR:
  report.json   settings, summary metrics, per-frame MAD + SSIM
  curve.png     MAD & SSIM timeline
  sheet.jpg     evenly spaced triptychs: reference | render | difference heatmap
  worst/        worst frames as triptychs

Examples:
  python3 scripts/ref_compare.py ref.mp4 renders/v1.mp4 work/cmp_v1 --ref-start 1.2
  python3 scripts/ref_compare.py ref.mp4 renders/v1.mp4 work/cmp_v1 --blur-mad 2.0 --min-ssim 0.70
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def probe_vid(path: str) -> tuple[int, int, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration", "-of", "json", path],
        check=True, capture_output=True,
    ).stdout
    j = json.loads(out)
    return int(j["streams"][0]["width"]), int(j["streams"][0]["height"]), float(j["format"].get("duration") or 0)


def fit_filter(mode: str, W: int, H: int, crop: tuple[int, int, int, int] | None) -> str:
    f: list[str] = []
    if crop:
        cx, cy, cw, ch = crop
        f.append(f"crop={cw}:{ch}:{cx}:{cy}")
    if mode == "stretch":
        f.append(f"scale={W}:{H}:flags=area")
    elif mode == "pad":
        f.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=area")
        f.append(f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black")
    else:
        f.append(f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=area")
        f.append(f"crop={W}:{H}")
    f.append("setsar=1")
    return ",".join(f)


def read_frames(path: str, start: float, length: float, speed: float, fps: float, vf: str, W: int, H: int) -> np.ndarray:
    chain = f"setpts=(PTS-STARTPTS)/{speed},fps={fps},{vf}"
    cmd = [
        "ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-t", f"{length * speed:.4f}",
        "-i", path, "-vf", chain, "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw[:n * W * H * 3], np.uint8).reshape(n, H, W, 3)


def gaussian_kernel(sigma: float = 1.5, radius: int = 5) -> np.ndarray:
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    k = np.exp(-(x ** 2) / (2 * sigma ** 2))
    return k / k.sum()


def blur_valid(img: np.ndarray, k: np.ndarray) -> np.ndarray:
    r = len(k) // 2
    h, w = img.shape
    tmp = np.zeros((h, w - 2 * r), dtype=np.float64)
    for i, v in enumerate(k):
        tmp += v * img[:, i:i + w - 2 * r]
    out = np.zeros((h - 2 * r, w - 2 * r), dtype=np.float64)
    for i, v in enumerate(k):
        out += v * tmp[i:i + h - 2 * r, :]
    return out


def blur_rgb_same(rgb: np.ndarray, sigma: float) -> np.ndarray:
    radius = max(1, int(np.ceil(sigma * 2.5)))
    k = gaussian_kernel(sigma=sigma, radius=radius)
    pad_img = np.pad(rgb.astype(np.float64), ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    chans = [blur_valid(pad_img[..., c], k) for c in range(3)]
    return np.stack(chans, axis=2)


def ssim(a: np.ndarray, b: np.ndarray, k: np.ndarray) -> float:
    """Mean SSIM of two greyscale float images in 0-255 (Wang et al. 2004)."""
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_a, mu_b = blur_valid(a, k), blur_valid(b, k)
    saa = blur_valid(a * a, k) - mu_a ** 2
    sbb = blur_valid(b * b, k) - mu_b ** 2
    sab = blur_valid(a * b, k) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (saa + sbb + c2))
    return float(m.mean())


def grey(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float64) @ np.array([0.299, 0.587, 0.114])


def heatmap(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).mean(axis=2)
    v = np.clip(d / 64.0, 0, 1)
    out = np.zeros(a.shape, np.uint8)
    out[..., 0] = (v * 255).astype(np.uint8)
    out[..., 1] = (np.clip(v * 2 - 1, 0, 1) * 255).astype(np.uint8)
    out[..., 2] = (grey(a) * 0.25).astype(np.uint8)
    return out


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for f in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def triptych(ref: np.ndarray, ren: np.ndarray, label: str) -> Image.Image:
    h, w = ref.shape[:2]
    im = Image.new("RGB", (w * 3 + 16, h + 28), (10, 10, 10))
    for j, arr in enumerate((ref, ren, heatmap(ref, ren))):
        im.paste(Image.fromarray(arr), (j * (w + 8), 28))
    d = ImageDraw.Draw(im)
    d.text((4, 5), f"reference | render | difference    {label}", fill=(230, 230, 230), font=font(16))
    return im


def curve(rows: list[dict], path: str, width: int = 1400, height: int = 380) -> None:
    img = Image.new("RGB", (width, height), (18, 18, 20))
    d = ImageDraw.Draw(img)
    f = font(15)
    pl, pr, pt, pb = 56, 56, 26, 34
    pw, ph = width - pl - pr, height - pt - pb
    t_end = rows[-1]["t"] if rows[-1]["t"] > 0 else 1.0
    X = lambda t: pl + pw * t / t_end
    mad_top = max(8.0, max(r["mad"] for r in rows) * 1.1)
    for g in range(5):
        y = pt + ph * g / 4
        d.line([pl, y, pl + pw, y], fill=(40, 40, 45))
        d.text((6, y - 8), f"{mad_top * (1 - g / 4):.0f}", fill=(255, 150, 120), font=f)
        d.text((pl + pw + 6, y - 8), f"{1 - g / 4:.2f}", fill=(130, 200, 255), font=f)
    step = 0.5 if t_end <= 6 else (1 if t_end <= 20 else 5)
    t = 0.0
    while t <= t_end + 1e-6:
        d.text((X(t) - 10, pt + ph + 8), f"{t:g}s", fill=(160, 160, 160), font=f)
        t += step
    if len(rows) >= 2:
        d.line([(X(r["t"]), pt + ph * (1 - r["mad"] / mad_top)) for r in rows], fill=(255, 150, 120), width=2)
        d.line([(X(r["t"]), pt + ph * (1 - max(r["ssim"], 0))) for r in rows], fill=(130, 200, 255), width=2)
    d.text((pl, 4), "MAD (orange, left axis, lower is better)   SSIM (blue, right axis, higher is better)",
           fill=(210, 210, 210), font=f)
    img.save(path)


def parse_crop(s: str | None) -> tuple[int, int, int, int] | None:
    if not s:
        return None
    x, y, w, h = (int(v) for v in s.split(":"))
    return x, y, w, h


def main() -> None:
    ap = argparse.ArgumentParser(description="Compare a render against its reference: per-frame MAD + SSIM, curve, sheets & worst triptychs.")
    ap.add_argument("reference", help="the original video")
    ap.add_argument("render", help="your rebuild")
    ap.add_argument("outdir", help="folder for outputs (created)")
    ap.add_argument("--ref-start", type=float, default=0.0, help="reference time matching render 0 s (default 0)")
    ap.add_argument("--ref-end", type=float, default=None, help="reference time matching render end; overrides --speed")
    ap.add_argument("--speed", type=float, default=1.0, help="reference seconds per render second (default 1)")
    ap.add_argument("--render-start", type=float, default=0.0, help="skip this much of render (default 0)")
    ap.add_argument("--duration", type=float, default=None, help="seconds of render to compare (default: all)")
    ap.add_argument("--fps", type=float, default=10.0, help="samples per second (default 10)")
    ap.add_argument("--size", default=None, help="common WxH (default: render aspect at 360px wide)")
    ap.add_argument("--fit", choices=["crop", "stretch", "pad"], default="crop", help="how to fit both videos (default crop)")
    ap.add_argument("--crop-ref", default=None, help="pre-crop reference x:y:w:h")
    ap.add_argument("--crop-render", default=None, help="pre-crop render x:y:w:h")
    ap.add_argument("--blur-mad", type=float, default=0.0, help="optional Gaussian blur sigma on MAD (ignores texture/grain noise)")
    ap.add_argument("--min-ssim", type=float, default=None, help="optional pass gate: exit non-zero if mean_ssim < threshold")
    ap.add_argument("--sheet-rows", type=int, default=8, help="rows on sheet.jpg (default 8)")
    ap.add_argument("--worst", type=int, default=5, help="number of worst triptychs to save (default 5)")
    ap.add_argument("--worst-gap", type=float, default=0.4, help="minimum seconds between worst frames (default 0.4)")
    a = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found on PATH")
    for p in (a.reference, a.render):
        if not os.path.isfile(p):
            sys.exit(f"file not found: {p}")
    os.makedirs(os.path.join(a.outdir, "worst"), exist_ok=True)

    _, _, _ = probe_vid(a.reference)
    nw, nh, ndur = probe_vid(a.render)
    crop_ref, crop_ren = parse_crop(a.crop_ref), parse_crop(a.crop_render)
    length = a.duration or max(ndur - a.render_start, 0.01)
    speed = a.speed
    if a.ref_end is not None:
        speed = (a.ref_end - a.ref_start) / length
    if a.size:
        W, H = (int(v) for v in a.size.lower().split("x"))
    else:
        bw, bh = (crop_ren[2], crop_ren[3]) if crop_ren else (nw, nh)
        W = 360
        H = int(round(W * bh / bw / 2)) * 2
    W, H = max(16, W // 2 * 2), max(16, H // 2 * 2)

    ref = read_frames(a.reference, a.ref_start, length, speed, a.fps, fit_filter(a.fit, W, H, crop_ref), W, H)
    ren = read_frames(a.render, a.render_start, length, 1.0, a.fps, fit_filter(a.fit, W, H, crop_ren), W, H)
    n = min(len(ref), len(ren))
    if n == 0:
        sys.exit(f"no overlapping frames (reference gave {len(ref)}, render gave {len(ren)}); check --ref-start and durations")

    k = gaussian_kernel()
    rows = []
    for i in range(n):
        if a.blur_mad > 0:
            mad = float(np.abs(blur_rgb_same(ref[i], a.blur_mad) - blur_rgb_same(ren[i], a.blur_mad)).mean())
        else:
            mad = float(np.abs(ref[i].astype(np.int16) - ren[i].astype(np.int16)).mean())
        rows.append({
            "i": i,
            "t": round(i / a.fps, 3),
            "ref_t": round(a.ref_start + i / a.fps * speed, 3),
            "mad": round(mad, 3),
            "ssim": round(ssim(grey(ref[i]), grey(ren[i]), k), 4),
        })

    worst = []
    for r in sorted(rows, key=lambda r: (r["ssim"], -r["mad"])):
        if all(abs(r["t"] - w["t"]) >= a.worst_gap for w in worst):
            worst.append(r)
        if len(worst) == a.worst:
            break
    for r in worst:
        triptych(
            ref[r["i"]], ren[r["i"]],
            f"render {r['t']:.2f}s  ref {r['ref_t']:.2f}s  MAD {r['mad']:.1f}  SSIM {r['ssim']:.3f}",
        ).save(os.path.join(a.outdir, "worst", f"t{r['t']:07.3f}.jpg"), quality=88)

    picks = sorted(set(int(round(j * (n - 1) / max(a.sheet_rows - 1, 1))) for j in range(min(a.sheet_rows, n))))
    tiles = [
        triptych(
            ref[i], ren[i],
            f"render {rows[i]['t']:.2f}s  ref {rows[i]['ref_t']:.2f}s  MAD {rows[i]['mad']:.1f}  SSIM {rows[i]['ssim']:.3f}",
        )
        for i in picks
    ]
    sheet = Image.new("RGB", (tiles[0].width, sum(t.height for t in tiles)), (0, 0, 0))
    y = 0
    for t_im in tiles:
        sheet.paste(t_im, (0, y))
        y += t_im.height
    sheet.save(os.path.join(a.outdir, "sheet.jpg"), quality=85)
    curve(rows, os.path.join(a.outdir, "curve.png"))

    mads, ssims = np.array([r["mad"] for r in rows]), np.array([r["ssim"] for r in rows])
    mean_ssim = round(float(ssims.mean()), 4)
    passed = True if a.min_ssim is None else (mean_ssim >= a.min_ssim)
    summary = {
        "frames": n,
        "mean_mad": round(float(mads.mean()), 3),
        "max_mad": round(float(mads.max()), 3),
        "mean_ssim": mean_ssim,
        "min_ssim": round(float(ssims.min()), 4),
        "passed": passed,
        "worst": [{"t": r["t"], "ref_t": r["ref_t"], "mad": r["mad"], "ssim": r["ssim"]} for r in worst],
    }
    report = {
        "reference": os.path.abspath(a.reference),
        "render": os.path.abspath(a.render),
        "settings": {
            "ref_start": a.ref_start, "speed": round(speed, 5), "render_start": a.render_start,
            "duration": round(length, 3), "fps": a.fps, "size": [W, H], "fit": a.fit,
            "crop_ref": crop_ref, "crop_render": crop_ren, "blur_mad": a.blur_mad, "min_ssim": a.min_ssim,
        },
        "summary": summary,
        "frames": rows,
    }
    with open(os.path.join(a.outdir, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(summary, indent=2))
    if not passed:
        sys.exit(2)


if __name__ == "__main__":
    main()
