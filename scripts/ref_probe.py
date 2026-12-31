#!/usr/bin/env python3
"""ref_probe.py — Dissect a reference Reel/Short/motion-graphic before rebuilding it.

Adapted from kunguma-vishnu/reanimate `scripts/probe.py` (MIT License) with
Creator Studio Mode B additions: `--start`, `--end`, `--crop x:y:w:h` (strip phone/IG chrome
on screen recordings), and WCAG contrast ratios on dominant palette swatches.

Writes into OUTDIR:
  meta.json        width, height, fps, duration, frame count, codec, palette WCAG data
  motion.json      per-frame motion energy, scene cuts, moving segments & screen bboxes
  motion.png       motion-energy timeline with cuts (red) and active segments (green)
  heatmap.png      spatial heatmap of where pixels move across the clip
  sheet.jpg        contact sheet of evenly spaced frames with timestamps
  palette.png      dominant colours as hex swatches
  frames/          full-size JPG dumps at --dump-fps, named tSSS.mmm.jpg
  analysis.md      structured template ready to fill in before coding a reference_template.py

Usage:
  python3 scripts/ref_probe.py ref/reel.mp4 work/probe --dump-fps 4
  python3 scripts/ref_probe.py ref/screenrec.mp4 work/probe --start 1.2 --end 6.0 --crop 0:180:1080:1620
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


def run(cmd: list[str]) -> bytes:
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def parse_crop(spec: str | None) -> tuple[int, int, int, int] | None:
    if not spec:
        return None
    parts = [int(v) for v in spec.split(":")]
    if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
        sys.exit(f"Invalid --crop '{spec}' (expected x:y:w:h with w,h > 0)")
    return parts[0], parts[1], parts[2], parts[3]


def ffprobe(path: str) -> dict:
    out = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries",
        "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,codec_name,pix_fmt:format=duration",
        "-of", "json", path,
    ])
    info = json.loads(out)
    streams = info.get("streams") or []
    if not streams:
        sys.exit(f"No video stream found in: {path}")
    st = streams[0]
    num, den = (st.get("avg_frame_rate") or st["r_frame_rate"]).split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    if not fps or fps > 240:
        num, den = st["r_frame_rate"].split("/")
        fps = float(num) / float(den)
    return {
        "path": os.path.abspath(path),
        "width": int(st["width"]),
        "height": int(st["height"]),
        "fps": round(fps, 3),
        "duration": float(info.get("format", {}).get("duration") or 0),
        "codec": st.get("codec_name"),
        "pix_fmt": st.get("pix_fmt"),
        "nb_frames": int(st["nb_frames"]) if str(st.get("nb_frames", "")).isdigit() else None,
    }


def _trim_flags(start: float | None, end: float | None) -> list[str]:
    flags: list[str] = []
    if start is not None and start > 0:
        flags += ["-ss", f"{start:.4f}"]
    if end is not None:
        if start is not None and start > 0:
            dur = max(0.05, end - start)
            flags += ["-t", f"{dur:.4f}"]
        else:
            flags += ["-to", f"{end:.4f}"]
    return flags


def decode_small(
    path: str,
    width: int,
    eff_w: int,
    eff_h: int,
    crop: tuple[int, int, int, int] | None = None,
    start: float | None = None,
    end: float | None = None,
):
    """Yield RGB uint8 frames scaled to `width` (even height preserving cropped aspect)."""
    h = max(2, int(round(eff_h * width / eff_w / 2)) * 2)
    vf_parts: list[str] = []
    if crop:
        cx, cy, cw, ch = crop
        vf_parts.append(f"crop={cw}:{ch}:{cx}:{cy}")
    vf_parts.append(f"scale={width}:{h}:flags=area")
    cmd = ["ffmpeg", "-v", "error", *_trim_flags(start, end), "-i", path,
           "-vf", ",".join(vf_parts), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    assert p.stdout is not None
    size = width * h * 3
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, width, 3)
    finally:
        p.stdout.close()
        p.wait()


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


def _rel_lum(r: int, g: int, b: int) -> float:
    def ch(v: int) -> float:
        c = v / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _contrast_ratio(l1: float, l2: float) -> float:
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def find_cuts(energy: np.ndarray, fps: float, factor: float, floor: float) -> list[int]:
    """A cut is a frame whose change is far above its local neighbours."""
    cuts: list[int] = []
    n = len(energy)
    for i in range(1, n):
        lo, hi = max(1, i - int(fps)), min(n, i + int(fps) + 1)
        local = np.median(np.r_[energy[lo:i], energy[i + 1:hi]]) if hi - lo > 2 else 0.0
        if energy[i] > floor and energy[i] > factor * max(float(local), 0.5):
            if not cuts or i - cuts[-1] > fps * 0.25:
                cuts.append(i)
    return cuts


def find_segments(energy: np.ndarray, fps: float, still: float, min_len: float) -> list[tuple[int, int]]:
    """Runs of frames where motion energy stays above `still`."""
    moving = energy > still
    segs: list[tuple[int, int]] = []
    start: int | None = None
    gap = max(1, int(fps * 0.15))
    quiet = 0
    for i, m in enumerate(moving):
        if m:
            if start is None:
                start = i
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet > gap:
                end = i - quiet
                if (end - start + 1) / fps >= min_len:
                    segs.append((start, end))
                start, quiet = None, 0
    if start is not None:
        segs.append((start, len(energy) - 1))
    return segs


def draw_timeline(
    energy: np.ndarray,
    fps: float,
    cuts: list[int],
    segs: list[tuple[int, int]],
    path: str,
    width: int = 1600,
    height: int = 360,
) -> None:
    img = Image.new("RGB", (width, height), (18, 18, 20))
    d = ImageDraw.Draw(img)
    f = font(16)
    n = len(energy)
    dur = n / fps
    pad_l, pad_r, pad_t, pad_b = 50, 20, 24, 40
    pw, ph = width - pad_l - pad_r, height - pad_t - pad_b
    top = max(float(np.percentile(energy, 99.5)), 1.0)
    X = lambda i: pad_l + pw * i / max(n - 1, 1)
    Y = lambda v: pad_t + ph * (1 - min(float(v) / top, 1.0))
    for a, b in segs:
        d.rectangle([X(a), pad_t, X(b), pad_t + ph], fill=(32, 52, 44))
    step = 1 if dur <= 20 else (2 if dur <= 60 else 5)
    t = 0.0
    while t <= dur + 1e-6:
        x = X(t * fps)
        d.line([x, pad_t, x, pad_t + ph], fill=(45, 45, 50))
        d.text((x - 8, pad_t + ph + 8), f"{t:g}s", fill=(170, 170, 170), font=f)
        t += step
    pts = [(X(i), Y(v)) for i, v in enumerate(energy)]
    if len(pts) >= 2:
        d.line(pts, fill=(120, 220, 170), width=2)
    for c in cuts:
        d.line([X(c), pad_t, X(c), pad_t + ph], fill=(255, 80, 80), width=2)
    d.text((pad_l, 3), "motion energy (green), moving segments (shaded), cuts (red)", fill=(200, 200, 200), font=f)
    img.save(path)


def palette(frames: list[np.ndarray], k: int) -> list[dict]:
    stack = np.concatenate([f.reshape(-1, 3) for f in frames])[::7]
    side = int(np.ceil(np.sqrt(len(stack))))
    pad = np.zeros((side * side, 3), np.uint8)
    pad[:len(stack)] = stack
    q = Image.fromarray(pad.reshape(side, side, 3)).quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:k * 3]
    counts = sorted(q.getcolors(), reverse=True)
    out: list[dict] = []
    total = max(1, sum(c for c, _ in counts))
    for c, idx in counts:
        r, g, b = pal[idx * 3:idx * 3 + 3]
        lum = _rel_lum(r, g, b)
        out.append({
            "hex": f"#{r:02X}{g:02X}{b:02X}",
            "share": round(c / total, 3),
            "wcag_vs_white": _contrast_ratio(1.0, lum),
            "wcag_vs_black": _contrast_ratio(lum, 0.0),
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Probe a motion-graphic or Reel reference: metadata, cuts, motion timeline, heatmap, palette + WCAG, sheet & frames."
    )
    ap.add_argument("video", help="input video or GIF")
    ap.add_argument("outdir", help="folder for outputs (created)")
    ap.add_argument("--start", type=float, default=None, help="optional trim start time in seconds")
    ap.add_argument("--end", type=float, default=None, help="optional trim end time in seconds")
    ap.add_argument("--crop", default=None, help="optional pre-crop x:y:w:h (strip phone status/IG HUD)")
    ap.add_argument("--dump-fps", type=float, default=4.0, help="full-size frame dumps per second (default 4, 0 = skip)")
    ap.add_argument("--sheet", type=int, default=24, help="frames on contact sheet (default 24)")
    ap.add_argument("--cols", type=int, default=6, help="contact sheet columns (default 6)")
    ap.add_argument("--analysis-width", type=int, default=240, help="analysis width in px (default 240)")
    ap.add_argument("--cut-factor", type=float, default=4.0, help="cut threshold multiple above local median (default 4)")
    ap.add_argument("--still", type=float, default=0.6, help="motion energy below this counts as still (0-255 scale, default 0.6)")
    ap.add_argument("--min-seg", type=float, default=0.2, help="shortest moving segment in seconds (default 0.2)")
    ap.add_argument("--colors", type=int, default=8, help="dominant palette colors (default 8)")
    a = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found on PATH")
    if not os.path.isfile(a.video):
        sys.exit(f"file not found: {a.video}")

    crop = parse_crop(a.crop)
    os.makedirs(a.outdir, exist_ok=True)
    meta = ffprobe(a.video)
    fps = meta["fps"] or 30.0
    eff_w = crop[2] if crop else meta["width"]
    eff_h = crop[3] if crop else meta["height"]
    meta["source_width"] = meta["width"]
    meta["source_height"] = meta["height"]
    meta["width"] = eff_w
    meta["height"] = eff_h
    meta["trim"] = {"start": a.start, "end": a.end, "crop": crop}

    est_dur = meta["duration"]
    if a.end is not None or a.start is not None:
        s0 = a.start or 0.0
        e0 = a.end if a.end is not None else est_dur
        est_dur = max(0.05, e0 - s0)
    est = max(1, int(round(est_dur * fps)))
    stride = max(1, est // (a.sheet * 4))

    energy, prev, heat, dmaps, kept = [], None, None, [], {}
    last = None
    for i, fr in enumerate(decode_small(a.video, a.analysis_width, eff_w, eff_h, crop, a.start, a.end)):
        g = fr.astype(np.float32).mean(axis=2)
        if prev is None:
            energy.append(0.0)
            heat = np.zeros_like(g)
            dmaps.append(None)
        else:
            diff = np.abs(g - prev)
            energy.append(float(diff.mean()))
            heat += diff
            hh, ww = (diff.shape[0] // 4) * 4, (diff.shape[1] // 4) * 4
            dmaps.append(diff[:hh, :ww].reshape(hh // 4, 4, ww // 4, 4).mean((1, 3)).astype(np.float16))
        prev = g
        if i % stride == 0:
            kept[i] = fr
        last = (i, fr)

    n = len(energy)
    if n == 0 or last is None or heat is None:
        sys.exit("no frames decoded (check --start/--end/--crop bounds)")
    kept[last[0]] = last[1]
    meta["duration"] = round(n / fps, 3)
    meta["decoded_frames"] = n
    energy_arr = np.array(energy)

    floor = max(8.0, float(np.percentile(energy_arr, 90)))
    cuts = find_cuts(energy_arr, fps, a.cut_factor, floor)
    e2 = energy_arr.copy()
    for c in cuts:
        e2[c] = 0
    segs = find_segments(e2, fps, a.still, a.min_seg)

    scale = eff_w / a.analysis_width * 4
    cutset = set(cuts)
    seg_info = []
    for s, e in segs:
        acc = None
        for i in range(max(s, 1), e + 1):
            if i in cutset or dmaps[i] is None:
                continue
            acc = dmaps[i].astype(np.float32) if acc is None else acc + dmaps[i]
        box = None
        if acc is not None and acc.max() > 0:
            ys, xs = np.nonzero(acc > acc.max() * 0.25)
            box = [int(xs.min() * scale), int(ys.min() * scale),
                   int((xs.max() + 1) * scale), int((ys.max() + 1) * scale)]
        seg_info.append({
            "start": round(s / fps, 3),
            "end": round((e + 1) / fps, 3),
            "duration": round((e - s + 1) / fps, 3),
            "peak_energy": round(float(energy_arr[s:e + 1].max()), 2),
            "mean_energy": round(float(energy_arr[s:e + 1].mean()), 2),
            "bbox_xyxy": box,
        })

    motion = {
        "fps": fps,
        "energy_scale": "mean abs grey change per frame, 0-255",
        "cuts": [{"frame": c, "time": round(c / fps, 3)} for c in cuts],
        "segments": seg_info,
        "energy": [round(float(v), 3) for v in energy_arr],
    }
    with open(os.path.join(a.outdir, "motion.json"), "w", encoding="utf-8") as f:
        json.dump(motion, f, indent=1)
    draw_timeline(energy_arr, fps, cuts, segs, os.path.join(a.outdir, "motion.png"))

    # Spatial motion heatmap
    h = heat / max(float(heat.max()), 1e-6)
    h = (np.sqrt(h) * 255).astype(np.uint8)
    mid = min(kept, key=lambda k: abs(k - n // 2))
    base = (kept[mid].astype(np.float32) * 0.35).astype(np.uint8)
    hm = np.stack([h, (h * 0.55).astype(np.uint8), np.zeros_like(h)], 2)
    Image.fromarray(np.maximum(base, hm)).resize((max(1, eff_w // 2), max(1, eff_h // 2))).save(
        os.path.join(a.outdir, "heatmap.png")
    )

    # Contact sheet
    keys = sorted(kept)
    k = min(a.sheet, len(keys))
    want = [i * (n - 1) / max(k - 1, 1) for i in range(k)]
    idx = [min(keys, key=lambda q: abs(q - w)) for w in want]
    th, tw = kept[keys[0]].shape[:2]
    cols = min(a.cols, k)
    rows = int(np.ceil(k / cols))
    sheet = Image.new("RGB", (cols * (tw + 8) + 8, rows * (th + 30) + 8), (12, 12, 12))
    d = ImageDraw.Draw(sheet)
    f_lbl = font(16)
    for j, i in enumerate(idx):
        x, y = 8 + (j % cols) * (tw + 8), 8 + (j // cols) * (th + 30)
        sheet.paste(Image.fromarray(kept[i]), (x, y + 22))
        d.text((x, y + 2), f"{i / fps:.2f}s  f{i}", fill=(230, 230, 230), font=f_lbl)
    sheet.save(os.path.join(a.outdir, "sheet.jpg"), quality=88)

    # Palette swatch + WCAG ratios
    pal = palette([kept[i] for i in idx], a.colors)
    meta["palette"] = pal
    with open(os.path.join(a.outdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    sw_w = 108
    sw = Image.new("RGB", (sw_w * len(pal), 142), (12, 12, 14))
    d = ImageDraw.Draw(sw)
    f_sw = font(13)
    for j, p in enumerate(pal):
        x0 = j * sw_w
        d.rectangle([x0, 0, x0 + sw_w - 2, 80], fill=p["hex"])
        d.text((x0 + 6, 84), p["hex"], fill=(240, 240, 242), font=f_sw)
        d.text((x0 + 6, 102), f"vs W: {p['wcag_vs_white']}:1", fill=(175, 182, 194), font=font(11))
        d.text((x0 + 6, 119), f"vs B: {p['wcag_vs_black']}:1", fill=(175, 182, 194), font=font(11))
    sw.save(os.path.join(a.outdir, "palette.png"))

    # Full-size timestamped frame dumps
    dumped = 0
    if a.dump_fps > 0:
        fd = os.path.join(a.outdir, "frames")
        os.makedirs(fd, exist_ok=True)
        vf_dump = [f"fps={a.dump_fps}"]
        if crop:
            cx, cy, cw, ch = crop
            vf_dump.insert(0, f"crop={cw}:{ch}:{cx}:{cy}")
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", *_trim_flags(a.start, a.end), "-i", a.video,
             "-vf", ",".join(vf_dump), "-q:v", "3", os.path.join(fd, "tmp_%05d.jpg")],
            check=True,
        )
        for name in sorted(os.listdir(fd)):
            if name.startswith("tmp_"):
                t = (int(name[4:9]) - 1) / a.dump_fps
                os.replace(os.path.join(fd, name), os.path.join(fd, f"t{t:07.3f}.jpg"))
                dumped += 1

    write_analysis(a, meta, motion, pal, dumped)
    print(json.dumps({
        "outdir": os.path.abspath(a.outdir),
        "size": f"{eff_w}x{eff_h}",
        "fps": fps,
        "duration": round(meta["duration"], 3),
        "frames": n,
        "cuts": len(cuts),
        "motion_segments": len(seg_info),
        "frame_dumps": dumped,
        "palette": pal[:5],
    }, indent=2))


def write_analysis(a, meta: dict, motion: dict, pal: list[dict], dumped: int) -> None:
    cuts = ", ".join(f"{c['time']:.2f}s" for c in motion["cuts"]) or "none found"
    seg_rows = "\n".join(
        f"| {s['start']:.2f} | {s['end']:.2f} | {s['duration']:.2f} | {s['peak_energy']} | {s['bbox_xyxy']} | |"
        for s in motion["segments"]
    ) or "| | | | | | |"
    pal_txt = ", ".join(
        f"{p['hex']} ({p['share'] * 100:.0f}%, vs-white {p['wcag_vs_white']}:1 / vs-black {p['wcag_vs_black']}:1)"
        for p in pal
    )
    md = f"""# Analysis: {os.path.basename(meta['path'])}

