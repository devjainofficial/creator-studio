#!/usr/bin/env python3
"""
05_daylight_cove — Sunlit Daylight Cove Studio Reference Template.

Built around the creator-approved 9.0s warm limestone cyclorama aesthetic:
  - Full-frame sunlit limestone cove (#F6F3EC -> #E2D9C6) w/ subtle film grain & soft daylight gobos
  - AI portrait cutout (silueta.onnx + Guided Filter + lower-fold close + spill cleanup)
  - Smooth asymmetric Ping-Pong speaker staging (Right -> Left -> Center -> Right -> Center ->
    rapid Left/Right swaps -> Golden Hour Center Finale)
  - Physically reactive cast wall shadow shifting opposite softbox angle
  - Solid #141413 matte-ink proof slabs w/ hard #D0C7B8 stone offset shadows, Playfair Display
    italic hero type, #FFBE0B amber active highlights, and quiet gallery hairline metadata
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

OUT_MP4 = Path("/home/antigravity/raw-video-studio/references/05_daylight_cove/sample_output.mp4")
OUT_SHEET = Path("/home/antigravity/creator-studio/references/05_daylight_cove/contact_sheet.jpg")
OV_DIR = Path("/home/antigravity/raw-video-studio/ref_05_run/work/ov_daylight_cove")

# Exact word timestamps synced to ep_new_run clean_cut_1200.mp4 (16.83s, 505 frames)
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

CUT_TIMES = [3.70, 5.60, 8.15, 10.05, 12.15, 13.06, 13.64, 14.24, 15.15]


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
        out.append({"s": ws[0]["s"], "e": min(nxt_s, ws[-1]["e"] + 0.30), "words": ws})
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
    key_indices = list(range(0, n, 2))
    if key_indices[-1] != n - 1:
        key_indices.append(n - 1)
    for i in key_indices:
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


def _smoothstep(e0: float, e1: float, x: float) -> float:
    u = min(1.0, max(0.0, (x - e0) / max(1e-6, e1 - e0)))
    return u * u * (3.0 - 2.0 * u)


def _back_out(u: float) -> float:
    u = min(1.0, max(0.0, u))
    c1 = 1.70158
    return 1.0 + (c1 + 1.0) * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)


def build_cove_plates() -> tuple[np.ndarray, np.ndarray]:
    """Build silky daylight limestone cove + golden-hour finale cove w/ subtle window gobo & plaster grain."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def soft_radial(cx: float, cy: float, rx: float, ry: float, p: float = 0.85) -> np.ndarray:
        d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        return np.exp(-p * (d ** 2))[..., None]

    # Subtle diagonal daylight window shaft across upper plaster wall
    rad = np.deg2rad(-34.0)
    proj = (xx * np.cos(rad) + yy * np.sin(rad)) / 380.0
    gobo_raw = np.clip((np.sin(proj * np.pi * 2.5) - 0.12) * 1.15, 0.0, 1.0)
    gobo_fade = np.exp(-(((xx - W * 0.56) / (W * 0.68)) ** 2 + ((yy - H * 0.30) / (H * 0.45)) ** 2))
    gobo = cv2.GaussianBlur(gobo_raw * gobo_fade, (121, 121), 0)[..., None]

    # Curved seamless studio cyclorama floor horizon (y=1300..1920)
    cove = np.clip((yy - H * 0.68) / (H * 0.32), 0.0, 1.0)[..., None]
    floor_curve = np.exp(-(((yy - H * 0.78) / 160.0) ** 2))[..., None]
    softbox = soft_radial(W * 0.72, H * 0.28, W * 0.98, H * 0.80, 0.85)

    # Organic Portra-like micro plaster grain (deterministic, zero flicker)
    rng = np.random.default_rng(105)
    grain = rng.normal(0.0, 2.0, (H, W, 1)).astype(np.float32)

    # Plate 1: Signature Daylight Limestone Cove (#F6F3EC -> #E2D9C6)
    day = np.full((H, W, 3), [230, 237, 241], dtype=np.float32)
    day -= cove * np.array([26, 23, 18])
    day -= floor_curve * np.array([15, 14, 11])
    day += softbox * np.array([8, 8, 7])
    day += gobo * np.array([6, 7, 9])
    day += grain

    # Plate 2: Golden-Hour Cove Finale (subtle warm sunlit shift for Beat 7!)
    gold = np.full((H, W, 3), [220, 234, 243], dtype=np.float32)
    gold -= cove * np.array([30, 25, 16])
    gold -= floor_curve * np.array([15, 13, 9])
    gold += softbox * np.array([4, 9, 13])
    gold += gobo * np.array([0, 8, 16])
    gold += grain

    return np.clip(day, 0, 255).astype(np.uint8), np.clip(gold, 0, 255).astype(np.uint8)


