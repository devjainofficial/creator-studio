#!/usr/bin/env python3
"""
04_studio_cutout_motion — Studio Cutout & Dark Glass Motion Reference Template.

Style inspired by PYNK (`stepanvfx`) editorial motion-graphics reels:
  - AI portrait background removal (silueta.onnx + Guided Filter edge lock + spill decontamination)
  - Full-frame warm espresso-to-terracotta radial studio backdrop (#0E0A0B -> #58362D) w/ ambient bokeh
  - True 4-layer depth compositing: studio backdrop (z=1) -> floating macOS glass UI & motion
    graphics (z=2) -> eye-line-locked talking-head cutout overlapping lower bezel (z=3) ->
    foreground cursor, badges, full-frame editorial break & frosted mono caption pill (z=4)
  - Easing curves measured via Reanimate Mode B (ref_easing.py):
      * Cards & CTA pill: back.out(1.7)   cubic-bezier(0.34, 1.56, 0.64, 1)
      * Folder fan bloom: circ.out        cubic-bezier(0.075, 0.82, 0.165, 1)
      * Series stamps:    expo.out        cubic-bezier(0.19, 1, 0.22, 1)
      * macOS window:     easeOutCubic    cubic-bezier(0.33, 1, 0.68, 1)
      * Orbit node ring:  back.inOut(1.7) cubic-bezier(0.68, -0.6, 0.32, 1.6)
"""
from __future__ import annotations

import functools
import gc
import http.server
import json
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, "/home/antigravity/video-skills-bench")
from studio_lib import (  # noqa: E402
    SR, VENDOR_DIR, add_sfx_at, sfx_boom, sfx_pop, sfx_whoosh, sfx_chime,
    load_audio_mono_44k, save_stereo_wav,
)

W, H, FPS = 1080, 1920, 30

EP = Path("/home/antigravity/raw-video-studio/ep_new_run")
RUN = Path("/home/antigravity/raw-video-studio/ref_04_run")
CLEAN_MP4 = EP / "work/clean_cut_1200.mp4"
FACE_JSON = EP / "work/face_stats.json"
MASKS_NPY = RUN / "work/masks_600.npy"
SILUETA_ONNX = Path("/home/antigravity/raw-video-studio/models/silueta.onnx")
BR = EP / "broll"
MEME_MP4 = EP / "broll_v2/hook_meme_clean.mp4"

OUT_MP4 = Path("/home/antigravity/raw-video-studio/references/04_studio_cutout_motion/sample_output.mp4")
OUT_SHEET = Path("/home/antigravity/creator-studio/references/04_studio_cutout_motion/contact_sheet.jpg")
OV_DIR = RUN / "work/ov_studio_04"

# Exact speech words synced to ep_new_run clean_cut_1200.mp4 (16.83s, 505 frames)
WORDS = [
    {"w": "bhai,", "s": 0.16, "e": 0.42}, {"w": "saal", "s": 0.42, "e": 0.64},
    {"w": "ke", "s": 0.64, "e": 0.76}, {"w": "start", "s": 0.76, "e": 1.06},
    {"w": "mein", "s": 1.06, "e": 1.24}, {"w": "sab", "s": 1.24, "e": 1.44},
    {"w": "log", "s": 1.44, "e": 1.66}, {"w": "ye", "s": 1.66, "e": 1.80},
    {"w": "wali", "s": 1.80, "e": 2.02}, {"w": "reel", "s": 2.02, "e": 2.24},
    {"w": "dekh", "s": 2.24, "e": 2.44}, {"w": "kar", "s": 2.44, "e": 2.58},
    {"w": "has", "s": 2.58, "e": 2.74}, {"w": "rahe", "s": 2.74, "e": 2.94},
    {"w": "the.", "s": 2.94, "e": 3.12}, {"w": "hai", "s": 3.18, "e": 3.30},
    {"w": "na?", "s": 3.30, "e": 3.60},
    {"w": "'26", "s": 3.88, "e": 4.20}, {"w": "mein", "s": 4.20, "e": 4.44},
    {"w": "toh", "s": 4.44, "e": 4.64}, {"w": "duniya", "s": 4.64, "e": 4.96},
    {"w": "khatam", "s": 4.96, "e": 5.22}, {"w": "hai!", "s": 5.22, "e": 5.54},
    {"w": "ab", "s": 5.62, "e": 5.78}, {"w": "december", "s": 5.78, "e": 6.14},
    {"w": "aa", "s": 6.14, "e": 6.26}, {"w": "gaya", "s": 6.26, "e": 6.44},
    {"w": "hai,", "s": 6.44, "e": 6.68},
    {"w": "aur", "s": 6.84, "e": 7.02}, {"w": "sab", "s": 7.02, "e": 7.24},
    {"w": "log", "s": 7.24, "e": 7.44}, {"w": "wahin", "s": 7.44, "e": 7.64},
    {"w": "hain.", "s": 7.64, "e": 7.98},
    {"w": "par", "s": 8.15, "e": 8.34}, {"w": "ek", "s": 8.34, "e": 8.46},
    {"w": "baar", "s": 8.46, "e": 8.68}, {"w": "peeche", "s": 8.68, "e": 9.02},
    {"w": "mud", "s": 9.02, "e": 9.20}, {"w": "ke", "s": 9.20, "e": 9.34},
    {"w": "dekho,", "s": 9.34, "e": 9.72},
    {"w": "toh", "s": 10.02, "e": 10.22}, {"w": "is", "s": 10.22, "e": 10.36},
    {"w": "saal", "s": 10.36, "e": 10.64}, {"w": "kitna", "s": 10.64, "e": 10.94},
    {"w": "kuch", "s": 10.94, "e": 11.20}, {"w": "ho", "s": 11.20, "e": 11.34},
    {"w": "gaya.", "s": 11.34, "e": 11.82},
    {"w": "matlab", "s": 12.04, "e": 12.38}, {"w": "tech", "s": 12.38, "e": 12.74},
    {"w": "ho,", "s": 12.74, "e": 13.06},
    {"w": "news", "s": 13.18, "e": 13.44}, {"w": "ho,", "s": 13.44, "e": 13.64},
    {"w": "cricket", "s": 13.66, "e": 14.04}, {"w": "ho,", "s": 14.04, "e": 14.24},
    {"w": "random", "s": 14.28, "e": 14.58}, {"w": "memes", "s": 14.58, "e": 14.84},
    {"w": "ho,", "s": 14.84, "e": 15.16},
    {"w": "kuch", "s": 15.28, "e": 15.54}, {"w": "bhi", "s": 15.54, "e": 15.80},
    {"w": "ruk", "s": 15.80, "e": 16.06}, {"w": "nahi", "s": 16.06, "e": 16.28},
    {"w": "raha", "s": 16.28, "e": 16.48}, {"w": "hai.", "s": 16.48, "e": 16.82},
]

CUT_TIMES = [3.70, 5.60, 8.15, 10.05, 12.15, 15.15]


def build_chunks() -> list[dict]:
    groups = [
        (0, 4), (4, 8), (8, 12), (12, 15), (15, 17),
        (17, 20), (20, 23), (23, 28), (28, 33),
        (33, 37), (37, 40), (40, 44), (44, 47),
        (47, 50), (50, 52), (52, 54), (54, 57), (57, 63),
    ]
    out = []
    for a, b in groups:
        ws = WORDS[a:b]
        nxt_s = WORDS[b]["s"] if b < len(WORDS) else ws[-1]["e"] + 0.08
        out.append({
            "s": ws[0]["s"],
            "e": min(nxt_s, ws[-1]["e"] + 0.30),
            "text": " ".join(x["w"] for x in ws),
            "words": ws,
        })
    return out