Source: {meta['width']}x{meta['height']} (raw {meta['source_width']}x{meta['source_height']}), {meta['fps']} fps, {meta['duration']:.2f} s, {meta['decoded_frames']} frames.
Probe files: `sheet.jpg`, `motion.png`, `heatmap.png`, `palette.png`, `frames/` ({dumped} dumps).

## Measured
- **Scene cuts:** {cuts}
- **Dominant colours (WCAG 2.2 check):** {pal_txt}

### Motion segments (from `motion.json`)
| start s | end s | dur s | peak | where (x0,y0,x1,y1 px) | what moves (fill in) |
|---|---|---|---|---|---|
{seg_rows}

## Fill in by looking at `sheet.jpg` & `frames/`

### Section to rebuild
- Time range in the source: ? s to ? s
- Target size and length: 1080 x 1920, ? s, 30 fps

### Layers (back to front)
| # | layer | what it is | static or moving | notes |
|---|---|---|---|---|
| 1 | background | | | |
| 2 | | | | |

### Elements & Captions
| element | looks like (shape, size, colour, safe-zone y) | enters at | leaves at | how it enters | how it leaves |
|---|---|---|---|---|---|
| | | | | | |

### Camera / Eye-Line Lock
| from s | to s | move (push, pull, pan, punch-zoom, wipe) | start framing | end framing | easing (`ref_easing.py`) |
|---|---|---|---|---|---|
| | | | | | |

### Type & Contrast
| text | font (free local `@fontsource`) | size | colour | WCAG ratio | how it appears |
|---|---|---|---|---|---|
| | | | | | |

## Spec table (every Playwright/GSAP animation comes from a row here)
| element | property | start s | duration s | from | to | easing |
|---|---|---|---|---|---|---|
| | | | | | | |
"""
    with open(os.path.join(a.outdir, "analysis.md"), "w", encoding="utf-8") as f:
        f.write(md)


if __name__ == "__main__":
    main()
