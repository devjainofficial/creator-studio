#!/usr/bin/env python3
"""
04_studio_cutout_motion — Living Studio Worlds & Parallax Glass Proofs (Original v2).

Core visual principles (not a surface clone of external references):
  1. AI Portrait Matting (z=3): silueta.onnx + Guided Filter edge lock + spill cleanup frees
     the speaker from messy room walls into an unbounded 1080x1920 studio volume.
  2. Multi-World Living Studio Backdrops (z=1): Diagonal volumetric light gobos, curved daylight
     cyclorama walls, 3D perspective cyber grids, and shifting room hues synced per beat.
  3. Dynamic Relighting + True Wall Shadow: Speaker key color grade & silhouette rim glow adapt
     automatically per studio world (#7DD3FC slate -> #F59E0B amber -> real cast shadow on
     #F6F3EC daylight cyclorama -> #38BDF8 cyber -> #FFBE0B emerald-gold finale).
  4. Parallax Glass Proof Slabs (z=2 & z=4): Floating 3D translucent evidence cards, 365-day
     progress beams, giant behind-head watermark typography, off-center cyclorama composition,
     real captured B-roll loops, and adaptive frosted mono captions (y=1604).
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
OV_DIR = RUN / "work/ov_living_studio_04"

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


def _gobo_mask(angle_deg: float, bands: int = 4, blur_k: int = 81) -> np.ndarray:
    """Soft architectural window blind / diagonal studio light-ray gobo mask."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rad = np.deg2rad(angle_deg)
    proj = (xx * np.cos(rad) + yy * np.sin(rad)) / 360.0
    wave = np.sin(proj * np.pi * bands)
    mask = np.clip((wave - 0.15) * 1.4, 0.0, 1.0)
    # Taper gobo fade toward edges so center/upper diagonal reads softly
    fade = np.exp(-(((xx - W * 0.45) / (W * 0.65)) ** 2 + ((yy - H * 0.35) / (H * 0.55)) ** 2))
    m = cv2.GaussianBlur(mask * fade, (blur_k, blur_k), 0)
    return m[..., None]