def guided(I: np.ndarray, p: np.ndarray, r: int = 4, eps: float = 1.2e-3) -> np.ndarray:
    box = lambda x: cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1))
    mI, mp_ = box(I), box(p)
    a = (box(I * p) - mI * mp_) / (box(I * I) - mI * mI + eps)
    b = mp_ - a * mI
    return np.clip(box(a) * I + box(b), 0.0, 1.0)


def load_or_compute_masks(video_path: Path, cache_path: Path) -> np.ndarray:
    if cache_path.exists():
        return np.load(cache_path)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(str(SILUETA_ONNX), opts, providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    cap = cv2.VideoCapture(str(video_path))
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()
    n = len(frames)
    keys = {}
    for i in range(0, n, 2):
        rgb = cv2.cvtColor(frames[i], cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        inp = ((cv2.resize(rgb, (320, 320), interpolation=cv2.INTER_AREA) - mean) / std).transpose(2, 0, 1)[None, ...]
        out = sess.run(None, {in_name: inp.astype(np.float32)})[0][0, 0]
        keys[i] = ((out - out.min()) / max(float(out.max() - out.min()), 1e-6)).astype(np.float32)
    if (n - 1) not in keys:
        i = n - 1
        rgb = cv2.cvtColor(frames[i], cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        inp = ((cv2.resize(rgb, (320, 320), interpolation=cv2.INTER_AREA) - mean) / std).transpose(2, 0, 1)[None, ...]
        out = sess.run(None, {in_name: inp.astype(np.float32)})[0][0, 0]
        keys[i] = ((out - out.min()) / max(float(out.max() - out.min()), 1e-6)).astype(np.float32)

    masks = np.zeros((n, 600, 600), dtype=np.uint8)
    prev = None
    for i in range(n):
        raw = keys[i] if i in keys else 0.5 * keys[i - 1] + 0.5 * keys[min(i + 1, n - 1)]
        gray = cv2.cvtColor(cv2.resize(frames[i], (600, 600)), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        m = guided(gray, cv2.resize(raw, (600, 600), interpolation=cv2.INTER_LINEAR), r=4, eps=1.2e-3)
        m = np.clip((m - 0.14) / 0.78, 0.0, 1.0)
        if prev is not None:
            m = 0.72 * m + 0.28 * prev
        prev = m
        masks[i] = np.clip(m * 255.0, 0, 255).astype(np.uint8)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache_path, masks)
    return masks


class FaceTracker:
    def __init__(self, path: Path):
        d = json.loads(path.read_text())
        self.ts = np.array([s["t"] for s in d["samples"]], dtype=np.float32)
        self.exs = np.array([s["ex"] for s in d["samples"]], dtype=np.float32)
        self.eys = np.array([s["ey"] for s in d["samples"]], dtype=np.float32)
        k = np.array([0.2, 0.6, 0.2], dtype=np.float32)
        if len(self.exs) >= 3:
            self.exs = np.convolve(np.pad(self.exs, 1, mode="edge"), k, mode="valid")
            self.eys = np.convolve(np.pad(self.eys, 1, mode="edge"), k, mode="valid")

    def at(self, t: float) -> tuple[float, float]:
        return float(np.interp(t, self.ts, self.exs)), float(np.interp(t, self.ts, self.eys))


class ClipReader:
    def __init__(self, path: Path, start_frame: int = 0):
        self.cap = cv2.VideoCapture(str(path))
        self.total = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        self.start = min(self.total - 1, start_frame)
        self.last_i = -1
        self.last_f = None

    def get(self, rel_idx: int) -> np.ndarray:
        span = max(1, self.total - self.start)
        idx = self.start + (max(0, rel_idx) % span)
        if idx == self.last_i and self.last_f is not None:
            return self.last_f
        if idx != self.last_i + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.start)
            ok, fr = self.cap.read()
        self.last_i, self.last_f = idx, fr
        return fr

    def close(self):
        self.cap.release()


def cover_fit(fr: np.ndarray, tw: int, th: int, zoom: float = 1.0, yb: float = 0.5) -> np.ndarray:
    h, w = fr.shape[:2]
    sc = max(tw / w, th / h) * zoom
    nw, nh = max(tw, int(round(w * sc))), max(th, int(round(h * sc)))
    r = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = (nw - tw) // 2
    y0 = max(0, min(nh - th, int((nh - th) * yb)))
    return r[y0:y0 + th, x0:x0 + tw]


def build_studio_backdrop() -> tuple[np.ndarray, list[dict]]:
    """Full-frame #0E0A0B obsidian perimeter with warm radial #58362D terracotta spotlight."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Key halo behind speaker head & shoulders
    d_low = np.sqrt(((xx - W * 0.50) / (W * 0.62)) ** 2 + ((yy - H * 0.68) / (H * 0.34)) ** 2)
    glow_low = np.exp(-1.55 * (d_low ** 2))
    # Secondary subtle ambient lift behind upper motion stage
    d_up = np.sqrt(((xx - W * 0.50) / (W * 0.72)) ** 2 + ((yy - H * 0.27) / (H * 0.28)) ** 2)
    glow_up = 0.52 * np.exp(-1.80 * (d_up ** 2))
    glow = np.clip(glow_low + glow_up * 0.75, 0.0, 1.0)

    # Subtle radial grain/vignette (#0E0A0B BGR=(11,10,14) -> #5B382D BGR=(45,56,91))
    bg = np.zeros((H, W, 3), dtype=np.float32)
    bg[..., 0] = 11.0 + glow * (45.0 - 11.0)
    bg[..., 1] = 10.0 + glow * (56.0 - 10.0)
    bg[..., 2] = 14.0 + glow * (91.0 - 14.0)

    # Deterministic floating warm ambient bokeh dust specs
    rng = np.random.default_rng(42)
    particles = []
    for _ in range(34):
        particles.append({
            "x": float(rng.uniform(40, W - 40)),
            "y": float(rng.uniform(40, H - 40)),
            "r": float(rng.uniform(1.3, 3.0)),
            "vy": float(rng.uniform(-16.0, -5.0)),
            "vx": float(rng.uniform(-4.0, 4.0)),
            "a": float(rng.uniform(0.18, 0.55)),
        })
    return np.clip(bg, 0, 255).astype(np.uint8), particles


def draw_bokeh(canvas: np.ndarray, particles: list[dict], t: float) -> np.ndarray:
    out = canvas.copy()
    for p in particles:
        px = int((p["x"] + p["vx"] * t) % W)
        py = int((p["y"] + p["vy"] * t) % H)
        a = p["a"] * (0.7 + 0.3 * np.sin(t * 2.2 + p["x"]))
        col = (int(198 * a), int(218 * a), int(245 * a))
        r = max(1, int(round(p["r"])))
        cv2.circle(out, (px, py), r, col, -1, cv2.LINE_AA)
    return out


def paste_rounded_card(
    canvas: np.ndarray, fr: np.ndarray, x: int, y: int, w: int, h: int,
    radius: int = 24, angle: float = 0.0, border_bgr=(210, 210, 215), border_a: float = 0.16,
    glow_bgr=(85, 123, 216), glow_a: float = 0.20,
) -> np.ndarray:
    resized = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
    pad = 44
    cw, ch = w + pad * 2, h + pad * 2
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if glow_a > 0:
        d.rounded_rectangle(
            [pad - 8, pad + 8, pad + w + 8, pad + h + 18],
            radius=radius + 6,
            fill=(0, 0, 0, int(145 * min(1.0, glow_a * 3.0))),
        )
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    vid = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)).convert("RGBA")
    vid.putalpha(m)
    im.paste(vid, (pad, pad), vid)
    if border_a > 0:
        brgb = (border_bgr[2], border_bgr[1], border_bgr[0], int(255 * border_a))
        d.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=radius, outline=brgb, width=2)
    if abs(angle) > 0.05:
        im = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    arr = np.array(im)
    ah, aw = arr.shape[:2]
    cx, cy = x + w // 2, y + h // 2
    x0, y0 = cx - aw // 2, cy - ah // 2
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(aw, W - x0), min(ah, H - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return canvas
    sub = arr[sy0:sy1, sx0:sx1]
    bgr = sub[:, :, [2, 1, 0]].astype(np.float32)
    a = sub[:, :, 3:4].astype(np.float32) / 255.0
    dst = canvas[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
    canvas[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(bgr * a + dst * (1.0 - a), 0, 255).astype(np.uint8)
    return canvas


def composite_speaker_cutout(
    canvas: np.ndarray, ufr: np.ndarray, mask600: np.ndarray,
    ex: float, ey: float, t: float, zoom: float = 1.0,
) -> np.ndarray:
    """
    True depth speaker cutout compositing:
      - Lock eye_x horizontally at 540px inside target 1000x1000 lower stage
      - Color-decontaminate bright wall spill using foreground dilation inside alpha transition band
      - Apply warm 2900K studio color grade + subtle #D87B55 rim highlight on outer silhouette
      - Smooth downward chest vignette feather over y=1740..1920 into studio floor #0E0A0B
    """
    sh, sw = ufr.shape[:2]
    alpha1200 = cv2.resize(mask600.astype(np.float32) / 255.0, (sw, sh), interpolation=cv2.INTER_LINEAR)
    # Feather top 6 rows of source slightly if hair brushes y=0 to avoid flat crop line
    top_fade = np.linspace(0.0, 1.0, 8, dtype=np.float32)[:, None]
    alpha1200[:8, :] *= top_fade

    # Center person horizontally using tracked eye coordinate (eliminates sideways weave)
    # Keep bottom anchored so shoulders/arms sit solidly in bottom half of frame
    cw = max(860, int(round(sw / zoom)))
    x0 = max(0, min(sw - cw, int(round(ex - 0.50 * cw))))
    y0 = 0
    ch = cw
    if y0 + ch > sh:
        y0 = sh - ch

    crop_bgr = ufr[y0:y0 + ch, x0:x0 + cw]
    crop_a = alpha1200[y0:y0 + ch, x0:x0 + cw]

    # Place speaker cleanly inside lower stage: crown starts at ~y=990px (clears Card 3 text & kisses macOS bezel!)
    tw, th = 930, 930
    dy = H - th  # 990
    dx = (W - tw) // 2  # 75

    fg = cv2.resize(crop_bgr, (tw, th), interpolation=cv2.INTER_CUBIC)
    a = cv2.resize(crop_a, (tw, th), interpolation=cv2.INTER_CUBIC)

    # Edge decontamination (kills bright wall outline)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    dil = cv2.dilate(fg, k).astype(np.float32)
    band = ((a > 0.03) & (a < 0.88)).astype(np.float32)[..., None]
    fg_f = fg.astype(np.float32) * (1.0 - band * 0.80) + dil * (band * 0.80)

    # Studio 2900K warm grade so speaker skin/sweatshirt harmonizes with terracotta halo
    fg_f[..., 2] = np.clip(fg_f[..., 2] * 1.05 + 4.0, 0, 255)
    fg_f[..., 1] = np.clip(fg_f[..., 1] * 1.00 + 1.0, 0, 255)
    fg_f[..., 0] = np.clip(fg_f[..., 0] * 0.89, 0, 255)

    # Warm terracotta key rim glow along silhouette edge
    blur_a = cv2.GaussianBlur(a, (9, 9), 0)
    rim = np.clip((a - blur_a) * 1.6, 0.0, 0.50)[..., None]
    fg_f[..., 2] = np.clip(fg_f[..., 2] + rim[..., 0] * 85.0, 0, 255)
    fg_f[..., 1] = np.clip(fg_f[..., 1] + rim[..., 0] * 42.0, 0, 255)
    fg_f[..., 0] = np.clip(fg_f[..., 0] + rim[..., 0] * 24.0, 0, 255)

    # Bottom floor fade (y=1760..1920 softens torso smoothly into dark floor)
    fade_y = np.ones((th, 1), dtype=np.float32)
    fade_rows = 170
    fade_y[-fade_rows:, 0] = np.linspace(1.0, 0.08, fade_rows, dtype=np.float32)
    # Darken lower shirt slightly toward floor like studio key light falloff
    lum_fade = np.ones((th, 1, 1), dtype=np.float32)
    lum_fade[-240:, 0, 0] = np.linspace(1.0, 0.42, 240, dtype=np.float32)
    fg_f *= lum_fade
    a = np.clip(a * fade_y, 0.0, 1.0)

    out = canvas.copy()
    # Soft ambient occlusion shadow cast behind person onto UI bezel edge
    shadow_a = cv2.GaussianBlur(a, (35, 35), 0)[..., None] * 0.36
    dst = out[dy:dy + th, dx:dx + tw].astype(np.float32)
    dst = dst * (1.0 - shadow_a)
    comp = fg_f * a[..., None] + dst * (1.0 - a[..., None])
    out[dy:dy + th, dx:dx + tw] = np.clip(comp, 0, 255).astype(np.uint8)
    return out


def blend_bgra(dst: np.ndarray, ov: np.ndarray) -> np.ndarray:
    if ov.ndim == 3 and ov.shape[2] == 3:
        return ov
    a = ov[:, :, 3:4].astype(np.float32) / 255.0
    return np.clip(ov[:, :, :3].astype(np.float32) * a + dst.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def build_html(chunks: list[dict]) -> str:
    tpl = """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Playfair Display'; font-weight:600; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'Playfair Display'; font-weight:700; font-style:italic; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-italic.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:600; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:700; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:500; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-500-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:700; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2') format('woff2'); }