def paste_cove_print(
    canvas: np.ndarray, fr: np.ndarray, x: int, y: int, w: int, h: int,
    radius: int = 20, angle: float = 0.0, border_w: int = 4, shadow_off: int = 12,
    border_rgb=(20, 20, 19), shadow_rgb=(208, 199, 184), label: str | None = None,
) -> np.ndarray:
    """Editorial studio print card with solid limestone offset shadow + ink stroke."""
    resized = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
    if label:
        lx, ly = 16, 16
        tw_est = 22 + len(label) * 12
        cv2.rectangle(resized, (lx, ly), (min(w - 16, lx + tw_est), ly + 36), (19, 20, 20), -1)
        cv2.putText(resized, label, (lx + 10, ly + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (11, 190, 255), 2, cv2.LINE_AA)
    pad = 44
    cw, ch = w + pad * 2, h + pad * 2
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if shadow_off > 0:
        d.rounded_rectangle(
            [pad + shadow_off, pad + shadow_off, pad + w + shadow_off, pad + h + shadow_off],
            radius=radius, fill=(*shadow_rgb, 255),
        )
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    vid = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)).convert("RGBA")
    vid.putalpha(m)
    im.paste(vid, (pad, pad), vid)
    if border_w > 0:
        d.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=radius, outline=(*border_rgb, 255), width=border_w)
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


def speaker_pose(t: float) -> tuple[int, float]:
    """Asymmetric Ping-Pong studio choreography matching the approved 9.0s cove style."""
    if t < 3.70:
        return int(round(145 * _smoothstep(0.0, 0.35, t))), 1.02
    if t < 5.60:
        return int(round(145 - 295 * _smoothstep(3.70, 4.04, t))), 1.05
    if t < 8.15:
        return int(round(-150 * (1.0 - _smoothstep(5.60, 5.92, t)))), 1.00
    if t < 10.05:
        # Exact approved 9.0s hero cove position!
        return int(round(160 * _smoothstep(8.15, 8.44, t))), 1.04
    if t < 12.15:
        return int(round(160 * (1.0 - _smoothstep(10.05, 10.34, t)))), 1.00
    if t < 13.06:
        return int(round(-135 * _smoothstep(12.15, 12.36, t))), 1.06
    if t < 13.64:
        return int(round(-135 + 270 * _smoothstep(13.06, 13.24, t))), 1.06
    if t < 14.24:
        return int(round(135 - 270 * _smoothstep(13.64, 13.82, t))), 1.06
    if t < 15.15:
        return int(round(-135 + 270 * _smoothstep(14.24, 14.42, t))), 1.06
    return int(round(135 * (1.0 - _smoothstep(15.15, 15.46, t)))), 1.02