def build_living_worlds() -> tuple[dict[str, np.ndarray], list[dict]]:
    """Pre-render 5 distinct volumetric studio backdrops instead of one static gradient."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    gobo = _gobo_mask(-32.0, bands=3, blur_k=101)

    def make_radial(cx: float, cy: float, rx: float, ry: float, p: float = 1.65) -> np.ndarray:
        d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        return np.exp(-p * (d ** 2))[..., None]

    # World A: Slate Architectural Loft (Cool #0B0E14 base + #213454 window rays & shoulder key)
    b_slate = np.full((H, W, 3), [20, 14, 11], dtype=np.float32)
    r_s1 = make_radial(W * 0.50, H * 0.68, W * 0.62, H * 0.36)
    r_s2 = make_radial(W * 0.50, H * 0.25, W * 0.72, H * 0.30)
    b_slate += r_s1 * np.array([68, 42, 22]) + r_s2 * np.array([50, 30, 18]) + gobo * np.array([48, 34, 20])
    # Faint architectural wall pillar depth verticals
    for px in (180, 540, 900):
        b_slate[:, max(0, px - 2):min(W, px + 2)] += np.array([10, 7, 5], dtype=np.float32)

    # World B: Warm Espresso & Amber Cinema Studio (#120B09 -> #522719 + concentric light rings)
    b_amber = np.full((H, W, 3), [9, 11, 18], dtype=np.float32)
    r_a1 = make_radial(W * 0.50, H * 0.66, W * 0.60, H * 0.35)
    r_a2 = make_radial(W * 0.50, H * 0.28, W * 0.65, H * 0.26)
    b_amber += r_a1 * np.array([22, 46, 86]) + r_a2 * np.array([26, 48, 92]) + gobo * np.array([16, 36, 62])
    amb_u8 = np.clip(b_amber, 0, 255).astype(np.uint8)
    for rr in (280, 440, 620):
        cv2.circle(amb_u8, (W // 2, 560), rr, (32, 42, 68), 2, cv2.LINE_AA)
    b_amber = amb_u8.astype(np.float32)

    # World C: Sunlit Warm Stone Cyclorama (#F6F3EC -> #E2D9C6 cove horizon + silky softbox)
    cove = np.clip((yy - H * 0.68) / (H * 0.32), 0.0, 1.0)
    floor_curve = np.exp(-(((yy - H * 0.78) / 160.0) ** 2))[..., None]
    softbox = make_radial(W * 0.72, H * 0.28, W * 0.98, H * 0.80, 0.85)
    b_cyclo = np.full((H, W, 3), [230, 237, 241], dtype=np.float32)  # Unclipped warm stone BGR
    b_cyclo -= cove[..., None] * np.array([26, 23, 18])
    b_cyclo -= floor_curve * np.array([15, 14, 11])
    b_cyclo += softbox * np.array([8, 8, 7])

    # World D: Cyber Midnight Indigo Perspective Stage (#070B18 -> #162447 + wireframe floor)
    b_cyber = np.full((H, W, 3), [24, 11, 7], dtype=np.float32)
    r_c1 = make_radial(W * 0.50, H * 0.66, W * 0.58, H * 0.36)
    r_c2 = make_radial(W * 0.50, H * 0.28, W * 0.66, H * 0.28)
    b_cyber += r_c1 * np.array([92, 42, 18]) + r_c2 * np.array([104, 48, 20])
    # Draw crisp perspective floor lines receding to horizon (540, 880)
    cyb_u8 = np.clip(b_cyber, 0, 255).astype(np.uint8)
    vx, vy = W // 2, 880
    for fx in range(-900, W + 901, 220):
        cv2.line(cyb_u8, (vx, vy), (fx, H), (75, 42, 22), 1, cv2.LINE_AA)
    for gy in (940, 1020, 1140, 1300, 1520, 1780):
        cv2.line(cyb_u8, (0, gy), (W, gy), (62, 36, 18), 1, cv2.LINE_AA)
    b_cyber = cyb_u8.astype(np.float32)

    # World E: Emerald-Gold Finale Studio (#061412 -> #134E4A + warm #FFBE0B upper glow)
    b_fin = np.full((H, W, 3), [18, 20, 6], dtype=np.float32)
    r_f1 = make_radial(W * 0.50, H * 0.64, W * 0.60, H * 0.36)
    r_f2 = make_radial(W * 0.50, H * 0.23, W * 0.52, H * 0.22, 2.0)
    b_fin += r_f1 * np.array([62, 72, 18]) + r_f2 * np.array([28, 72, 92]) + gobo * np.array([24, 34, 22])

    worlds = {
        "slate": np.clip(b_slate, 0, 255).astype(np.uint8),
        "amber": np.clip(b_amber, 0, 255).astype(np.uint8),
        "cyclo": np.clip(b_cyclo, 0, 255).astype(np.uint8),
        "cyber": np.clip(b_cyber, 0, 255).astype(np.uint8),
        "finale": np.clip(b_fin, 0, 255).astype(np.uint8),
    }

    rng = np.random.default_rng(77)
    particles = [
        {
            "x": float(rng.uniform(40, W - 40)),
            "y": float(rng.uniform(40, H - 40)),
            "r": float(rng.uniform(1.3, 3.0)),
            "vy": float(rng.uniform(-18.0, -6.0)),
            "vx": float(rng.uniform(-5.0, 5.0)),
            "a": float(rng.uniform(0.18, 0.52)),
        }
        for _ in range(36)
    ]
    return worlds, particles


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def sample_world(worlds: dict[str, np.ndarray], particles: list[dict], t: float) -> tuple[np.ndarray, dict]:
    """Return active backdrop image (with smooth world crossfade) and light-matching parameters."""
    if t < 3.70:
        w = worlds["slate"].copy()
        cfg = {"grade": "cool", "rim": (250, 210, 125), "bokeh": (250, 215, 160), "dark_bg": True, "shadow": False}
    elif t < 3.94:
        k = _smoothstep(3.70, 3.94, t)
        w = cv2.addWeighted(worlds["slate"], 1.0 - k, worlds["amber"], k, 0.0)
        cfg = {"grade": "amber", "rim": (80, 175, 245), "bokeh": (120, 200, 255), "dark_bg": True, "shadow": False}
    elif t < 8.15:
        w = worlds["amber"].copy()
        cfg = {"grade": "amber", "rim": (80, 175, 245), "bokeh": (130, 195, 255), "dark_bg": True, "shadow": False}
    elif t < 10.05:
        k = _smoothstep(8.15, 8.23, t)
        w = cv2.addWeighted(worlds["amber"], 1.0 - k, worlds["cyclo"], k, 0.0) if k < 1.0 else worlds["cyclo"].copy()
        cfg = {"grade": "daylight", "rim": (200, 200, 200), "bokeh": (180, 190, 210), "dark_bg": False, "shadow": True}
    elif t < 10.25:
        k = _smoothstep(10.05, 10.25, t)
        w = cv2.addWeighted(worlds["cyclo"], 1.0 - k, worlds["cyber"], k, 0.0)
        cfg = {"grade": "cyber", "rim": (248, 190, 56), "bokeh": (250, 210, 110), "dark_bg": True, "shadow": False}
    elif t < 15.15:
        w = worlds["cyber"].copy()
        cfg = {"grade": "cyber", "rim": (248, 190, 56), "bokeh": (250, 210, 110), "dark_bg": True, "shadow": False}
    elif t < 15.38:
        k = _smoothstep(15.15, 15.38, t)
        w = cv2.addWeighted(worlds["cyber"], 1.0 - k, worlds["finale"], k, 0.0)
        cfg = {"grade": "gold", "rim": (60, 205, 255), "bokeh": (110, 220, 255), "dark_bg": True, "shadow": False}
    else:
        w = worlds["finale"].copy()
        cfg = {"grade": "gold", "rim": (60, 205, 255), "bokeh": (110, 220, 255), "dark_bg": True, "shadow": False}

    if cfg["dark_bg"]:
        bcol = cfg["bokeh"]
        for p in particles:
            px = int((p["x"] + p["vx"] * t) % W)
            py = int((p["y"] + p["vy"] * t) % H)
            a = p["a"] * (0.7 + 0.3 * np.sin(t * 2.4 + p["x"]))
            cv2.circle(w, (px, py), max(1, int(round(p["r"]))), (int(bcol[0] * a), int(bcol[1] * a), int(bcol[2] * a)), -1, cv2.LINE_AA)
    return w, cfg


def paste_glass_card(
    canvas: np.ndarray, fr: np.ndarray, x: int, y: int, w: int, h: int,
    radius: int = 22, angle: float = 0.0, accent_bgr=(248, 190, 56), border_a: float = 0.38,
) -> np.ndarray:
    """Floating frosted-bezel proof card with specular rim & ambient shadow."""
    resized = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
    pad = 44
    cw, ch = w + pad * 2, h + pad * 2
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([pad - 6, pad + 10, pad + w + 6, pad + h + 20], radius=radius + 4, fill=(0, 0, 0, 128))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    vid = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)).convert("RGBA")
    vid.putalpha(m)
    im.paste(vid, (pad, pad), vid)
    if border_a > 0:
        brgb = (accent_bgr[2], accent_bgr[1], accent_bgr[0], int(255 * border_a))
        d.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=radius, outline=brgb, width=3)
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
    ex: float, ey: float, cfg: dict, zoom: float = 1.0, offset_x: int = 0,
) -> np.ndarray:
    """
    True dynamic light-matched speaker cutout:
      - Eye-line horizontally stabilized around (540 + offset_x)
      - Spill decontamination strips room-wall borders cleanly on BOTH dark studios and bright cyclorama
      - Grade & silhouette rim light match active room lighting (ice-cyan, warm-amber, daylight, cyber, gold)
      - Casts a genuine soft wall shadow onto #F6F3EC cyclorama during Beat 4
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
    # Close tiny lower-sleeve cloth fold gaps cleanly while keeping hair/fingers crisp
    kc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    split_y = int(th * 0.66)
    a[split_y:, :] = np.maximum(a[split_y:, :], cv2.morphologyEx(a[split_y:, :], cv2.MORPH_CLOSE, kc))

    # Color decontamination in semi-transparent boundary
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    dil = cv2.dilate(fg, k).astype(np.float32)
    band = ((a > 0.03) & (a < 0.88)).astype(np.float32)[..., None]
    fg_f = fg.astype(np.float32) * (1.0 - band * 0.82) + dil * (band * 0.82)

    grade = cfg["grade"]
    if grade == "cool":
        fg_f[..., 0] = np.clip(fg_f[..., 0] * 1.05 + 3.0, 0, 255)
        fg_f[..., 2] = np.clip(fg_f[..., 2] * 0.96, 0, 255)
    elif grade in ("amber", "gold"):
        fg_f[..., 2] = np.clip(fg_f[..., 2] * 1.06 + 4.0, 0, 255)
        fg_f[..., 0] = np.clip(fg_f[..., 0] * 0.88, 0, 255)
    elif grade == "cyber":
        fg_f[..., 0] = np.clip(fg_f[..., 0] * 1.07 + 4.0, 0, 255)
        fg_f[..., 1] = np.clip(fg_f[..., 1] * 1.02, 0, 255)
        fg_f[..., 2] = np.clip(fg_f[..., 2] * 0.94, 0, 255)
    else:  # daylight cyclorama — crisp neutral contrast lift
        fg_f = np.clip((fg_f - 128.0) * 1.05 + 132.0, 0, 255)

    # Outer edge rim glow (dark studios only; on bright daylight wall, use clean soft cast shadow instead)
    if cfg["dark_bg"]:
        blur_a = cv2.GaussianBlur(a, (9, 9), 0)
        rim = np.clip((a - blur_a) * 1.75, 0.0, 0.55)
        rb, rg, rr = cfg["rim"]
        fg_f[..., 0] = np.clip(fg_f[..., 0] + rim * (rb * 0.42), 0, 255)
        fg_f[..., 1] = np.clip(fg_f[..., 1] + rim * (rg * 0.42), 0, 255)
        fg_f[..., 2] = np.clip(fg_f[..., 2] + rim * (rr * 0.42), 0, 255)

    # Bottom chest vignette feather
    fade_y = np.ones((th, 1), dtype=np.float32)
    fade_rows = 160 if cfg["dark_bg"] else 90
    fade_y[-fade_rows:, 0] = np.linspace(1.0, 0.12 if cfg["dark_bg"] else 0.72, fade_rows, dtype=np.float32)
    if cfg["dark_bg"]:
        lum_fade = np.ones((th, 1, 1), dtype=np.float32)
        lum_fade[-220:, 0, 0] = np.linspace(1.0, 0.48, 220, dtype=np.float32)
        fg_f *= lum_fade
    a = np.clip(a * fade_y, 0.0, 1.0)

    out = canvas.copy()
    # Clip safely when offset_x shifts speaker near right margin
    sx0 = max(0, -dx)
    sy0 = max(0, -dy)
    dx0 = max(0, dx)
    dy0 = max(0, dy)
    sx1 = min(tw, W - dx)
    sy1 = min(th, H - dy)
    if sx1 <= sx0 or sy1 <= sy0:
        return out

    # Real soft directional cast shadow onto bright daylight cyclorama wall
    if cfg["shadow"]:
        sh_a = cv2.GaussianBlur(a, (61, 61), 0) * 0.24
        # Offset cast shadow (-28px left, +16px down) away from upper-right softbox
        sh_shift = np.zeros_like(sh_a)
        sh_shift[16:, :-28] = sh_a[:-16, 28:]
        sub_sh = sh_shift[sy0:sy1, sx0:sx1, None]
        wall = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
        out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(wall * (1.0 - sub_sh), 0, 255).astype(np.uint8)
    else:
        sub_ao = (cv2.GaussianBlur(a, (35, 35), 0)[sy0:sy1, sx0:sx1, None]) * 0.36
        wall = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
        out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(wall * (1.0 - sub_ao), 0, 255).astype(np.uint8)

    sub_fg = fg_f[sy0:sy1, sx0:sx1]
    sub_a = a[sy0:sy1, sx0:sx1, None]
    dst = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
    out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(sub_fg * sub_a + dst * (1.0 - sub_a), 0, 255).astype(np.uint8)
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