:root {
  --coral:#D87B55; --coral-bright:#E48C68; --pink:#F279A6;
  --glass:#222020; --glass2:#1B1919; --border:rgba(255,255,255,0.11);
  --paper:#F4F4F4; --ink:#141413; --violet:#7C3AED;
}
* { box-sizing:border-box; }
html,body { width:1080px; height:1920px; margin:0; overflow:hidden; background:transparent; font-family:'Inter',sans-serif; color:#F6F4F2; }
.serif { font-family:'Playfair Display',serif; }
.mono { font-family:'JetBrains Mono',monospace; }

/* ====== BACK LAYER (z < speaker cutout) ====== */
#layerBack { position:absolute; inset:0; }

/* Beat 1 (0.0-3.7s): Perspective Card Stack Shell + Glowing Coral Accent Frame */
#stackCardsBack { position:absolute; left:0; top:0; right:0; height:1050px; opacity:0; }
.stack-glow { position:absolute; left:180px; top:220px; width:720px; height:640px; border-radius:40px; background:radial-gradient(circle, rgba(216,123,85,0.22), transparent 70%); filter:blur(26px); }

/* Beat 2 (3.7-5.6s): 3D Terracotta Interactive Folder Bloom */
#folderWrap { position:absolute; left:50%; top:430px; width:460px; height:360px; transform:translate(-50%,0); opacity:0; }
.fld-ring { position:absolute; left:50%; top:50%; width:400px; height:400px; margin:-200px 0 0 -200px; border-radius:50%; border:2px solid rgba(228,140,104,0.45); box-shadow:0 0 60px rgba(216,123,85,0.25); }
.fld-fan-l { position:absolute; left:-46px; top:-20px; width:150px; height:112px; border-radius:16px; background:#232020; border:1.5px solid rgba(255,255,255,0.18); color:#F6F4F2; padding:14px; font-size:16px; font-weight:800; box-shadow:0 16px 36px rgba(0,0,0,0.55); transform:rotate(-14deg); }
.fld-fan-r { position:absolute; right:-48px; top:-14px; width:154px; height:112px; border-radius:16px; background:#0F3D2E; border:1.5px solid rgba(90,235,175,0.28); color:#A7F3D0; padding:14px; font-size:16px; font-weight:800; box-shadow:0 16px 36px rgba(0,0,0,0.55); transform:rotate(14deg); }
.fld-spark { position:absolute; color:#FAD4C0; font-size:26px; font-weight:800; text-shadow:0 0 12px rgba(228,140,104,0.8); }
.fld-back { position:absolute; left:36px; top:38px; width:388px; height:256px; border-radius:26px; background:#9B4E33; box-shadow:0 28px 60px rgba(0,0,0,0.55); }
.fld-tab { position:absolute; left:36px; top:14px; width:152px; height:48px; border-radius:18px 18px 0 0; background:#9B4E33; }
.fld-doc { position:absolute; left:68px; top:18px; width:324px; height:200px; border-radius:18px; background:#FAF7F2; color:#141413; padding:22px 24px; box-shadow:0 12px 28px rgba(0,0,0,0.35); display:flex; flex-direction:column; justify-content:space-between; }
.fld-doc-tag { display:inline-block; align-self:flex-start; background:#FEE4DC; color:#B53318; font-size:16px; font-weight:800; padding:6px 12px; border-radius:8px; letter-spacing:1px; }
.fld-doc-h { font-size:32px; font-weight:900; line-height:1.12; letter-spacing:-0.8px; }
.fld-front { position:absolute; left:28px; top:92px; width:404px; height:228px; border-radius:26px; background:linear-gradient(155deg,#E48C68 0%,#C96D51 100%); box-shadow:inset 0 2px 0 rgba(255,255,255,0.32), 0 26px 56px rgba(0,0,0,0.58); display:flex; align-items:center; justify-content:center; transform:perspective(700px) rotateX(12deg); }

/* Beat 3 (5.6-8.15s): Dark macOS Glass Prompt Window (sits behind speaker's crown!) */
#macWin { position:absolute; left:68px; right:68px; top:186px; height:760px; border-radius:28px; background:linear-gradient(180deg,#252323 0%,#1B1919 100%); border:1.5px solid var(--border); box-shadow:0 36px 80px rgba(0,0,0,0.72); opacity:0; overflow:hidden; }
.mac-top { height:62px; padding:0 28px; display:flex; align-items:center; gap:12px; border-bottom:1px solid rgba(255,255,255,0.06); }
.dot { width:16px; height:16px; border-radius:50%; }
.mac-body { padding:46px 54px; display:flex; flex-direction:column; align-items:center; }
.mac-hdr { display:flex; align-items:center; gap:18px; font-size:50px; font-weight:600; color:#F5F2EE; margin-bottom:46px; }
.prompt-box { width:100%; height:290px; border-radius:24px; background:#2D2B2B; border:1.5px solid rgba(255,255,255,0.12); padding:58px 34px 28px; display:flex; flex-direction:column; justify-content:space-between; }
.prompt-line { font-size:34px; color:#9A948E; display:flex; align-items:center; gap:4px; }
.prompt-line.active { color:#F6F4F2; }
.caret { display:inline-block; width:3px; height:36px; background:var(--coral-bright); margin-left:3px; }
.prompt-foot { display:flex; justify-content:space-between; align-items:center; font-size:24px; color:#9A948E; }
.send-btn { width:56px; height:56px; border-radius:14px; background:var(--coral); color:#FFF; display:flex; align-items:center; justify-content:center; font-size:28px; font-weight:800; }

/* Beat 5 (10.05-12.15s): 5-Step Storyboard Dark Window (behind crown) */
#sbWin { position:absolute; left:52px; right:52px; top:198px; opacity:0; display:flex; flex-direction:column; align-items:center; }
.sb-pill { padding:10px 26px; border-radius:999px; background:#232020; border:1px solid var(--border); font-size:22px; color:#D5CFC9; margin-bottom:24px; }
.sb-card { width:100%; border-radius:26px; background:#1D1A1A; border:1.5px solid var(--border); padding:34px 28px 30px; box-shadow:0 30px 70px rgba(0,0,0,0.68); }
.sb-hdr { display:flex; justify-content:space-between; align-items:center; margin-bottom:28px; font-size:18px; color:#968F88; }
.sb-title { font-size:40px; color:#FAF7F2; font-weight:600; display:flex; align-items:center; gap:12px; }
.sb-grid { display:grid; grid-template-columns:repeat(5,1fr); gap:12px; }
.sb-col { display:flex; flex-direction:column; align-items:center; gap:12px; }
.sb-num { width:44px; height:44px; border-radius:50%; background:#3A2822; color:var(--coral-bright); font-weight:800; font-size:21px; display:flex; align-items:center; justify-content:center; border:2px solid var(--coral); }
.sb-col.done .sb-num { background:#6A3828; color:#FAF7F2; }
.sb-col.lit .sb-num { background:var(--coral-bright); color:#141413; box-shadow:0 0 24px rgba(228,140,104,0.65); }
.sb-box { width:100%; height:146px; border-radius:14px; background:#262323; border:1.5px solid rgba(255,255,255,0.10); color:#9E9790; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding:8px; }
.sb-col.done .sb-box { border-color:rgba(228,140,104,0.55); color:#F6F4F2; background:#2B2321; }
.sb-col.lit .sb-box { background:#FAF7F2; color:#141413; border-color:#FAF7F2; box-shadow:0 0 24px rgba(250,247,242,0.35); }
.sb-lbl { font-size:16px; font-weight:700; color:#BDB7B0; }

/* Beat 6 (12.15-15.15s): Orbit Node Ring behind Topic Receipt Card */
#orbitStage { position:absolute; left:0; right:0; top:160px; height:760px; opacity:0; }
.orb-ring { position:absolute; left:50%; top:350px; width:520px; height:520px; margin:-260px 0 0 -260px; border-radius:50%; border:3px solid rgba(228,140,104,0.72); box-shadow:0 0 50px rgba(216,123,85,0.22), inset 0 0 40px rgba(216,123,85,0.12); }
.orb-node { position:absolute; left:50%; top:146px; transform:translateX(-50%); padding:14px 28px; border-radius:18px; background:rgba(32,29,29,0.92); border:1.5px solid var(--border); display:flex; align-items:center; gap:14px; font-size:24px; font-weight:700; box-shadow:0 18px 36px rgba(0,0,0,0.45); z-index:4; }
.orb-badge { position:absolute; left:686px; top:110px; width:108px; height:108px; border-radius:26px; background:linear-gradient(145deg,#E68E68,#C96D51); box-shadow:0 18px 40px rgba(216,123,85,0.45); display:flex; align-items:center; justify-content:center; z-index:5; }

/* ====== FRONT LAYER (z > speaker cutout) ====== */
#layerFront { position:absolute; inset:0; }

/* Series Stamp top-left (always visible during beats 1-3 & 5) */
#seriesStamp { position:absolute; left:68px; top:126px; display:flex; flex-direction:column; gap:14px; opacity:0; }
.ss-top { display:flex; align-items:center; gap:12px; }
.ss-text { font-size:44px; font-weight:800; line-height:0.95; letter-spacing:-1px; }
.ss-pill { font-size:16px; font-weight:800; padding:5px 11px; border-radius:999px; background:var(--coral); color:#FFF; letter-spacing:1px; align-self:flex-start; }
.ss-row { display:flex; align-items:center; gap:18px; }
.ss-num { width:68px; height:68px; border-radius:50%; background:var(--coral); color:#FFF; font-size:38px; font-weight:800; display:flex; align-items:center; justify-content:center; box-shadow:0 10px 26px rgba(216,123,85,0.42); }
.ss-sub1 { font-size:25px; font-weight:700; color:#F5F2EE; }
.ss-sub2 { font-size:21px; color:#A8A19B; }

/* Beat 1 Quote Pill */
#quotePill { position:absolute; left:680px; top:208px; padding:16px 26px; border-radius:18px; background:rgba(30,28,28,0.92); border:1.5px solid rgba(255,255,255,0.14); box-shadow:0 20px 44px rgba(0,0,0,0.55); transform:rotate(6deg); text-align:center; opacity:0; }
.qp-sub { font-size:19px; color:#BDB7B0; }
.qp-val { font-size:34px; font-weight:800; color:#FFFFFF; margin-top:2px; }

/* Beat 3 Dragged File Tile + Cursor */
#dragTile { position:absolute; left:0; top:0; width:168px; height:168px; border-radius:20px; background:#1B1919; border:2px solid rgba(255,255,255,0.18); box-shadow:0 24px 48px rgba(0,0,0,0.65); padding:18px; display:flex; flex-direction:column; justify-content:space-between; opacity:0; }
#cursorArrow { position:absolute; left:0; top:0; width:44px; height:44px; opacity:0; filter:drop-shadow(0 6px 12px rgba(0,0,0,0.65)); }

/* Beat 4 (8.15-10.05s): Full-frame Crisp Light Editorial Motion Break */
#lightBreak { position:absolute; inset:0; background:var(--paper); color:var(--ink); opacity:0; overflow:hidden; }
.lb-wm { position:absolute; left:-40px; bottom:210px; font-size:260px; font-style:italic; font-weight:700; color:rgba(20,20,19,0.06); line-height:0.86; pointer-events:none; }
.lb-tag { position:absolute; left:72px; top:190px; padding:10px 22px; border-radius:999px; background:#141413; color:#FAF7F2; font-size:20px; font-weight:700; letter-spacing:1.2px; }
.lb-h1 { position:absolute; left:72px; top:280px; font-size:126px; font-weight:700; font-style:italic; line-height:0.95; color:#5B21B6; letter-spacing:-3px; }
.lb-cal { position:absolute; right:72px; top:720px; width:470px; padding:32px; border-radius:28px; background:#FFFFFF; border:2px solid #E5E0D8; box-shadow:0 28px 64px rgba(0,0,0,0.10); }
.lb-pill-row { display:flex; align-items:center; justify-content:space-between; margin-bottom:20px; }
.lb-mo { padding:8px 18px; border-radius:10px; background:#EDE9FE; color:#5B21B6; font-size:24px; font-weight:800; }
.lb-mo.dec { background:#141413; color:#FAF7F2; }
.lb-stat { font-size:30px; font-weight:800; color:#141413; }

/* Beat 7 (15.15-16.83s): Signature Glowing PYNK-style Coral CTA Pill */
#ctaPill { position:absolute; left:50%; top:310px; transform:translateX(-50%); height:128px; padding:0 24px 0 36px; border-radius:999px; background:rgba(28,23,25,0.92); border:2px solid rgba(242,121,166,0.45); box-shadow:0 20px 60px rgba(242,121,166,0.28), 0 0 0 1px rgba(255,255,255,0.06); display:flex; align-items:center; gap:26px; opacity:0; }
.cta-kw { font-size:52px; font-weight:800; color:var(--pink); letter-spacing:1.2px; }
.cta-go { width:84px; height:84px; border-radius:50%; background:var(--pink); color:#FFF; font-size:44px; font-weight:800; display:flex; align-items:center; justify-content:center; box-shadow:0 0 30px rgba(242,121,166,0.55); }

/* Clean Frosted Charcoal Caption Pill (y=1608 safe chest zone!) */
#capWrap { position:absolute; left:64px; right:64px; top:1604px; display:flex; justify-content:center; }
#capPill { padding:14px 28px; border-radius:14px; background:rgba(116,112,112,0.70); backdrop-filter:blur(10px); border:1px solid rgba(255,255,255,0.14); box-shadow:0 10px 28px rgba(0,0,0,0.38); font-size:38px; font-weight:500; color:#F8F6F4; text-align:center; opacity:0; }
#capPill.dark { background:rgba(20,20,19,0.88); color:#FFFFFF; }
.cw { display:inline-block; margin:0 5px; transition:none; }
.cw.on { color:#FFE0D0; font-weight:700; }
#capPill.dark .cw.on { color:#FFBE0B; }
</style></head><body>
<div id="layerBack">
  <div id="stackCardsBack"><div class="stack-glow"></div></div>

  <div id="folderWrap">
    <div class="fld-ring" id="fldRing"></div>
    <div class="fld-fan-l mono" id="fldFanL">2026<br><span style="color:#E48C68">RECEIPTS</span></div>
    <div class="fld-fan-r mono" id="fldFanR">GPT-6<br>&amp; MORE</div>
    <div class="fld-spark" style="left:-14px;top:170px">✦</div>
    <div class="fld-spark" style="right:-10px;top:160px">✦</div>
    <div class="fld-spark" style="left:210px;top:-42px">✦</div>
    <div class="fld-tab"></div>
    <div class="fld-back"></div>
    <div class="fld-doc" id="fldDoc">
      <div class="fld-doc-tag mono">PREDICTION ARCHIVE · JAN</div>
      <div class="fld-doc-h">“’26 mein duniya<br>khatam hai?”</div>
    </div>
    <div class="fld-front">
      <svg width="118" height="118" viewBox="0 0 100 100">
        <g stroke="#FAF7F2" stroke-width="8" stroke-linecap="round">
          <line x1="50" y1="12" x2="50" y2="88"/><line x1="12" y1="50" x2="88" y2="50"/>
          <line x1="23" y1="23" x2="77" y2="77"/><line x1="77" y1="23" x2="23" y2="77"/>
          <line x1="35" y1="15" x2="65" y2="85"/><line x1="15" y1="65" x2="85" y2="35"/>
        </g>
      </svg>
    </div>
  </div>

  <div id="macWin">
    <div class="mac-top">
      <div class="dot" style="background:#FF5F56"></div>
      <div class="dot" style="background:#FFBD2E"></div>
      <div class="dot" style="background:#27C93F"></div>
    </div>
    <div class="mac-body">
      <div class="mac-hdr serif">
        <svg width="46" height="46" viewBox="0 0 100 100"><g stroke="#D87B55" stroke-width="9" stroke-linecap="round">
          <line x1="50" y1="10" x2="50" y2="90"/><line x1="10" y1="50" x2="90" y2="50"/>
          <line x1="22" y1="22" x2="78" y2="78"/><line x1="78" y1="22" x2="22" y2="78"/></g></svg>
        <span>Up late, Creator?</span>
      </div>
      <div class="prompt-box">
        <div id="promptLine" class="prompt-line mono">How can I help you today?</div>
        <div class="prompt-foot mono">
          <span>+ &nbsp; DEC_30_RECEIPTS.md</span>
          <div style="display:flex;align-items:center;gap:18px;"><span>Year Rewind</span><div class="send-btn">↑</div></div>
        </div>
      </div>
    </div>
  </div>

  <div id="sbWin">
    <div class="sb-pill mono">receipts.log &nbsp;•&nbsp; 5 chapters shipped</div>
    <div class="sb-card">
      <div class="sb-hdr mono"><span>SPOT 16.8s</span><div class="sb-title serif"><span style="color:#E48C68">✺</span> 2026 Rewind</div><span>NO SLOWDOWN</span></div>
      <div class="sb-grid">
        <div class="sb-col" id="sb1"><div class="sb-num">1</div><div class="sb-box mono">JAN<br>MEME</div><div class="sb-lbl mono">“Khatam”</div></div>
        <div class="sb-col" id="sb2"><div class="sb-num">2</div><div class="sb-box mono">GPT-6<br>AI</div><div class="sb-lbl mono">Tech</div></div>
        <div class="sb-col" id="sb3"><div class="sb-num">3</div><div class="sb-box mono">INDIA<br>2026</div><div class="sb-lbl mono">News</div></div>
        <div class="sb-col" id="sb4"><div class="sb-num">4</div><div class="sb-box mono">T20 WC<br>TROPHY</div><div class="sb-lbl mono">Cricket</div></div>
        <div class="sb-col" id="sb5"><div class="sb-num">5</div><div class="sb-box mono">DEC 30<br>STILL ON</div><div class="sb-lbl mono">Memes</div></div>
      </div>
    </div>
  </div>

  <div id="orbitStage">
    <div class="orb-ring" id="orbRing"></div>
    <div class="orb-node mono" id="orbNode">&gt; 📁 <span id="orbLabel">Tech_2026.md</span></div>
    <div class="orb-badge">
      <svg width="56" height="56" viewBox="0 0 100 100"><g stroke="#FAF7F2" stroke-width="9" stroke-linecap="round">
        <line x1="50" y1="12" x2="50" y2="88"/><line x1="12" y1="50" x2="88" y2="50"/>
        <line x1="22" y1="22" x2="78" y2="78"/><line x1="78" y1="22" x2="22" y2="78"/></g></svg>
    </div>
  </div>
</div>

<div id="layerFront">
  <div id="seriesStamp">
    <div class="ss-top">
      <div class="ss-text"><span style="color:#E48C68">✺</span> 2026<br>REWIND</div>
      <div class="ss-pill mono">EP. 04</div>
    </div>
    <div class="ss-row">
      <div class="ss-num">1</div>
      <div><div class="ss-sub1 mono">year in receipts</div><div class="ss-sub2 mono">jan 01 → dec 30</div></div>
    </div>
  </div>

  <div id="quotePill">
    <div class="qp-sub mono">jan prediction</div>
    <div class="qp-val">100% WRONG</div>
  </div>

  <div id="dragTile">
    <div style="font-size:21px;font-weight:700;color:#F6F4F2">DEC_30.md</div>
    <div class="mono" style="font-size:17px;color:#A8A19B">365 days</div>
    <div class="mono" style="font-size:15px;color:#E48C68;font-weight:700">MD</div>
  </div>

  <svg id="cursorArrow" viewBox="0 0 36 36">
    <path d="M5 3 L30 16 L18 19 L14 31 Z" fill="#FFFFFF" stroke="#141413" stroke-width="2.6" stroke-linejoin="round"/>
  </svg>

  <div id="lightBreak">
    <div class="lb-wm serif">Look<br>Back</div>
    <div class="lb-tag mono">YEAR END CHECK · 365 DAYS</div>
    <div class="lb-h1 serif">Look<br>Back.</div>
    <div style="position:absolute;left:72px;top:630px;width:420px;padding:28px;border-radius:26px;background:#141413;color:#FAF7F2;box-shadow:0 24px 54px rgba(0,0,0,0.16);">
      <div class="mono" style="font-size:18px;color:#E48C68;letter-spacing:1.2px;">REALITY SCORE</div>
      <div style="font-size:66px;font-weight:800;margin:8px 0 4px;letter-spacing:-2px;">100%</div>
      <div class="mono" style="font-size:19px;color:#D6D0C8;">Still shipping daily.</div>
    </div>
    <div class="lb-cal" id="lbCal">
      <div class="lb-pill-row mono"><span class="lb-mo">JAN 01</span><span style="font-size:28px">→</span><span class="lb-mo dec">DEC 30</span></div>
      <div class="lb-stat">Everything kept shipping.</div>
      <div class="mono" style="margin-top:10px;font-size:19px;color:#5B21B6;font-weight:700">Tech • News • Cricket • Memes</div>
    </div>
  </div>

  <div id="ctaPill">
    <span style="font-size:44px">💬</span>
    <span class="cta-kw">2027</span>
    <div class="cta-go">→</div>
  </div>

  <div id="capWrap"><div id="capPill" class="mono"></div></div>
</div>

<script>
const CHUNKS = __CHUNKS__;
const backOut = t => { const c1=1.70158, c3=c1+1; t=Math.max(0,Math.min(1,t)); return 1 + c3*Math.pow(t-1,3) + c1*Math.pow(t-1,2); };
const expoOut = t => { t=Math.max(0,Math.min(1,t)); return t===1 ? 1 : 1 - Math.pow(2, -10*t); };
const cubicOut = t => { t=Math.max(0,Math.min(1,t)); return 1 - Math.pow(1-t, 3); };
const circOut = t => { t=Math.max(0,Math.min(1,t)); return Math.sqrt(1 - Math.pow(t-1, 2)); };

window.__setPass = (mode) => {
  document.getElementById('layerBack').style.display = (mode === 'back') ? 'block' : 'none';
  document.getElementById('layerFront').style.display = (mode === 'front') ? 'block' : 'none';
};

window.__setTime = (t) => {
  // Series stamp: opens cleanly during Beat 2 (3.70..5.60s) above the centered folder (zero card overlap)
  const ss = document.getElementById('seriesStamp');
  if (t >= 3.70 && t < 5.60) {
    const p = expoOut((t - 3.70) / 0.32);
    ss.style.opacity = Math.min(1, p);
    ss.style.transform = `translateX(${(1-p)*-38}px)`;
  } else {
    ss.style.opacity = 0;
  }

  // Beat 1 (0..3.70s): stacked card glow + tilted quote badge
  const sb = document.getElementById('stackCardsBack');
  const qp = document.getElementById('quotePill');
  if (t < 3.70) {
    sb.style.opacity = 1;
    const p = backOut((t - 0.42) / 0.42);
    qp.style.opacity = t > 0.42 ? Math.min(1, p) : 0;
    qp.style.transform = `rotate(6deg) scale(${0.7 + 0.3*p})`;
  } else {
    sb.style.opacity = 0;
    qp.style.opacity = 0;
  }

  // Beat 2 (3.70..5.60s): 3D terracotta folder bloom
  const fw = document.getElementById('folderWrap');
  const fd = document.getElementById('fldDoc');
  const fr = document.getElementById('fldRing');
  const fl = document.getElementById('fldFanL');
  const frt = document.getElementById('fldFanR');
  if (t >= 3.70 && t < 5.60) {
    const p = circOut((t - 3.70) / 0.42);
    fw.style.opacity = Math.min(1, p * 1.4);
    fw.style.transform = `translate(-50%, ${(1-p)*48}px) scale(${0.84 + 0.16*p})`;
    const pDoc = backOut((t - 3.88) / 0.42);
    fd.style.transform = `translateY(${-28 * pDoc}px) rotate(${-3 * pDoc}deg)`;
    fr.style.transform = `scale(${0.85 + 0.25 * pDoc})`;
    fl.style.transform = `translate(${-26*pDoc}px, ${-18*pDoc}px) rotate(${-14*pDoc}deg)`;
    frt.style.transform = `translate(${26*pDoc}px, ${-18*pDoc}px) rotate(${14*pDoc}deg)`;
  } else {
    fw.style.opacity = 0;
  }

  // Beat 3 (5.60..8.15s): macOS glass prompt window + dragged file + cursor arrow
  const mw = document.getElementById('macWin');
  const dt = document.getElementById('dragTile');
  const cu = document.getElementById('cursorArrow');
  const pl = document.getElementById('promptLine');
  if (t >= 5.60 && t < 8.15) {
    const p = cubicOut((t - 5.60) / 0.55);
    mw.style.opacity = Math.min(1, p * 1.3);
    mw.style.transform = `translateY(${(1-p)*36}px) scale(${0.95 + 0.05*p})`;
    const dragP = cubicOut((t - 5.65) / 1.15);
    if (t < 7.00) {
      const vis = Math.min(1, Math.max(0, (t - 5.62) * 5));
      dt.style.opacity = vis;
      const x = 670 - 210 * dragP;
      const y = 760 - 260 * dragP;
      dt.style.transform = `translate(${x}px, ${y}px) rotate(${(1-dragP)*8}deg) scale(${1 - 0.12*dragP})`;
      cu.style.opacity = vis;
      cu.style.transform = `translate(${x + 112}px, ${y + 115}px)`;
    } else {
      dt.style.opacity = 0;
      cu.style.opacity = 1;
      cu.style.transform = `translate(590px, 518px)`;
    }
    if (t > 6.90) {
      const txt = "still shipping.";
      const chars = Math.min(txt.length, Math.floor((t - 6.90) * 18));
      pl.className = "prompt-line active mono";
      pl.innerHTML = txt.slice(0, chars) + '<span class="caret"></span>';
    } else {
      pl.className = "prompt-line mono";
      pl.innerHTML = "How can I help you today?";
    }
  } else {
    mw.style.opacity = 0;
    dt.style.opacity = 0;
    cu.style.opacity = 0;
  }

  // Beat 4 (8.15..10.05s): Full-frame Light Editorial Paper Break
  const lb = document.getElementById('lightBreak');
  const lc = document.getElementById('lbCal');
  if (t >= 8.15 && t < 10.05) {
    lb.style.opacity = 1;
    const p = backOut((t - 8.18) / 0.42);
    lc.style.transform = `translateY(${(1-p)*44}px) scale(${0.88 + 0.12*p})`;
    cu.style.opacity = 1;
    const cp = cubicOut((t - 8.35) / 0.70);
    cu.style.transform = `translate(${340 + 460*cp}px, ${940 - 150*cp}px)`;
  } else {
    lb.style.opacity = 0;
  }

  // Beat 5 (10.05..12.15s): 5-step Storyboard
  const sbw = document.getElementById('sbWin');
  if (t >= 10.05 && t < 12.15) {
    const p = cubicOut((t - 10.05) / 0.35);
    sbw.style.opacity = Math.min(1, p * 1.4);
    sbw.style.transform = `translateY(${(1-p)*28}px)`;
    const step = Math.min(5, 1 + Math.floor((t - 10.05) / 0.40));
    for (let i=1; i<=5; i++) {
      document.getElementById('sb'+i).className = (i === step) ? 'sb-col lit' : (i < step ? 'sb-col done' : 'sb-col');
    }
  } else {
    sbw.style.opacity = 0;
  }

  // Beat 6 (12.15..15.15s): Concentric Orbit Ring + Swapping B-Roll File Label
  const os = document.getElementById('orbitStage');
  const ol = document.getElementById('orbLabel');
  const oring = document.getElementById('orbRing');
  if (t >= 12.15 && t < 15.15) {
    const p = backOut((t - 12.15) / 0.45);
    os.style.opacity = Math.min(1, p * 1.4);
    oring.style.transform = `scale(${0.78 + 0.22*p}) rotate(${(t - 12.15)*14}deg)`;
    if (t < 13.06) ol.textContent = "GPT-6_Tech.md";
    else if (t < 13.64) ol.textContent = "India_News.md";
    else if (t < 14.24) ol.textContent = "T20_WorldCup.md";
    else ol.textContent = "Top_Memes_26.md";
  } else {
    os.style.opacity = 0;
  }

  // Beat 7 (15.15..16.83s): Signature Glowing Pink CTA Pill
  const cta = document.getElementById('ctaPill');
  if (t >= 15.15) {
    const p = backOut((t - 15.15) / 0.42);
    cta.style.opacity = Math.min(1, p * 1.4);
    cta.style.transform = `translateX(-50%) scale(${0.55 + 0.45*p})`;
  } else {
    cta.style.opacity = 0;
  }

  // Frosted Monochrome Lower-Chest Caption Pill
  const cpill = document.getElementById('capPill');
  cpill.className = (t >= 8.15 && t < 10.05) ? "mono dark" : "mono";
  const cur = CHUNKS.find(c => t >= c.s && t <= c.e);
  if (cur) {
    cpill.style.opacity = 1;
    cpill.innerHTML = cur.words.map(w => {
      const on = t >= w.s && t <= w.e + 0.08;
      return `<span class="cw ${on ? 'on' : ''}">${w.w}</span>`;
    }).join('');
  } else {
    cpill.style.opacity = 0;
  }
};
window.__setTime(0); window.__READY = true;
</script></body></html>"""
    return tpl.replace("__CHUNKS__", json.dumps(build_chunks()))


class _VendorSrv(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def translate_path(self, path):
        clean = path.split("?", 1)[0]
        if clean.startswith("/vendor/"):
            return str(VENDOR_DIR / clean[len("/vendor/"):])
        return super().translate_path(path)


def make_audio(out_wav: Path) -> None:
    user_aud = load_audio_mono_44k(CLEAN_MP4)
    na = len(user_aud)
    sfx = np.zeros(na, dtype=np.float32)
    for ct in CUT_TIMES:
        add_sfx_at(sfx, sfx_whoosh(0.16, 1750), max(0.0, ct - 0.12), 0.18)
    # Motion-matched sonic accents
    add_sfx_at(sfx, sfx_pop(360, 860, 0.06), 0.45, 0.18)    # quote pill
    add_sfx_at(sfx, sfx_pop(420, 920, 0.07), 3.74, 0.20)    # 3D folder fan
    add_sfx_at(sfx, sfx_pop(340, 800, 0.06), 6.95, 0.18)    # file drop & type
    add_sfx_at(sfx, sfx_boom(0.22, 110, 48), 8.15, 0.22)    # light paper break
    for dt in (12.15, 13.06, 13.64, 14.24):
        add_sfx_at(sfx, sfx_pop(390, 900, 0.05), dt, 0.16)  # orbiting b-roll receipts
    add_sfx_at(sfx, sfx_chime(880, 0.55), 15.18, 0.22)      # glowing CTA chime
    mixed = np.tanh((user_aud + sfx) * 1.04)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    save_stereo_wav(out_wav, mixed * (0.89 / peak), mixed * (0.89 / peak))


def make_contact_sheet(mp4: Path, out_jpg: Path, times: list[float], labels: list[str]) -> None:
    cap = cv2.VideoCapture(str(mp4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tw, th = 360, 640
    sheet = np.full((2 * th + 48, 4 * tw + 80, 3), (14, 10, 11), np.uint8)
    for i, ts in enumerate(times[:8]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(ts * fps)))
        ok, fr = cap.read()
        if not ok:
            continue
        cell = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        lbl = f"{ts:.1f}s · {labels[i]}"
        cv2.rectangle(cell, (8, th - 46), (min(tw - 8, 16 + len(lbl) * 11), th - 10), (14, 10, 11), -1)
        cv2.putText(cell, lbl, (14, th - 21), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (228, 140, 104), 2, cv2.LINE_AA)
        r, c = divmod(i, 4)
        y0 = 16 + r * (th + 16)
        x0 = 16 + c * (tw + 16)
        sheet[y0:y0 + th, x0:x0 + tw] = cell
    cap.release()
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_jpg), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 90])


def main() -> None:
    t0 = time.time()
    OV_DIR.mkdir(parents=True, exist_ok=True)
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    OUT_SHEET.parent.mkdir(parents=True, exist_ok=True)

    masks = load_or_compute_masks(CLEAN_MP4, MASKS_NPY)
    tracker = FaceTracker(FACE_JSON)
    studio_bg, particles = build_studio_backdrop()
    html = build_html(build_chunks())
    (OV_DIR / "ov.html").write_text(html, encoding="utf-8")
    wav = OV_DIR / "audio.wav"
    make_audio(wav)

    clips = {
        "meme": ClipReader(MEME_MP4, start_frame=0),
        "tech": ClipReader(BR / "live_tech_mashable.mp4", start_frame=6),
        "news": ClipReader(BR / "live_news_wiki_2026.mp4", start_frame=6),
        "cricket": ClipReader(BR / "live_cricket_2026.mp4", start_frame=40),
        "memes": ClipReader(BR / "live_memes_2026.mp4", start_frame=66),
    }

    cap_user = cv2.VideoCapture(str(CLEAN_MP4))
    handler = functools.partial(_VendorSrv, directory=str(OV_DIR))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    ff = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(wav),
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest",
        str(OUT_MP4),
    ], stdin=subprocess.PIPE)

    n = 0
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--disable-dev-shm-usage"])
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.goto(f"http://127.0.0.1:{port}/ov.html", wait_until="load")
            pg.wait_for_function("() => window.__READY === true")
            pg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            ov_back_b1 = None
            ufi = 0
            while True:
                ok, ufr = cap_user.read()
                if not ok:
                    break
                t = ufi / FPS
                ex, ey = tracker.at(t)
                canvas = draw_bokeh(studio_bg, particles, t)

                # Beat-based zoom rhythm (punch zooms across cuts while maintaining center cutout)
                if t < 3.70:
                    zoom = 1.00
                elif t < 5.60:
                    zoom = 1.06
                elif t < 8.15:
                    zoom = 1.00
                elif t < 12.15:
                    zoom = 1.05
                elif t < 15.15:
                    zoom = 1.08
                else:
                    zoom = 1.00

                # Render Z=2 Background Motion Stage via Playwright (unless light full-frame break)
                is_light_break = (8.15 <= t < 10.05)
                if not is_light_break:
                    if t < 3.70:
                        if ov_back_b1 is None:
                            pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                            png_back = pg.screenshot(type="png", omit_background=True, animations="disabled")
                            ov_back_b1 = cv2.imdecode(np.frombuffer(png_back, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                        canvas = blend_bgra(canvas, ov_back_b1)
                    elif t < 15.15:
                        pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                        png_back = pg.screenshot(type="png", omit_background=True, animations="disabled")
                        ov_back = cv2.imdecode(np.frombuffer(png_back, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                        canvas = blend_bgra(canvas, ov_back)

                    # Composite dynamic B-roll cards cleanly inside Z=2 stage!
                    def _back_out(u: float) -> float:
                        u = min(1.0, max(0.0, u))
                        c1 = 1.70158
                        return 1.0 + (c1 + 1.0) * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)

                    if t < 3.70:
                        # 3 stacked staggered cards above speaker cutout w/ back.out(1.7) overshoot
                        p1 = _back_out(t / 0.42)
                        p2 = _back_out((t - 0.12) / 0.42)
                        p3 = _back_out((t - 0.24) / 0.42)
                        if t >= 0.0:
                            canvas = paste_rounded_card(canvas, cover_fit(clips["meme"].get(ufi), 600, 250), 240, int(176 + (1.0 - p1) * 70), 600, 250, radius=22, angle=-1.8)
                        if t >= 0.12:
                            canvas = paste_rounded_card(canvas, cover_fit(clips["tech"].get(ufi), 570, 236), 255, int(442 + (1.0 - p2) * 70), 570, 236, radius=22, angle=1.5)
                        if t >= 0.24:
                            canvas = paste_rounded_card(canvas, cover_fit(clips["memes"].get(ufi), 540, 224), 270, int(694 + (1.0 - p3) * 70), 540, 224, radius=22, angle=-1.0)
                    elif 12.15 <= t < 15.15:
                        # Live topic B-roll inside Orbit Node Ring center!
                        if t < 13.06:
                            bfr = clips["tech"].get(int((t - 12.15) * FPS))
                        elif t < 13.64:
                            bfr = clips["news"].get(int((t - 13.06) * FPS))
                        elif t < 14.24:
                            bfr = clips["cricket"].get(int((t - 13.64) * FPS))
                        else:
                            bfr = clips["memes"].get(int((t - 14.24) * FPS))
                        canvas = paste_rounded_card(canvas, cover_fit(bfr, 440, 270), 320, 385, 440, 270, radius=20)

                    # Z=3: Real Person Cutout overlapping lower bezel of Z=2 cards!
                    m600 = masks[min(ufi, len(masks) - 1)]
                    canvas = composite_speaker_cutout(canvas, ufr, m600, ex, ey, t, zoom=zoom)

                # Z=4: Foreground Stamps, Dragged Badge, Cursor, Full-frame Break & Caption Pill
                pg.evaluate("(t) => { window.__setTime(t); window.__setPass('front'); }", t)
                png_front = pg.screenshot(type="png", omit_background=True, animations="disabled")
                ov_front = cv2.imdecode(np.frombuffer(png_front, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                canvas = blend_bgra(canvas, ov_front)

                ff.stdin.write(canvas.tobytes())
                n += 1
                ufi += 1
                if n % 100 == 0:
                    print(f"[04_studio_cutout] frame {n} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
            b.close()
    finally:
        cap_user.release()
        for c in clips.values():
            c.close()
        ff.stdin.close()
        ff.wait()
        srv.shutdown()
        srv.server_close()
        gc.collect()

    make_contact_sheet(
        OUT_MP4, OUT_SHEET,
        [1.2, 4.4, 6.4, 8.9, 11.2, 12.6, 14.4, 16.0],
        ["STACK CARDS", "3D FOLDER", "MACOS DRAG", "LIGHT BREAK", "STORYBOARD", "ORBIT TECH", "ORBIT MEME", "CTA PILL"],
    )
    print("DONE:", json.dumps({
        "video": str(OUT_MP4),
        "sheet": str(OUT_SHEET),
        "frames": n,
        "dur_sec": round(n / FPS, 2),
        "size_mb": round(OUT_MP4.stat().st_size / (1024 * 1024), 2),
        "render_sec": round(time.time() - t0, 1),
    }), flush=True)


if __name__ == "__main__":
    main()