def composite_cove_speaker(
    canvas: np.ndarray, ufr: np.ndarray, mask600: np.ndarray,
    ex: float, ey: float, offset_x: int, zoom: float = 1.0,
) -> np.ndarray:
    """
    Daylight cove cutout compositor:
      - Zero neon edge halos; crisp natural daylight contrast lift
      - Physically reactive cast shadow shifts opposite speaker X position!
    """
    sh, sw = ufr.shape[:2]
    alpha1200 = cv2.resize(mask600.astype(np.float32) / 255.0, (sw, sh), interpolation=cv2.INTER_LINEAR)
    alpha1200[:8, :] *= np.linspace(0.0, 1.0, 8, dtype=np.float32)[:, None]

    cw = max(860, int(round(sw / zoom)))
    x0 = max(0, min(sw - cw, int(round(ex - 0.50 * cw))))
    ch = cw
    y0 = 0
    if y0 + ch > sh:
        y0 = sh - ch

    tw, th = 930, 930
    dy = H - th  # 990
    dx = ((W - tw) // 2) + offset_x

    fg = cv2.resize(ufr[y0:y0 + ch, x0:x0 + cw], (tw, th), interpolation=cv2.INTER_CUBIC)
    a = cv2.resize(alpha1200[y0:y0 + ch, x0:x0 + cw], (tw, th), interpolation=cv2.INTER_CUBIC)

    # Close tiny lower-sleeve fold gaps cleanly while preserving hair/glasses alpha
    kc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    split_y = int(th * 0.66)
    a[split_y:, :] = np.maximum(a[split_y:, :], cv2.morphologyEx(a[split_y:, :], cv2.MORPH_CLOSE, kc))

    # Color decontamination kills room-wall fringe cleanly against limestone cove
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    dil = cv2.dilate(fg, k).astype(np.float32)
    band = ((a > 0.03) & (a < 0.88)).astype(np.float32)[..., None]
    fg_f = fg.astype(np.float32) * (1.0 - band * 0.82) + dil * (band * 0.82)

    # Clean natural daylight lift matching sunlit limestone plaster
    fg_f = np.clip((fg_f - 128.0) * 1.05 + 132.0, 0, 255)
    fg_f[..., 2] = np.clip(fg_f[..., 2] * 1.02, 0, 255)

    # Subtle bottom grounding fade so torso rests firmly in the cove
    fade_y = np.ones((th, 1), dtype=np.float32)
    fade_y[-80:, 0] = np.linspace(1.0, 0.78, 80, dtype=np.float32)
    a = np.clip(a * fade_y, 0.0, 1.0)

    out = canvas.copy()
    # Dynamic shadow X vector reacts smoothly to speaker position on the cyclorama!
    # Right side speaker casts shadow left (-30px); Left side speaker casts shadow right (+30px)
    sh_x = int(np.clip(round(-offset_x * 0.22), -32, 32))
    sh_y = 18
    sh_a = cv2.GaussianBlur(a, (65, 65), 0) * 0.25
    sh_shift = np.zeros_like(sh_a)
    if sh_x <= 0:
        sx = abs(sh_x)
        if sx > 0:
            sh_shift[sh_y:, :-sx] = sh_a[:-sh_y, sx:]
        else:
            sh_shift[sh_y:, :] = sh_a[:-sh_y, :]
    else:
        sh_shift[sh_y:, sh_x:] = sh_a[:-sh_y, :-sh_x]

    sx0 = max(0, -dx)
    sy0 = max(0, -dy)
    dx0 = max(0, dx)
    dy0 = max(0, dy)
    sx1 = min(tw, W - dx)
    sy1 = min(th, H - dy)
    if sx1 <= sx0 or sy1 <= sy0:
        return out

    wall = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
    wall = wall * (1.0 - sh_shift[sy0:sy1, sx0:sx1, None])
    sub_fg = fg_f[sy0:sy1, sx0:sx1]
    sub_a = a[sy0:sy1, sx0:sx1, None]
    out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(sub_fg * sub_a + wall * (1.0 - sub_a), 0, 255).astype(np.uint8)
    return out


def blend_bgra(dst: np.ndarray, ov: np.ndarray) -> np.ndarray:
    if ov.ndim == 3 and ov.shape[2] == 3:
        return ov
    a = ov[:, :, 3:4].astype(np.float32) / 255.0
    return np.clip(ov[:, :, :3].astype(np.float32) * a + dst.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def build_html(chunks: list[dict]) -> str:
    tpl = """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Playfair Display'; font-weight:700; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Playfair Display'; font-weight:700; font-style:italic; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-italic.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:600; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:700; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:500; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-500-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:700; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2') format('woff2'); }

:root { --ink:#141413; --muted:#524E46; --stone:#D0C7B8; --paper:#FAF7F2; --hi:#FFBE0B; --red:#B53318; }
* { box-sizing:border-box; }
html,body { width:1080px; height:1920px; margin:0; overflow:hidden; background:transparent; font-family:'Inter',sans-serif; color:var(--ink); }
.serif { font-family:'Playfair Display',serif; }
.mono { font-family:'JetBrains Mono',monospace; }
#layerBack, #layerFront { position:absolute; inset:0; }

/* Minimal Gallery Hairline Chrome (always active) */
#topChrome { position:absolute; left:54px; right:54px; top:68px; display:flex; justify-content:space-between; align-items:flex-start; }
.tc-l { display:flex; align-items:center; gap:10px; font-size:17px; font-weight:700; letter-spacing:1.2px; color:var(--ink); }
.tc-dot { width:10px; height:10px; border-radius:50%; background:var(--red); }
.tc-r { text-align:right; color:var(--muted); font-size:16px; font-weight:700; letter-spacing:1px; line-height:1.5; border-right:3px solid var(--ink); padding-right:14px; }

/* Subtle Behind-Head Studio Watermark */
#bgWord { position:absolute; left:0; right:0; top:146px; text-align:center; font-size:276px; font-weight:700; font-style:italic; letter-spacing:-9px; color:rgba(20,20,19,0.085); line-height:0.86; opacity:0; }

/* Beat 1 (0..3.70s): Left Headline Column over Right Speaker */
#b1Col { position:absolute; left:54px; top:198px; width:472px; opacity:0; }
.kicker { display:inline-block; padding:8px 16px; border-radius:8px; background:var(--ink); color:var(--hi); font-size:17px; font-weight:700; letter-spacing:1.2px; margin-bottom:20px; }
.h1-hero { font-size:112px; font-weight:700; font-style:italic; line-height:0.90; color:var(--ink); letter-spacing:-3px; }
.b1-sub { margin-top:20px; font-size:25px; font-weight:700; color:var(--muted); line-height:1.35; }
.ink-badge { display:inline-block; margin-top:24px; padding:14px 24px; border-radius:16px; background:var(--ink); color:var(--paper); box-shadow:9px 9px 0 var(--stone); font-size:26px; font-weight:800; }

/* Beat 2 (3.70..5.60s): Right Verdict Slab (Speaker shifts LEFT!) */
#b2Col { position:absolute; right:54px; top:230px; width:476px; text-align:right; opacity:0; }
.b2-card { padding:34px 32px; border-radius:26px; background:var(--ink); color:var(--paper); box-shadow:12px 12px 0 var(--stone); text-align:left; }
.b2-q { font-size:48px; font-weight:700; font-style:italic; line-height:1.06; color:#FFFFFF; }
.b2-stamp { display:inline-block; margin-top:28px; padding:10px 22px; border:4px solid var(--red); border-radius:10px; background:#FAF7F2; color:var(--red); font-size:26px; font-weight:800; letter-spacing:2px; transform:rotate(-3deg); }

/* Beat 3 (5.60..8.15s): Centered 365-Day Cove Progress Slab */
#b3Card { position:absolute; left:64px; right:64px; top:224px; padding:34px 40px; border-radius:26px; background:var(--ink); color:var(--paper); box-shadow:12px 12px 0 var(--stone); opacity:0; }
.b3-hdr { display:flex; justify-content:space-between; font-size:18px; color:var(--hi); font-weight:700; letter-spacing:1.1px; margin-bottom:24px; }
.b3-dates { display:flex; justify-content:space-between; align-items:center; margin-bottom:18px; }
.b3-d { font-size:54px; font-weight:800; letter-spacing:-1.5px; color:#FFFFFF; }
.b3-track { width:100%; height:20px; border-radius:999px; background:#2B2926; overflow:hidden; }
.b3-fill { width:0%; height:100%; border-radius:999px; background:var(--hi); }
.b3-foot { margin-top:20px; display:flex; justify-content:space-between; font-size:20px; color:#D6D0C4; }

/* Beat 4 (8.15..10.05s): Signature Approved 9.0s Cove Layout! */
#b4Col { position:absolute; left:54px; top:236px; width:472px; opacity:0; }
.cy-h1 { font-size:126px; font-weight:700; font-style:italic; line-height:0.90; color:var(--ink); letter-spacing:-3.5px; margin-bottom:32px; }
.cy-card { padding:30px; border-radius:24px; background:var(--ink); color:var(--paper); box-shadow:12px 12px 0 var(--stone); }
.cy-num { font-size:74px; font-weight:800; color:var(--hi); line-height:1; letter-spacing:-2px; }
.cy-p { margin-top:12px; font-size:23px; color:#E7E2D8; line-height:1.38; }

/* Beat 5 (10.05..12.15s): Gallery Title over 4-Print Plaster Wall Grid */
#b5Head { position:absolute; left:54px; right:54px; top:168px; display:flex; justify-content:space-between; align-items:flex-end; opacity:0; }
.b5-t { font-size:44px; font-weight:700; font-style:italic; color:var(--ink); line-height:1; }

/* Beat 6 (12.15..15.15s): Ping-Pong Receipt Callout Chip */
#b6Call { position:absolute; top:168px; width:460px; opacity:0; }
.b6-box { padding:22px 26px; border-radius:22px; background:var(--ink); color:var(--paper); box-shadow:10px 10px 0 var(--stone); }
.b6-cat { font-size:17px; font-weight:700; color:var(--hi); letter-spacing:1.4px; margin-bottom:8px; }
.b6-h { font-size:38px; font-weight:700; font-style:italic; line-height:1.08; color:#FFFFFF; }

/* Beat 7 (15.15..16.83s): Golden-Hour Cove Finale Slab */
#b7Fin { position:absolute; left:50%; top:404px; transform:translateX(-50%); text-align:center; opacity:0; }
.b7-pill { display:inline-flex; align-items:center; gap:24px; padding:22px 30px 22px 44px; border-radius:999px; background:var(--ink); color:#FFFFFF; box-shadow:12px 12px 0 var(--stone); white-space:nowrap; }
.b7-kw { font-size:48px; font-weight:800; letter-spacing:-0.8px; }
.b7-go { padding:11px 28px; border-radius:999px; background:var(--hi); color:var(--ink); font-size:38px; font-weight:800; }
.b7-sub { margin-top:26px; font-size:21px; font-weight:700; color:var(--muted); letter-spacing:1.4px; }

/* High-Contrast Matte Ink Caption Pill (y=1604 safe chest zone!) */
#capWrap { position:absolute; left:64px; right:64px; top:1604px; display:flex; justify-content:center; }
#capPill { padding:14px 28px; border-radius:16px; background:rgba(20,20,19,0.92); color:#FAF7F2; box-shadow:0 12px 28px rgba(0,0,0,0.22); font-size:38px; font-weight:500; text-align:center; opacity:0; }
.cw { display:inline-block; margin:0 5px; }
.cw.on { color:var(--hi); font-weight:700; }
</style></head><body>
<div id="layerBack">
  <div id="bgWord" class="serif">365</div>
</div>

<div id="layerFront">
  <div id="topChrome">
    <div class="tc-l mono"><span class="tc-dot"></span><span id="tcChap">01 / CLAIM</span></div>
    <div class="tc-r mono" id="tcMeta">STUDIO COVE · DAYLIGHT<br>JAN 01 — DEC 30, 2026</div>
  </div>

  <div id="b1Col">
    <div class="kicker mono">ARCHIVE REWIND</div>
    <div class="h1-hero serif">Jan<br>2026.</div>
    <div class="b1-sub">Sab log ye wali reel<br>dekh kar has rahe the.</div>
    <div class="ink-badge mono">“DUNIYA KHATAM?”</div>
  </div>

  <div id="b2Col">
    <div class="b2-card">
      <div class="mono" style="font-size:17px;color:#FFBE0B;letter-spacing:1.2px;margin-bottom:14px;">VIRAL PREDICTION</div>
      <div class="b2-q serif">“’26 mein toh<br>duniya khatam hai.”</div>
      <div class="b2-stamp mono">DEBUNKED ✓</div>
    </div>
  </div>

  <div id="b3Card">
    <div class="b3-hdr mono"><span>TIMELINE CHECK</span><span>DAY <span id="dayCnt">001</span> / 365</span></div>
    <div class="b3-dates"><span class="b3-d">JAN 01</span><span style="font-size:34px;color:#FFBE0B">→</span><span class="b3-d" style="color:#FFBE0B">DEC 30</span></div>
    <div class="b3-track"><div class="b3-fill" id="b3Fill"></div></div>
    <div class="b3-foot mono"><span>Memes aged fast</span><span style="color:#FFBE0B">Still shipping</span></div>
  </div>

  <div id="b4Col">
    <div class="kicker mono">PERSPECTIVE SHIFT</div>
    <div class="cy-h1 serif">Look<br>Back.</div>
    <div class="cy-card">
      <div class="cy-num mono">365d</div>
      <div class="cy-p">Sab wahin the — par poora saal non-stop ship hota raha.</div>
    </div>
  </div>

  <div id="b5Head">
    <div class="b5-t serif">2026 Proof Wall.</div>
    <div class="kicker mono" style="margin:0;">4 RECEIPTS</div>
  </div>

  <div id="b6Call">
    <div class="b6-box">
      <div class="b6-cat mono" id="b6Cat">01 / TECH</div>
      <div class="b6-h serif" id="b6Head">iPhone Duo<br>→ GPT-6</div>
    </div>
  </div>

  <div id="b7Fin">
    <div class="b7-pill">
      <span class="b7-kw">NOTHING STOPS</span>
      <span class="b7-go mono">2027 →</span>
    </div>
    <div class="b7-sub mono">DAYLIGHT COVE EDITION · BUILT AT ₹0</div>
  </div>

  <div id="capWrap"><div id="capPill" class="mono"></div></div>
</div>

<script>
const CHUNKS = __CHUNKS__;
const backOut = t => { const c1=1.70158, c3=c1+1; t=Math.max(0,Math.min(1,t)); return 1 + c3*Math.pow(t-1,3) + c1*Math.pow(t-1,2); };
const cubicOut = t => { t=Math.max(0,Math.min(1,t)); return 1 - Math.pow(1-t, 3); };

window.__setPass = (mode) => {
  document.getElementById('layerBack').style.display = (mode === 'back') ? 'block' : 'none';
  document.getElementById('layerFront').style.display = (mode === 'front') ? 'block' : 'none';
};

window.__setTime = (t) => {
  const chap = document.getElementById('tcChap');
  const meta = document.getElementById('tcMeta');
  if (t < 3.70) { chap.textContent = '01 / OPENING'; meta.innerHTML = 'STUDIO COVE · DAYLIGHT<br>JAN 01 — DEC 30, 2026'; }
  else if (t < 5.60) { chap.textContent = '02 / CLAIM'; meta.innerHTML = 'ARCHIVE CHECK<br>VIRAL MEME #01'; }
  else if (t < 8.15) { chap.textContent = '03 / TIMELINE'; meta.innerHTML = 'REALITY CHECK<br>365 DAYS LATER'; }
  else if (t < 10.05) { chap.textContent = '04 / RESET'; meta.innerHTML = 'STUDIO COVE · BRIGHT RESET<br>JAN 01 — DEC 30, 2026'; }
  else if (t < 12.15) { chap.textContent = '05 / GALLERY'; meta.innerHTML = 'LIVE SOURCES<br>2026 PROOF WALL'; }
  else if (t < 15.15) { chap.textContent = '06 / RECEIPTS'; meta.innerHTML = 'PING-PONG CUTS<br>TECH · NEWS · SPORTS'; }
  else { chap.textContent = '07 / VERDICT'; meta.innerHTML = 'STUDIO COVE · GOLDEN HOUR<br>NEXT STOP: 2027'; }

  // Behind-head watermark
  const bw = document.getElementById('bgWord');
  if (t >= 5.60 && t < 8.15) { bw.textContent = '365'; bw.style.opacity = 1; }
  else if (t >= 15.15) { bw.textContent = '2027'; bw.style.opacity = 1; }
  else { bw.style.opacity = 0; }

  // Beat 1
  const b1 = document.getElementById('b1Col');
  if (t < 3.70) {
    const p = backOut(t / 0.44);
    b1.style.opacity = Math.min(1, p * 1.4);
    b1.style.transform = `translateX(${(1-p)*-44}px)`;
  } else { b1.style.opacity = 0; }

  // Beat 2
  const b2 = document.getElementById('b2Col');
  if (t >= 3.70 && t < 5.60) {
    const p = backOut((t - 3.72) / 0.44);
    b2.style.opacity = Math.min(1, p * 1.4);
    b2.style.transform = `translateX(${(1-p)*48}px)`;
  } else { b2.style.opacity = 0; }

  // Beat 3
  const b3 = document.getElementById('b3Card');
  if (t >= 5.60 && t < 8.15) {
    const p = cubicOut((t - 5.60) / 0.40);
    b3.style.opacity = Math.min(1, p * 1.4);
    b3.style.transform = `translateY(${(1-p)*36}px)`;
    const prog = cubicOut((t - 5.75) / 1.40);
    document.getElementById('b3Fill').style.width = `${Math.round(prog * 99)}%`;
    document.getElementById('dayCnt').textContent = String(1 + Math.round(prog * 363)).padStart(3, '0');
  } else { b3.style.opacity = 0; }

  // Beat 4 (signature 9.0s hero cove layout!)
  const b4 = document.getElementById('b4Col');
  if (t >= 8.15 && t < 10.05) {
    const p = backOut((t - 8.18) / 0.44);
    b4.style.opacity = Math.min(1, p * 1.4);
    b4.style.transform = `translateX(${(1-p)*-44}px)`;
  } else { b4.style.opacity = 0; }

  // Beat 5
  const b5 = document.getElementById('b5Head');
  b5.style.opacity = (t >= 10.05 && t < 12.15) ? 1 : 0;

  // Beat 6 Ping-Pong Callouts
  const b6 = document.getElementById('b6Call');
  const b6c = document.getElementById('b6Cat');
  const b6h = document.getElementById('b6Head');
  if (t >= 12.15 && t < 15.15) {
    b6.style.opacity = 1;
    let rightSide = true;
    if (t < 13.06) { rightSide = true; b6c.textContent = '01 / TECH · MASHABLE'; b6h.innerHTML = 'iPhone Duo → GPT-6'; }
    else if (t < 13.64) { rightSide = false; b6c.textContent = '02 / INDIA · 2026'; b6h.innerHTML = 'Headlines Never Stopped'; }
    else if (t < 14.24) { rightSide = true; b6c.textContent = '03 / CRICKET'; b6h.innerHTML = 'T20 World Cup Fever'; }
    else { rightSide = false; b6c.textContent = '04 / MEMES'; b6h.innerHTML = 'Google Top Meme “67”'; }
    b6.style.left = rightSide ? '566px' : '54px';
    b6.style.right = 'auto';
  } else { b6.style.opacity = 0; }

  // Beat 7 Golden-Hour Finale
  const b7 = document.getElementById('b7Fin');
  if (t >= 15.15) {
    const p = backOut((t - 15.15) / 0.44);
    b7.style.opacity = Math.min(1, p * 1.4);
    b7.style.transform = `translateX(-50%) scale(${0.66 + 0.34*p})`;
  } else { b7.style.opacity = 0; }

  // Caption Pill
  const cp = document.getElementById('capPill');
  const cur = CHUNKS.find(c => t >= c.s && t <= c.e);
  if (cur) {
    cp.style.opacity = 1;
    cp.innerHTML = cur.words.map(w => `<span class="cw ${(t >= w.s && t <= w.e + 0.08) ? 'on' : ''}">${w.w}</span>`).join('');
  } else { cp.style.opacity = 0; }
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
        add_sfx_at(sfx, sfx_whoosh(0.15, 1850), max(0.0, ct - 0.12), 0.16)
    add_sfx_at(sfx, sfx_boom(0.22, 118, 48), 3.74, 0.20)
    add_sfx_at(sfx, sfx_pop(360, 820, 0.06), 5.65, 0.17)
    add_sfx_at(sfx, sfx_boom(0.20, 126, 52), 8.15, 0.19)
    for dt in (12.15, 13.06, 13.64, 14.24):
        add_sfx_at(sfx, sfx_pop(410, 940, 0.05), dt, 0.15)
    add_sfx_at(sfx, sfx_chime(880, 0.58), 15.18, 0.22)
    mixed = np.tanh((user_aud + sfx) * 1.04)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    save_stereo_wav(out_wav, mixed * (0.89 / peak), mixed * (0.89 / peak))


def make_contact_sheet(mp4: Path, out_jpg: Path, times: list[float], labels: list[str]) -> None:
    cap = cv2.VideoCapture(str(mp4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tw, th = 360, 640
    sheet = np.full((2 * th + 48, 4 * tw + 80, 3), (20, 20, 19), np.uint8)
    for i, ts in enumerate(times[:8]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(ts * fps)))
        ok, fr = cap.read()
        if not ok:
            continue
        cell = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        lbl = f"{ts:.1f}s · {labels[i]}"
        cv2.rectangle(cell, (8, th - 46), (min(tw - 8, 16 + len(lbl) * 11), th - 10), (20, 20, 19), -1)
        cv2.putText(cell, lbl, (14, th - 21), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (11, 190, 255), 2, cv2.LINE_AA)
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
    day_plate, gold_plate = build_cove_plates()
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

            ufi = 0
            while True:
                ok, ufr = cap_user.read()
                if not ok:
                    break
                t = ufi / FPS
                ex, ey = tracker.at(t)

                # Smooth warm golden-hour drift in Beat 7
                if t < 15.15:
                    canvas = day_plate.copy()
                else:
                    g = _smoothstep(15.15, 15.80, t)
                    canvas = cv2.addWeighted(day_plate, 1.0 - g, gold_plate, g, 0.0)

                # Subtle behind-head studio watermark (only active in Beats 3 & 7)
                if (5.60 <= t < 8.15) or (t >= 15.15):
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                    png_back = pg.screenshot(type="png", omit_background=True, animations="disabled")
                    ov_back = cv2.imdecode(np.frombuffer(png_back, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_back)

                # Dynamic Cove Gallery Prints (with solid limestone offset shadow!)
                if t < 3.70:
                    p1 = _back_out(t / 0.42)
                    canvas = paste_cove_print(canvas, cover_fit(clips["meme"].get(ufi), 460, 290), 560, int(230 + (1.0 - p1) * 56), 460, 290, radius=20, angle=2.2, border_w=4, shadow_off=12, label="VIRAL REEL")
                elif 3.70 <= t < 5.60:
                    # Freeze Chacha frame pinned on left plaster wall beside right verdict slab
                    canvas = paste_cove_print(canvas, cover_fit(clips["meme"].get(32), 444, 286), 54, 236, 444, 286, radius=18, angle=-2.0, border_w=4, shadow_off=11, label="JAN 2026")
                elif 5.60 <= t < 8.15:
                    lt = int((t - 5.60) * FPS)
                    canvas = paste_cove_print(canvas, cover_fit(clips["meme"].get(lt), 460, 258), 310, 566, 460, 258, radius=18, angle=-1.4, border_w=4, shadow_off=10)
                elif 10.05 <= t < 12.15:
                    lt = int((t - 10.05) * FPS)
                    qw, qh, gap = 472, 266, 28
                    canvas = paste_cove_print(canvas, cover_fit(clips["tech"].get(lt), qw, qh), 54, 246, qw, qh, radius=16, border_w=3, shadow_off=9, label="TECH")
                    canvas = paste_cove_print(canvas, cover_fit(clips["news"].get(lt), qw, qh), 54 + qw + gap, 246, qw, qh, radius=16, border_w=3, shadow_off=9, label="NEWS")
                    canvas = paste_cove_print(canvas, cover_fit(clips["cricket"].get(lt), qw, qh), 54, 246 + qh + gap, qw, qh, radius=16, border_w=3, shadow_off=9, label="CRICKET")
                    canvas = paste_cove_print(canvas, cover_fit(clips["memes"].get(lt), qw, qh), 54 + qw + gap, 246 + qh + gap, qw, qh, radius=16, border_w=3, shadow_off=9, label="MEMES")
                elif 12.15 <= t < 15.15:
                    if t < 13.06:
                        bfr, px, lbl, ang = clips["tech"].get(int((t - 12.15) * FPS)), 60, "TECH", -1.2
                    elif t < 13.64:
                        bfr, px, lbl, ang = clips["news"].get(int((t - 13.06) * FPS)), 160, "NEWS", 1.2
                    elif t < 14.24:
                        bfr, px, lbl, ang = clips["cricket"].get(int((t - 13.64) * FPS)), 60, "CRICKET", -1.0
                    else:
                        bfr, px, lbl, ang = clips["memes"].get(int((t - 14.24) * FPS)), 160, "MEMES", 1.0
                    canvas = paste_cove_print(canvas, cover_fit(bfr, 860, 456), px, 356, 860, 456, radius=22, angle=ang, border_w=4, shadow_off=12, label=lbl)

                # Z=3 Asymmetric Daylight Cove Speaker Cutout w/ Reactive Wall Cast Shadow
                off_x, zoom = speaker_pose(t)
                m600 = masks[min(ufi, len(masks) - 1)]
                canvas = composite_cove_speaker(canvas, ufr, m600, ex, ey, offset_x=off_x, zoom=zoom)

                # Z=4 Editorial Slabs, Hairline Chrome, CTA & High-Contrast Captions
                pg.evaluate("(t) => { window.__setTime(t); window.__setPass('front'); }", t)
                png_front = pg.screenshot(type="png", omit_background=True, animations="disabled")
                ov_front = cv2.imdecode(np.frombuffer(png_front, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                canvas = blend_bgra(canvas, ov_front)

                ff.stdin.write(canvas.tobytes())
                n += 1
                ufi += 1
                if n % 100 == 0:
                    print(f"[05_daylight_cove] frame {n} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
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
        [1.2, 4.4, 6.8, 9.0, 11.2, 12.6, 13.9, 16.0],
        ["OPEN RIGHT", "CLAIM LEFT", "365D CENTER", "HERO 9S COVE", "PROOF WALL", "TECH SWAP", "CRICKET SWAP", "GOLD FINALE"],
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