:root { --sky:#38BDF8; --ice:#7DD3FC; --amber:#F59E0B; --gold:#FFBE0B; --red:#EF4444; --ink:#141413; --paper:#FAF7F2; }
* { box-sizing:border-box; }
html,body { width:1080px; height:1920px; margin:0; overflow:hidden; background:transparent; font-family:'Inter',sans-serif; color:#F8FAFC; }
.serif { font-family:'Playfair Display',serif; }
.mono { font-family:'JetBrains Mono',monospace; }

#layerBack, #layerFront { position:absolute; inset:0; }

/* Beat 1 (0-3.7s): Glass Loft Chips Behind Cards */
#b1Tag { position:absolute; left:68px; top:112px; display:flex; align-items:center; gap:12px; opacity:0; }
.ch-pill { padding:8px 18px; border-radius:999px; background:rgba(15,23,42,0.78); border:1.5px solid rgba(125,211,252,0.45); color:#E0F2FE; font-size:18px; font-weight:700; letter-spacing:1px; }
#verdictTag { position:absolute; left:666px; top:166px; padding:14px 24px; border-radius:18px; background:rgba(15,23,42,0.90); border:1.5px solid rgba(125,211,252,0.45); box-shadow:0 20px 44px rgba(0,0,0,0.55); transform:rotate(6deg); opacity:0; text-align:center; }

/* Beat 2 (3.7-5.6s): Shatter Verdict Slab (Amber Cinema Studio) */
#amberSlab { position:absolute; left:72px; right:72px; top:236px; border-radius:28px; background:rgba(28,17,14,0.86); border:1.5px solid rgba(245,158,11,0.42); padding:36px 40px; box-shadow:0 30px 70px rgba(0,0,0,0.68); opacity:0; }
.as-top { display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; font-size:18px; color:#FCD34D; letter-spacing:1px; }
.as-q { font-size:58px; font-weight:800; line-height:1.05; letter-spacing:-1.5px; color:#FFF7ED; }
.as-stamp { display:inline-block; margin-top:26px; padding:12px 26px; border-radius:12px; background:rgba(239,68,68,0.18); border:2px solid #F87171; color:#FCA5A5; font-size:26px; font-weight:800; transform:rotate(-2deg); }

/* Beat 3 (5.6-8.15s): 365-Day Reality Progress Beam Slab (Zero macOS Clones) */
#beamSlab { position:absolute; left:64px; right:64px; top:220px; border-radius:28px; background:rgba(24,18,16,0.84); border:1.5px solid rgba(251,146,60,0.38); padding:36px 42px; box-shadow:0 32px 74px rgba(0,0,0,0.72); opacity:0; }
.bm-hdr { display:flex; justify-content:space-between; align-items:center; font-size:20px; color:#FDBA74; margin-bottom:28px; }
.bm-dates { display:flex; justify-content:space-between; align-items:flex-end; margin-bottom:18px; }
.bm-d { font-size:54px; font-weight:800; letter-spacing:-1.5px; color:#FFF7ED; }
.bm-track { width:100%; height:22px; border-radius:999px; background:rgba(255,255,255,0.08); overflow:hidden; position:relative; }
.bm-fill { height:100%; border-radius:999px; background:linear-gradient(90deg,#F97316,#FFBE0B); width:0%; box-shadow:0 0 24px rgba(245,158,11,0.65); }
.bm-sub { margin-top:24px; display:flex; justify-content:space-between; font-size:22px; color:#D6D3D1; }

/* Beat 4 (8.15-10.05s): Asymmetric Daylight Cyclorama Editorial Slabs (Left Col, Speaker Stands on Right!) */
#cycloLeft { position:absolute; left:54px; top:236px; width:472px; opacity:0; }
.cy-kicker { display:inline-block; padding:8px 16px; border-radius:8px; background:#141413; color:#FFBE0B; font-size:17px; font-weight:700; letter-spacing:1.2px; margin-bottom:22px; }
.cy-h1 { font-size:126px; font-weight:700; font-style:italic; line-height:0.90; color:#141413; letter-spacing:-3.5px; margin-bottom:32px; }
.cy-card { padding:30px; border-radius:24px; background:#141413; color:#FAF7F2; box-shadow:12px 12px 0 #D0C7B8; }
.cy-num { font-size:74px; font-weight:800; color:#FFBE0B; line-height:1; letter-spacing:-2px; }
.cy-p { margin-top:12px; font-size:23px; color:#E7E2D8; line-height:1.38; }
.cy-spec { position:absolute; right:54px; top:242px; text-align:right; color:#524E46; font-size:17px; font-weight:700; letter-spacing:1px; line-height:1.6; border-right:3px solid #141413; padding-right:16px; opacity:0; }

/* Beat 5 (10.05-15.15s): Cyber Grid Behind-Head Watermark + Frosted Tag */
#cyberBack { position:absolute; inset:0; opacity:0; }
.cyb-wm { position:absolute; left:0; right:0; top:148px; text-align:center; font-size:210px; font-weight:800; letter-spacing:-6px; line-height:0.86; color:rgba(56,189,248,0.16); pointer-events:none; }
.cyb-tag { position:absolute; left:50%; top:98px; transform:translateX(-50%); padding:10px 26px; border-radius:999px; background:rgba(15,23,42,0.88); border:1.5px solid rgba(56,189,248,0.60); color:#7DD3FC; font-size:22px; font-weight:700; box-shadow:0 0 30px rgba(56,189,248,0.28); }
.cyb-title { position:absolute; left:50%; top:766px; transform:translateX(-50%); font-size:32px; font-weight:800; color:#F8FAFC; background:rgba(7,11,24,0.82); padding:10px 24px; border-radius:14px; border:1px solid rgba(255,255,255,0.14); white-space:nowrap; }

/* Beat 6 (15.15-16.83s): Gold-Emerald Verdict Beacon */
#verdictHalo { position:absolute; left:50%; top:180px; width:440px; height:440px; margin-left:-220px; border-radius:50%; border:2px dashed rgba(255,190,11,0.38); box-shadow:0 0 70px rgba(255,190,11,0.14); opacity:0; }
#verdictBeacon { position:absolute; left:50%; top:336px; transform:translateX(-50%); padding:20px 36px 20px 44px; border-radius:999px; background:rgba(6,24,20,0.94); border:2px solid rgba(255,190,11,0.72); box-shadow:0 24px 64px rgba(255,190,11,0.32); display:flex; align-items:center; gap:26px; opacity:0; white-space:nowrap; }
.vb-kw { font-size:48px; font-weight:800; color:#FAF7F2; letter-spacing:-0.5px; }
.vb-go { padding:11px 26px; border-radius:999px; background:#FFBE0B; color:#141413; font-size:38px; font-weight:800; box-shadow:0 0 28px rgba(255,190,11,0.55); }

/* Adaptive Frosted Chest Caption Pill (y=1604 safe chest zone!) */
#capWrap { position:absolute; left:64px; right:64px; top:1604px; display:flex; justify-content:center; }
#capPill { padding:14px 28px; border-radius:16px; background:rgba(20,24,32,0.74); backdrop-filter:blur(12px); border:1px solid rgba(255,255,255,0.16); box-shadow:0 12px 30px rgba(0,0,0,0.42); font-size:38px; font-weight:500; color:#F8FAFC; text-align:center; opacity:0; }
#capPill.day { background:rgba(20,20,19,0.92); color:#FAF7F2; border-color:rgba(20,20,19,0.95); }
.cw { display:inline-block; margin:0 5px; }
.cw.on { color:#7DD3FC; font-weight:700; }
#capPill.amber .cw.on { color:#FBBF24; }
#capPill.day .cw.on { color:#FFBE0B; }
#capPill.gold .cw.on { color:#FFBE0B; }
</style></head><body>
<div id="layerBack">
  <div id="amberSlab">
    <div class="as-top mono"><span>ARCHIVE · JAN 2026</span><span>VIRAL CLAIM #01</span></div>
    <div class="as-q serif">“’26 mein toh<br>duniya khatam hai.”</div>
    <div class="as-stamp mono">VERDICT: ZERO SLOWDOWN ✓</div>
  </div>

  <div id="beamSlab">
    <div class="bm-hdr mono"><span>YEAR PROGRESSION</span><span>DAY <span id="dayCounter">001</span> / 365</span></div>
    <div class="bm-dates"><span class="bm-d">JAN 01</span><span style="font-size:34px;color:#F59E0B">→</span><span class="bm-d" style="color:#FFBE0B">DEC 30</span></div>
    <div class="bm-track"><div class="bm-fill" id="bmFill"></div></div>
    <div class="bm-sub mono"><span>Predictions faded</span><span style="color:#FCD34D">Builders stayed online</span></div>
  </div>

  <div id="cyberBack">
    <div class="cyb-wm" id="cybWm">TECH</div>
    <div class="cyb-tag mono" id="cybTag">RECEIPT 01/04 · TECH</div>
    <div class="cyb-title" id="cybTitle">Mashable · iPhone Duo → GPT-6</div>
  </div>
</div>

<div id="layerFront">
  <div id="b1Tag"><div class="ch-pill mono">● STUDIO · 2026 REWIND</div></div>
  <div id="verdictTag">
    <div class="mono" style="font-size:17px;color:#94A3B8">JAN REEL</div>
    <div style="font-size:30px;font-weight:800;color:#7DD3FC">100% WRONG</div>
  </div>

  <div id="cycloLeft">
    <div class="cy-kicker mono">PERSPECTIVE SHIFT</div>
    <div class="cy-h1 serif">Look<br>Back.</div>
    <div class="cy-card">
      <div class="cy-num mono">365d</div>
      <div class="cy-p">Sab wahin the — par poora saal non-stop ship hota raha.</div>
    </div>
  </div>
  <div id="cySpec" class="cy-spec mono">STUDIO COVE · BRIGHT RESET<br>JAN 01 — DEC 30, 2026</div>

  <div id="verdictHalo"></div>
  <div id="verdictBeacon">
    <span class="vb-kw">NOTHING STOPS</span>
    <span class="vb-go mono">2027 →</span>
  </div>

  <div id="capWrap"><div id="capPill" class="mono"></div></div>
</div>

<script>
const CHUNKS = __CHUNKS__;
const backOut = t => { const c1=1.70158, c3=c1+1; t=Math.max(0,Math.min(1,t)); return 1 + c3*Math.pow(t-1,3) + c1*Math.pow(t-1,2); };
const expoOut = t => { t=Math.max(0,Math.min(1,t)); return t===1 ? 1 : 1 - Math.pow(2, -10*t); };
const cubicOut = t => { t=Math.max(0,Math.min(1,t)); return 1 - Math.pow(1-t, 3); };

window.__setPass = (mode) => {
  document.getElementById('layerBack').style.display = (mode === 'back') ? 'block' : 'none';
  document.getElementById('layerFront').style.display = (mode === 'front') ? 'block' : 'none';
};

window.__setTime = (t) => {
  // Beat 1 chips (0..3.70s)
  const b1 = document.getElementById('b1Tag');
  const vt = document.getElementById('verdictTag');
  if (t < 3.70) {
    const p = expoOut((t - 0.06) / 0.30);
    b1.style.opacity = Math.min(1, p);
    b1.style.transform = `translateX(${(1-p)*-36}px)`;
    const q = backOut((t - 0.42) / 0.44);
    vt.style.opacity = t > 0.42 ? Math.min(1, q) : 0;
    vt.style.transform = `rotate(6deg) scale(${0.7 + 0.3*q})`;
  } else {
    b1.style.opacity = 0; vt.style.opacity = 0;
  }

  // Beat 2 amber shatter slab (3.70..5.60s)
  const as = document.getElementById('amberSlab');
  if (t >= 3.70 && t < 5.60) {
    const p = backOut((t - 3.70) / 0.44);
    as.style.opacity = Math.min(1, p * 1.4);
    as.style.transform = `translateY(${(1-p)*46}px) scale(${0.92 + 0.08*p})`;
  } else { as.style.opacity = 0; }

  // Beat 3 365-day beam slab (5.60..8.15s)
  const bs = document.getElementById('beamSlab');
  const bf = document.getElementById('bmFill');
  const dc = document.getElementById('dayCounter');
  if (t >= 5.60 && t < 8.15) {
    const p = cubicOut((t - 5.60) / 0.45);
    bs.style.opacity = Math.min(1, p * 1.4);
    bs.style.transform = `translateY(${(1-p)*38}px)`;
    const prog = cubicOut((t - 5.75) / 1.45);
    bf.style.width = `${Math.round(prog * 99)}%`;
    dc.textContent = String(1 + Math.round(prog * 363)).padStart(3, '0');
  } else { bs.style.opacity = 0; }

  // Beat 4 Asymmetric Daylight Cyclorama left slab (8.15..10.05s)
  const cl = document.getElementById('cycloLeft');
  const cs = document.getElementById('cySpec');
  if (t >= 8.15 && t < 10.05) {
    const p = backOut((t - 8.18) / 0.44);
    cl.style.opacity = Math.min(1, p * 1.4);
    cl.style.transform = `translateX(${(1-p)*-48}px)`;
    cs.style.opacity = Math.min(1, p * 1.4);
  } else { cl.style.opacity = 0; cs.style.opacity = 0; }

  // Beat 5 Cyber stage behind-head watermark & receipt tag (10.05..15.15s)
  const cb = document.getElementById('cyberBack');
  const wm = document.getElementById('cybWm');
  const tg = document.getElementById('cybTag');
  const tt = document.getElementById('cybTitle');
  if (t >= 10.05 && t < 15.15) {
    cb.style.opacity = 1;
    let w = '2026', tag = 'YEAR IN REVIEW · 2026', title = 'Everything Moving Non-Stop';
    if (t >= 12.15 && t < 13.06) { w='TECH'; tag='RECEIPT 01/04 · TECH'; title='Mashable · iPhone Duo → GPT-6'; }
    else if (t >= 13.06 && t < 13.64) { w='NEWS'; tag='RECEIPT 02/04 · INDIA'; title='2026 in India · Milestones'; }
    else if (t >= 13.64 && t < 14.24) { w='CRICKET'; tag='RECEIPT 03/04 · SPORTS'; title='T20 World Cup Champions'; }
    else if (t >= 14.24) { w='MEMES'; tag='RECEIPT 04/04 · CULTURE'; title='Google India Top Memes “67”'; }
    wm.textContent = w; tg.textContent = tag; tt.textContent = title;
  } else { cb.style.opacity = 0; }

  // Beat 6 Emerald-Gold Verdict Beacon (15.15..16.83s)
  const vb = document.getElementById('verdictBeacon');
  const vh = document.getElementById('verdictHalo');
  if (t >= 15.15) {
    const p = backOut((t - 15.15) / 0.42);
    vb.style.opacity = Math.min(1, p * 1.4);
    vb.style.transform = `translateX(-50%) scale(${0.62 + 0.38*p})`;
    vh.style.opacity = Math.min(1, p);
    vh.style.transform = `scale(${0.75 + 0.25*p}) rotate(${(t - 15.15)*22}deg)`;
  } else { vb.style.opacity = 0; vh.style.opacity = 0; }

  // Adaptive Frosted Chest Captions
  const cp = document.getElementById('capPill');
  let modeCls = '';
  if (t >= 3.70 && t < 8.15) modeCls = 'amber';
  else if (t >= 8.15 && t < 10.05) modeCls = 'day';
  else if (t >= 15.15) modeCls = 'gold';
  cp.className = `mono ${modeCls}`;
  const cur = CHUNKS.find(c => t >= c.s && t <= c.e);
  if (cur) {
    cp.style.opacity = 1;
    cp.innerHTML = cur.words.map(w => {
      const on = t >= w.s && t <= w.e + 0.08;
      return `<span class="cw ${on ? 'on' : ''}">${w.w}</span>`;
    }).join('');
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
        add_sfx_at(sfx, sfx_whoosh(0.16, 1780), max(0.0, ct - 0.12), 0.18)
    add_sfx_at(sfx, sfx_pop(360, 860, 0.06), 0.42, 0.18)
    add_sfx_at(sfx, sfx_boom(0.22, 118, 48), 3.72, 0.22)     # Amber claim check
    add_sfx_at(sfx, sfx_pop(340, 820, 0.06), 5.65, 0.18)     # Progress bar kick
    add_sfx_at(sfx, sfx_boom(0.24, 130, 52), 8.15, 0.24)     # Daylight cyclorama flash
    for dt in (12.15, 13.06, 13.64, 14.24):
        add_sfx_at(sfx, sfx_pop(400, 920, 0.05), dt, 0.16)   # Rapid receipt swaps
    add_sfx_at(sfx, sfx_chime(880, 0.58), 15.18, 0.22)       # Gold finale beacon
    mixed = np.tanh((user_aud + sfx) * 1.04)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    save_stereo_wav(out_wav, mixed * (0.89 / peak), mixed * (0.89 / peak))


def make_contact_sheet(mp4: Path, out_jpg: Path, times: list[float], labels: list[str]) -> None:
    cap = cv2.VideoCapture(str(mp4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tw, th = 360, 640
    sheet = np.full((2 * th + 48, 4 * tw + 80, 3), (11, 14, 20), np.uint8)
    for i, ts in enumerate(times[:8]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(ts * fps)))
        ok, fr = cap.read()
        if not ok:
            continue
        cell = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        lbl = f"{ts:.1f}s · {labels[i]}"
        cv2.rectangle(cell, (8, th - 46), (min(tw - 8, 16 + len(lbl) * 11), th - 10), (11, 14, 20), -1)
        cv2.putText(cell, lbl, (14, th - 21), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (56, 189, 248), 2, cv2.LINE_AA)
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
    worlds, particles = build_living_worlds()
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

    def _back_out(u: float) -> float:
        u = min(1.0, max(0.0, u))
        c1 = 1.70158
        return 1.0 + (c1 + 1.0) * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)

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
                canvas, cfg = sample_world(worlds, particles, t)

                # Asymmetric off-center composition in Beat 4 Daylight Cyclorama (8.15..10.05s)
                if 8.15 <= t < 10.05:
                    offset_x = int(round(160 * _smoothstep(8.15, 8.42, t)))
                    zoom = 1.04
                elif 10.05 <= t < 10.28:
                    offset_x = int(round(160 * (1.0 - _smoothstep(10.05, 10.28, t))))
                    zoom = 1.08
                else:
                    offset_x = 0
                    if t < 3.70:
                        zoom = 1.00
                    elif t < 5.60:
                        zoom = 1.06
                    elif t < 8.15:
                        zoom = 1.00
                    elif t < 15.15:
                        zoom = 1.08
                    else:
                        zoom = 1.00

                # Z=2 Behind-Head UI Slabs & Live Proof B-Roll
                if 3.70 <= t < 15.15 and not (8.15 <= t < 10.05):
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                    png_back = pg.screenshot(type="png", omit_background=True, animations="disabled")
                    ov_back = cv2.imdecode(np.frombuffer(png_back, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_back)

                if t < 3.70:
                    p1 = _back_out(t / 0.42)
                    p2 = _back_out((t - 0.12) / 0.42)
                    p3 = _back_out((t - 0.24) / 0.42)
                    canvas = paste_glass_card(canvas, cover_fit(clips["meme"].get(ufi), 600, 250), 240, int(176 + (1.0 - p1) * 70), 600, 250, radius=22, angle=-1.8, accent_bgr=(252, 211, 125))
                    if t >= 0.12:
                        canvas = paste_glass_card(canvas, cover_fit(clips["tech"].get(ufi), 570, 236), 255, int(442 + (1.0 - p2) * 70), 570, 236, radius=22, angle=1.5, accent_bgr=(248, 190, 56))
                    if t >= 0.24:
                        canvas = paste_glass_card(canvas, cover_fit(clips["memes"].get(ufi), 540, 224), 270, int(694 + (1.0 - p3) * 70), 540, 224, radius=22, angle=-1.0, accent_bgr=(140, 210, 255))
                elif 5.60 <= t < 8.15:
                    # Subtle live thumbnail preview integrated inside amber beam slab!
                    lt = int((t - 5.60) * FPS)
                    canvas = paste_glass_card(canvas, cover_fit(clips["meme"].get(lt), 460, 250), 310, 594, 460, 250, radius=20, angle=-1.2, accent_bgr=(11, 158, 245))
                elif 10.05 <= t < 15.15:
                    lt = int((t - 10.05) * FPS)
                    if t < 12.15:
                        qw, qh, gap = 370, 220, 20
                        canvas = paste_glass_card(canvas, cover_fit(clips["tech"].get(lt), qw, qh), 160, 276, qw, qh, radius=18, accent_bgr=(248, 190, 56))
                        canvas = paste_glass_card(canvas, cover_fit(clips["news"].get(lt), qw, qh), 160 + qw + gap, 276, qw, qh, radius=18, accent_bgr=(248, 190, 56))
                        canvas = paste_glass_card(canvas, cover_fit(clips["cricket"].get(lt), qw, qh), 160, 276 + qh + gap, qw, qh, radius=18, accent_bgr=(11, 190, 255))
                        canvas = paste_glass_card(canvas, cover_fit(clips["memes"].get(lt), qw, qh), 160 + qw + gap, 276 + qh + gap, qw, qh, radius=18, accent_bgr=(11, 190, 255))
                    else:
                        if t < 13.06:
                            bfr, ab = clips["tech"].get(int((t - 12.15) * FPS)), (248, 190, 56)
                        elif t < 13.64:
                            bfr, ab = clips["news"].get(int((t - 13.06) * FPS)), (140, 210, 255)
                        elif t < 14.24:
                            bfr, ab = clips["cricket"].get(int((t - 13.64) * FPS)), (11, 190, 255)
                        else:
                            bfr, ab = clips["memes"].get(int((t - 14.24) * FPS)), (166, 121, 242)
                        canvas = paste_glass_card(canvas, cover_fit(bfr, 840, 440), 120, 300, 840, 440, radius=26, angle=-1.0, accent_bgr=ab)

                # Z=3 Light-Matched Dynamic Speaker Cutout (shifts +160px right inside Beat 4 Cyclorama!)
                m600 = masks[min(ufi, len(masks) - 1)]
                canvas = composite_speaker_cutout(canvas, ufr, m600, ex, ey, cfg, zoom=zoom, offset_x=offset_x)

                # Z=4 Foreground Accents, Left Cyclorama Proof Slabs, Finale Beacon & Adaptive Chest Captions
                pg.evaluate("(t) => { window.__setTime(t); window.__setPass('front'); }", t)
                png_front = pg.screenshot(type="png", omit_background=True, animations="disabled")
                ov_front = cv2.imdecode(np.frombuffer(png_front, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                canvas = blend_bgra(canvas, ov_front)

                ff.stdin.write(canvas.tobytes())
                n += 1
                ufi += 1
                if n % 100 == 0:
                    print(f"[04_living_studio] frame {n} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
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
        [1.2, 4.4, 6.8, 9.0, 11.2, 12.6, 14.6, 16.0],
        ["SLATE LOFT", "AMBER SLAB", "365D BEAM", "DAYLIGHT CYCLO", "CYBER 4-GRID", "CYBER TECH", "CYBER MEME", "GOLD FINALE"],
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
