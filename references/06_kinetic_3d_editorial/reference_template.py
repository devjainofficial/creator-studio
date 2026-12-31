#!/usr/bin/env python3
"""
06_kinetic_3d_editorial — Conviction Breathing 3D & Spiral Typography Template.

Demonstrates the `kinetic-3d-director` design skill on real talking-head footage:
  - Beat 1 (0.00-2.45s):  RAW CONVICTION HOOK — full-frame graded talking-head + diagonal arc ribbon
  - Beat 2 (2.45-5.55s):  3D MEME TAKEOVER — live Three.js WebGL2 ochre rings & glass planes +
                          original viral Chacha clip tilted in 3D + SVG golden spiral <textPath>
  - Beat 3 (5.55-8.15s):  CUTOUT BRIDGE — silueta.onnx Mineral Slate studio cutout (+140px) +
                          tilted JAN->DEC dial + staggered shoulder kinetic cluster
  - Beat 4 (8.15-11.85s): BESPOKE 3D ART TAKEOVER — generated Mineral Slate & Ochre astrolabe
                          sculpture + live Three.js orbital particles + dual S-wave <textPath> ribbons
  - Beat 5 (11.85-15.15s):DAYLIGHT RESET (Sandstone & Cobalt #F2EDE3/#2857A4) — 3D perspective carousel
                          of REAL researched 2026 web captures + corner-orbiting italic proof stamps
  - Beat 6 (15.15-16.83s):CONVICTION FINALE — centered cutout + rotating Three.js 3D brass halo +
                          SVG circular crown arc caption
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
RUN = Path("/home/antigravity/raw-video-studio/ref_06_run")
CLEAN_MP4 = EP / "work/clean_cut_1200.mp4"
FACE_JSON = EP / "work/face_stats.json"
MASKS_NPY = Path("/home/antigravity/raw-video-studio/ref_04_run/work/masks_600.npy")
SILUETA_ONNX = Path("/home/antigravity/raw-video-studio/models/silueta.onnx")
ASTROLABE_JPG = RUN / "assets/astrolabe.jpg"
BR = EP / "broll"
MEME_MP4 = EP / "broll_v2/hook_meme_clean.mp4"

OUT_MP4 = Path("/home/antigravity/raw-video-studio/references/06_kinetic_3d_editorial/sample_output.mp4")
OUT_SHEET = Path("/home/antigravity/creator-studio/references/06_kinetic_3d_editorial/contact_sheet.jpg")
OV_DIR = RUN / "work/ov_kinetic_06"

CUT_TIMES = [2.45, 5.55, 8.15, 11.85, 12.82, 13.52, 14.22, 15.15]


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
    idxs = list(range(0, n, 2))
    if idxs[-1] != n - 1:
        idxs.append(n - 1)
    for i in idxs:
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


def eye_crop(fr: np.ndarray, tw: int, th: int, ex: float, ey: float, zoom: float = 1.08, ty: float = 0.40) -> np.ndarray:
    sh, sw = fr.shape[:2]
    if (tw / th) < (sw / sh):
        ch_b = sh
        cw_b = sh * (tw / th)
    else:
        cw_b = sw
        ch_b = sw * (th / tw)
    cw = max(240, int(round(cw_b / zoom)))
    ch = max(240, int(round(ch_b / zoom)))
    x0 = max(0, min(sw - cw, int(round(ex - 0.50 * cw))))
    y0 = max(0, min(sh - ch, int(round(ey - ty * ch))))
    return cv2.resize(fr[y0:y0 + ch, x0:x0 + cw], (tw, th), interpolation=cv2.INTER_CUBIC)


def _smoothstep(e0: float, e1: float, x: float) -> float:
    u = min(1.0, max(0.0, (x - e0) / max(1e-6, e1 - e0)))
    return u * u * (3.0 - 2.0 * u)


def _back_out(u: float) -> float:
    u = min(1.0, max(0.0, u))
    c1 = 1.50158
    return 1.0 + (c1 + 1.0) * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)


def build_backdrops() -> tuple[np.ndarray, np.ndarray]:
    """OLED-safe Mineral Slate (#151921->#202734) & Sandstone Daylight (#F2EDE3->#E4DCCC) plates."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rng = np.random.default_rng(606)
    grain = rng.normal(0.0, 1.8, (H, W, 1)).astype(np.float32)

    # Dark ground: Mineral Slate & Ochre radial halo (zero harsh #000000!)
    d = np.sqrt(((xx - W * 0.50) / (W * 0.68)) ** 2 + ((yy - H * 0.48) / (H * 0.46)) ** 2)
    glow = np.exp(-1.55 * (d ** 2))[..., None]
    dark = np.full((H, W, 3), [33, 25, 21], dtype=np.float32)  # BGR #151921
    dark += glow * np.array([28, 22, 16])  # Lift softly toward #202734 + faint warm hint
    # Soft corner ochre rim lift
    d2 = np.sqrt(((xx - W * 0.85) / (W * 0.70)) ** 2 + ((yy - H * 0.16) / (H * 0.35)) ** 2)
    dark += np.exp(-1.9 * (d2 ** 2))[..., None] * np.array([4, 16, 26])
    dark += grain

    # Light ground: Sandstone & Cobalt daylight reset (#F2EDE3 -> #E4DCCC + fine drafting grid)
    cove = np.clip((yy - H * 0.68) / (H * 0.32), 0.0, 1.0)[..., None]
    light = np.full((H, W, 3), [227, 237, 242], dtype=np.float32)  # BGR #F2EDE3
    light -= cove * np.array([23, 17, 14])
    light += grain
    lu8 = np.clip(light, 0, 255).astype(np.uint8)
    for gx in range(90, W, 180):
        lu8[:, gx:gx + 1] = np.clip(lu8[:, gx:gx + 1].astype(np.int16) - 9, 0, 255).astype(np.uint8)
    for gy in range(180, H, 180):
        lu8[gy:gy + 1, :] = np.clip(lu8[gy:gy + 1, :].astype(np.int16) - 9, 0, 255).astype(np.uint8)

    return np.clip(dark, 0, 255).astype(np.uint8), lu8


def grade_raw_cinema(bgr: np.ndarray) -> np.ndarray:
    """Warm Mineral Slate cinematic grade on raw hook (kills harsh phone highlights, adds soft vignette)."""
    f = bgr.astype(np.float32)
    # Slight S-contrast & lifted shadow floor (never clips to pure #000)
    f = np.clip((f - 128.0) * 1.06 + 124.0, 14.0, 244.0)
    # Cool slate shadows, gentle warm skin midtones
    lum = (0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2]) / 255.0
    sh = np.clip(1.0 - lum * 1.6, 0.0, 1.0)[..., None]
    f += sh * np.array([10.0, 3.0, -4.0])
    f[..., 2] = np.clip(f[..., 2] * 1.03, 0, 246)
    # Soft bottom & top legibility gradient for arc captions (keeps face crystal clear!)
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    bot_fade = 1.0 - 0.56 * np.clip((yy - 0.58) / 0.42, 0.0, 1.0) ** 1.3
    top_fade = 1.0 - 0.24 * np.clip((0.18 - yy) / 0.18, 0.0, 1.0) ** 1.5
    f *= (bot_fade * top_fade)
    return np.clip(f, 0, 255).astype(np.uint8)


def paste_perspective_card(
    canvas: np.ndarray, fr: np.ndarray, cx: int, cy: int, w: int, h: int,
    tilt_y_deg: float = 0.0, tilt_x_deg: float = 0.0, roll_deg: float = 0.0,
    border_bgr=(66, 162, 221), border_w: int = 4, radius: int = 22,
    alpha_mult: float = 1.0, source_label: str | None = None, dark_card: bool = True,
) -> np.ndarray:
    """True homography 3D-tilted rounded media card with cast shadow & optional flush SOURCE chip."""
    resized = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
    if source_label:
        lx, ly = 18, 18
        tw_est = 24 + len(source_label) * 11
        bg_c = (27, 25, 21) if dark_card else (34, 27, 24)
        tx_c = (66, 162, 221) if dark_card else (235, 242, 245)
        cv2.rectangle(resized, (lx, ly), (min(w - 18, lx + tw_est), ly + 36), bg_c, -1)
        cv2.putText(resized, source_label, (lx + 11, ly + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.52, tx_c, 2, cv2.LINE_AA)

    pad = 16
    im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    vid = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)).convert("RGBA")
    vid.putalpha(m)
    im.paste(vid, (pad, pad), vid)
    d = ImageDraw.Draw(im)
    if border_w > 0:
        d.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=radius,
                            outline=(border_bgr[2], border_bgr[1], border_bgr[0], 220), width=border_w)
    src = np.array(im)  # RGBA
    sh, sw = src.shape[:2]

    # Build simple 3D perspective quad around center
    rx = np.deg2rad(tilt_x_deg)
    ry = np.deg2rad(tilt_y_deg)
    rz = np.deg2rad(roll_deg)
    focal = 1500.0
    pts3 = np.array([
        [-sw / 2, -sh / 2, 0],
        [sw / 2, -sh / 2, 0],
        [sw / 2, sh / 2, 0],
        [-sw / 2, sh / 2, 0],
    ], dtype=np.float32)
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]], dtype=np.float32)
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]], dtype=np.float32)
    Rz = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]], dtype=np.float32)
    rot = Rz @ Ry @ Rx
    pts_t = pts3 @ rot.T
    proj = []
    for x3, y3, z3 in pts_t:
        s = focal / max(300.0, focal - z3)
        proj.append([cx + x3 * s, cy + y3 * s])
    dst_pts = np.array(proj, dtype=np.float32)
    src_pts = np.array([[0, 0], [sw, 0], [sw, sh], [0, sh]], dtype=np.float32)

    # Bounding box clip
    x0 = max(0, int(np.floor(dst_pts[:, 0].min())) - 40)
    y0 = max(0, int(np.floor(dst_pts[:, 1].min())) - 40)
    x1 = min(W, int(np.ceil(dst_pts[:, 0].max())) + 40)
    y1 = min(H, int(np.ceil(dst_pts[:, 1].max())) + 40)
    if x1 <= x0 or y1 <= y0:
        return canvas

    local_dst = dst_pts - np.array([x0, y0], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src_pts, local_dst)
    warped = cv2.warpPerspective(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    # Soft drop shadow behind warped card
    sh_alpha = cv2.GaussianBlur(warped[:, :, 3].astype(np.float32) / 255.0, (41, 41), 0)
    sh_shift = np.zeros_like(sh_alpha)
    sh_shift[18:, 10:] = sh_alpha[:-18, :-10]
    sh_strength = (0.48 if dark_card else 0.22) * alpha_mult

    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    roi *= (1.0 - sh_shift[..., None] * sh_strength)
    wa = (warped[:, :, 3:4].astype(np.float32) / 255.0) * alpha_mult
    wbgr = warped[:, :, [2, 1, 0]].astype(np.float32)
    canvas[y0:y1, x0:x1] = np.clip(wbgr * wa + roi * (1.0 - wa), 0, 255).astype(np.uint8)
    return canvas


def composite_slate_speaker(
    canvas: np.ndarray, ufr: np.ndarray, mask600: np.ndarray,
    ex: float, ey: float, offset_x: int = 0, zoom: float = 1.0,
) -> np.ndarray:
    """Mineral Slate & Ochre studio-relit speaker cutout (cool cyan-left / warm ochre-right rim)."""
    sh, sw = ufr.shape[:2]
    alpha1200 = cv2.resize(mask600.astype(np.float32) / 255.0, (sw, sh), interpolation=cv2.INTER_LINEAR)
    alpha1200[:8, :] *= np.linspace(0.0, 1.0, 8, dtype=np.float32)[:, None]

    cw = max(860, int(round(sw / zoom)))
    x0 = max(0, min(sw - cw, int(round(ex - 0.50 * cw))))
    ch = cw
    tw, th = 930, 930
    dy = H - th  # 990
    dx = ((W - tw) // 2) + offset_x

    fg = cv2.resize(ufr[0:ch, x0:x0 + cw], (tw, th), interpolation=cv2.INTER_CUBIC)
    a = cv2.resize(alpha1200[0:ch, x0:x0 + cw], (tw, th), interpolation=cv2.INTER_CUBIC)
    kc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    split_y = int(th * 0.66)
    a[split_y:, :] = np.maximum(a[split_y:, :], cv2.morphologyEx(a[split_y:, :], cv2.MORPH_CLOSE, kc))

    # Color decontamination
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    dil = cv2.dilate(fg, k).astype(np.float32)
    band = ((a > 0.03) & (a < 0.88)).astype(np.float32)[..., None]
    fg_f = fg.astype(np.float32) * (1.0 - band * 0.84) + dil * (band * 0.84)

    # Anti-halation mineral slate & subtle warm skin match
    fg_f = np.clip((fg_f - 128.0) * 1.04 + 126.0, 14.0, 242.0)
    fg_f[..., 0] = np.clip(fg_f[..., 0] * 1.02 + 2.0, 0, 245)
    fg_f[..., 2] = np.clip(fg_f[..., 2] * 1.03, 0, 245)

    # Directional dual rim light: cool #6BA8C9 left, warm #DDA242 right
    blur_a = cv2.GaussianBlur(a, (9, 9), 0)
    rim = np.clip((a - blur_a) * 1.8, 0.0, 0.56)
    gx = np.linspace(0.0, 1.0, tw, dtype=np.float32)[None, :]
    fg_f[..., 0] = np.clip(fg_f[..., 0] + rim * ((1.0 - gx) * 95.0 + gx * 26.0), 0, 250)
    fg_f[..., 1] = np.clip(fg_f[..., 1] + rim * ((1.0 - gx) * 68.0 + gx * 66.0), 0, 250)
    fg_f[..., 2] = np.clip(fg_f[..., 2] + rim * ((1.0 - gx) * 38.0 + gx * 98.0), 0, 250)

    # Smooth chest floor vignette
    fade_y = np.ones((th, 1), dtype=np.float32)
    fade_y[-170:, 0] = np.linspace(1.0, 0.14, 170, dtype=np.float32)
    lum_fade = np.ones((th, 1, 1), dtype=np.float32)
    lum_fade[-220:, 0, 0] = np.linspace(1.0, 0.45, 220, dtype=np.float32)
    fg_f *= lum_fade
    a = np.clip(a * fade_y, 0.0, 1.0)

    out = canvas.copy()
    sx0, sy0 = max(0, -dx), max(0, -dy)
    dx0, dy0 = max(0, dx), max(0, dy)
    sx1, sy1 = min(tw, W - dx), min(th, H - dy)
    if sx1 <= sx0 or sy1 <= sy0:
        return out
    sub_ao = cv2.GaussianBlur(a, (37, 37), 0)[sy0:sy1, sx0:sx1, None] * 0.40
    dst = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
    dst *= (1.0 - sub_ao)
    sub_fg = fg_f[sy0:sy1, sx0:sx1]
    sub_a = a[sy0:sy1, sx0:sx1, None]
    out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(sub_fg * sub_a + dst * (1.0 - sub_a), 0, 255).astype(np.uint8)
    return out


def blend_bgra(dst: np.ndarray, ov: np.ndarray) -> np.ndarray:
    if ov.ndim == 3 and ov.shape[2] == 3:
        return ov
    a = ov[:, :, 3:4].astype(np.float32) / 255.0
    return np.clip(ov[:, :, :3].astype(np.float32) * a + dst.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def build_html() -> str:
    return """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Playfair Display'; font-weight:700; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Playfair Display'; font-weight:700; font-style:italic; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-italic.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:600; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:700; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2') format('woff2'); }

:root {
  --slate:#151921; --surf:#202734; --ivory:#ECEAE3; --muted:#9AA4B4;
  --ochre:#DDA242; --sky:#6BA8C9; --sand:#F2EDE3; --ink:#181B22; --cobalt:#2857A4; --clay:#B24026;
}
* { box-sizing:border-box; }
html,body { width:1080px; height:1920px; margin:0; overflow:hidden; background:transparent; font-family:'Inter',sans-serif; color:var(--ivory); }
.serif { font-family:'Playfair Display',serif; }
.mono { font-family:'JetBrains Mono',monospace; }
#glCanvas { position:absolute; inset:0; width:1080px; height:1920px; }
#layerBack, #layerFront { position:absolute; inset:0; }

/* Subtle editorial corner index */
#hud { position:absolute; left:58px; right:58px; top:68px; display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:700; letter-spacing:1.4px; }
.hud-pill { padding:7px 16px; border-radius:999px; background:rgba(21,25,33,0.68); border:1.5px solid rgba(221,162,66,0.42); color:var(--ivory); }
.hud-pill.day { background:rgba(24,27,34,0.90); border-color:#181B22; color:#F5F2EB; }

/* Beat 1: Raw Hook Diagonal Arc Ribbon */
#b1Wrap { position:absolute; inset:0; opacity:0; }
.b1-sub { font-size:34px; font-weight:700; fill:#ECEAE3; letter-spacing:1.5px; }
.b1-hero { position:absolute; left:68px; top:1410px; transform:rotate(-4.5deg); transform-origin:left center; }
.b1-h1 { font-size:102px; font-weight:700; font-style:italic; line-height:0.94; color:var(--ochre); text-shadow:0 12px 32px rgba(21,25,33,0.88); }
.b1-lead { font-size:34px; font-weight:700; color:var(--ivory); letter-spacing:0.6px; margin-bottom:6px; text-shadow:0 6px 20px rgba(0,0,0,0.82); }

/* Beat 2: Spiral SVG <textPath> wrapping tilted 3D Meme Card */
#b2Wrap { position:absolute; inset:0; opacity:0; }
.spiral-txt { font-family:'Playfair Display',serif; font-style:italic; font-weight:700; font-size:48px; fill:#DDA242; letter-spacing:1px; }
.b2-anchor { position:absolute; left:72px; right:72px; top:1430px; text-align:center; transform:rotate(2deg); }
.b2-a1 { font-size:36px; font-weight:700; color:var(--ivory); }
.b2-a2 { font-size:74px; font-weight:700; font-style:italic; color:var(--ochre); line-height:1.02; margin-top:4px; }

/* Beat 3: Staggered Shoulder Cluster + Floating Glass Dial */
#b3Dial { position:absolute; left:62px; top:208px; width:510px; padding:26px 30px; border-radius:24px; background:rgba(32,39,52,0.82); border:1.5px solid rgba(107,168,201,0.42); box-shadow:0 24px 60px rgba(0,0,0,0.5); opacity:0; transform:rotate(-2.5deg); }
.d-row { display:flex; justify-content:space-between; font-size:17px; color:var(--sky); font-weight:700; letter-spacing:1px; margin-bottom:14px; }
.d-big { font-size:48px; font-weight:800; color:var(--ivory); letter-spacing:-1px; display:flex; justify-content:space-between; align-items:center; }
.d-bar { width:100%; height:14px; border-radius:999px; background:rgba(255,255,255,0.10); margin-top:16px; overflow:hidden; }
.d-fill { width:0%; height:100%; border-radius:999px; background:linear-gradient(90deg,var(--sky),var(--ochre)); }
#b3Cluster { position:absolute; left:62px; top:610px; width:470px; opacity:0; }
.c3-sm { font-size:30px; font-weight:700; color:var(--muted); margin-bottom:4px; }
.c3-xl { font-size:84px; font-weight:700; font-style:italic; color:var(--ochre); line-height:0.92; transform:rotate(-3.5deg); transform-origin:left center; }
.c3-md { font-size:44px; font-weight:800; color:var(--ivory); margin-top:16px; line-height:1.05; }
.c3-tail { font-size:28px; font-weight:600; color:var(--sky); margin-top:14px; transform:rotate(1.5deg); transform-origin:left center; }

/* Beat 4: Dual S-Wave Poster Ribbons around bespoke 3D Astrolabe */
#b4Wrap { position:absolute; inset:0; opacity:0; }
.wave-txt { font-family:'Playfair Display',serif; font-style:italic; font-weight:700; font-size:52px; fill:#ECEAE3; letter-spacing:1.2px; }
.wave-txt-gold { font-family:'Playfair Display',serif; font-style:italic; font-weight:700; font-size:58px; fill:#DDA242; letter-spacing:1.2px; }

/* Beat 5: Sandstone & Cobalt Corner-Orbiting Proof Stamps */
#b5Wrap { position:absolute; inset:0; opacity:0; }
.b5-stamp { position:absolute; font-size:112px; font-weight:700; font-style:italic; line-height:0.9; letter-spacing:-3px; }
.b5-rule { position:absolute; left:64px; right:64px; top:1420px; text-align:center; }
.b5-cap { font-size:44px; font-weight:800; color:var(--ink); transform:rotate(-2deg); display:inline-block; background:#E4DCCC; padding:10px 26px; border-radius:12px; border:2.5px solid #181B22; box-shadow:8px 8px 0 rgba(24,27,34,0.16); }

/* Beat 6: Circular Crown Halo Arc + Asymmetric Finale */
#b6Wrap { position:absolute; inset:0; opacity:0; }
.arc-txt { font-family:'JetBrains Mono',monospace; font-weight:700; font-size:34px; fill:#ECEAE3; letter-spacing:5px; filter:drop-shadow(0 4px 12px rgba(0,0,0,0.85)); }
.b6-bot { position:absolute; left:72px; right:72px; top:1468px; text-align:center; transform:rotate(-2.5deg); }
.b6-sm { font-size:32px; font-weight:700; color:var(--ivory); letter-spacing:1px; text-shadow:0 4px 14px rgba(0,0,0,0.8); }
.b6-xl { font-size:76px; font-weight:700; font-style:italic; color:var(--ochre); line-height:1.0; text-shadow:0 12px 30px rgba(0,0,0,0.82); }
</style></head><body>

<div id="layerBack">
  <canvas id="glCanvas" width="1080" height="1920"></canvas>
  <div id="b3Dial">
    <div class="d-row mono"><span>REALITY CHECK</span><span id="b3Day">DAY 001 / 365</span></div>
    <div class="d-big"><span>JAN 01</span><span style="color:#DDA242;font-size:36px;">→</span><span style="color:#DDA242;">DEC 30</span></div>
    <div class="d-bar"><div class="d-fill" id="b3Fill"></div></div>
  </div>
</div>

<div id="layerFront">
  <div id="hud" class="mono">
    <div class="hud-pill" id="hudL">● RAW HOOK</div>
    <div class="hud-pill" id="hudR">SLATE &amp; OCHRE</div>
  </div>

  <!-- Beat 1: Raw Hook Diagonal Arc Caption -->
  <div id="b1Wrap">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <defs>
        <path id="b1Arc" d="M 60 1378 Q 480 1280 980 1358" />
      </defs>
      <text class="b1-sub mono"><textPath href="#b1Arc" id="b1ArcTxt" startOffset="4%">SAAL KE START MEIN • SAB LOG</textPath></text>
    </svg>
    <div class="b1-hero">
      <div class="b1-lead" id="b1Lead">dekhte hi has rahe the —</div>
      <div class="b1-h1 serif" id="b1Main">ye wali reel</div>
    </div>
  </div>

  <!-- Beat 2: Golden Spiral wrapping 3D tilted meme card -->
  <div id="b2Wrap">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <defs>
        <path id="spiralPath" d="M 105 1170 C 60 760, 120 355, 540 315 C 940 278, 1025 710, 965 1135 C 920 1330, 680 1345, 500 1295" />
      </defs>
      <path d="M 105 1170 C 60 760, 120 355, 540 315 C 940 278, 1025 710, 965 1135" fill="none" stroke="rgba(221,162,66,0.22)" stroke-width="2" stroke-dasharray="10 14"/>
      <text class="spiral-txt"><textPath href="#spiralPath" id="spiralTxt" startOffset="12%">’26 mein toh duniya khatam hai • viral claim •</textPath></text>
    </svg>
    <div class="b2-anchor">
      <div class="b2-a1" id="b2a1">dekh kar has rahe the...</div>
      <div class="b2-a2 serif" id="b2a2">“duniya khatam hai!”</div>
    </div>
  </div>

  <!-- Beat 3: Staggered Shoulder Cluster -->
  <div id="b3Cluster">
    <div class="c3-sm mono">ab aa gaya hai</div>
    <div class="c3-xl serif" id="c3Dec">December</div>
    <div class="c3-md">aur sab log<br>wahin hain.</div>
    <div class="c3-tail mono">sirf dates badli hain ↗</div>
  </div>

  <!-- Beat 4: Dual S-Wave Poster Ribbons around bespoke 3D Astrolabe -->
  <div id="b4Wrap">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <defs>
        <path id="waveTop" d="M 40 290 Q 290 175 540 275 T 1040 245" />
        <path id="waveBot" d="M 40 1560 Q 300 1435 560 1530 T 1040 1485" />
      </defs>
      <text class="wave-txt"><textPath href="#waveTop" id="waveTopTxt" startOffset="4%">par ek baar peeche mud ke dekho...</textPath></text>
      <text class="wave-txt-gold"><textPath href="#waveBot" id="waveBotTxt" startOffset="4%">is saal kitna kuch ho gaya!</textPath></text>
    </svg>
  </div>

  <!-- Beat 5: Sandstone & Cobalt Corner-Orbiting Proof Stamps -->
  <div id="b5Wrap">
    <div class="b5-stamp serif" id="b5Stamp" style="left:60px;top:172px;color:#2857A4;transform:rotate(-4deg);">TECH.</div>
    <div class="b5-rule"><div class="b5-cap mono" id="b5Cap">Mashable · iPhone Duo → GPT-6</div></div>
  </div>

  <!-- Beat 6: Circular Halo Crown Finale -->
  <div id="b6Wrap">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <defs>
        <path id="crownArc" d="M 90 880 A 450 450 0 0 1 990 880" />
      </defs>
      <text class="arc-txt" text-anchor="middle"><textPath href="#crownArc" id="crownTxt" startOffset="50%">• NOTHING STOPS • 2027 •</textPath></text>
    </svg>
    <div class="b6-bot">
      <div class="b6-sm mono">kuch bhi</div>
      <div class="b6-xl serif">ruk nahi raha hai.</div>
    </div>
  </div>
</div>

<script type="module">
import * as THREE from '/vendor/node_modules/three/build/three.module.js';

const canvas = document.getElementById('glCanvas');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setSize(1080, 1920, false);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, 1080/1920, 0.1, 100);
camera.position.set(0, 0.0, 8.2);

scene.add(new THREE.AmbientLight(0x9aa4b4, 0.65));
const keyLight = new THREE.DirectionalLight(0xffe0b2, 2.3);
keyLight.position.set(5, 6, 6);
scene.add(keyLight);
const rimLight = new THREE.PointLight(0x6ba8c9, 26, 30);
rimLight.position.set(-5, -1, 4);
scene.add(rimLight);
const goldLight = new THREE.PointLight(0xdda242, 24, 28);
goldLight.position.set(4, 2, 3);
scene.add(goldLight);

// Beat 2 Group: Orbiting brushed-ochre rings + frosted glass slabs around meme card
const grpMeme = new THREE.Group();
const matBrass = new THREE.MeshPhysicalMaterial({ color: 0xdda242, metalness: 0.72, roughness: 0.28, clearcoat: 0.45 });
const matSlate = new THREE.MeshPhysicalMaterial({ color: 0x6ba8c9, metalness: 0.22, roughness: 0.32, transparent: true, opacity: 0.38 });
const matGlass = new THREE.MeshPhysicalMaterial({ color: 0xeceae3, metalness: 0.05, roughness: 0.18, transparent: true, opacity: 0.14 });

const ringA = new THREE.Mesh(new THREE.TorusGeometry(2.75, 0.07, 20, 120), matBrass);
const ringB = new THREE.Mesh(new THREE.TorusGeometry(3.35, 0.045, 16, 120), matSlate);
const slab1 = new THREE.Mesh(new THREE.BoxGeometry(3.6, 5.1, 0.10), matGlass);
slab1.position.set(-1.3, 0.4, -2.0); slab1.rotation.set(0.18, 0.36, -0.14);
const slab2 = new THREE.Mesh(new THREE.BoxGeometry(2.9, 4.1, 0.08), matGlass);
slab2.position.set(1.5, -0.5, -2.8); slab2.rotation.set(-0.14, -0.40, 0.18);
grpMeme.add(ringA, ringB, slab1, slab2);
// Floating brass orbit beads
const beads = [];
for (let i = 0; i < 8; i++) {
  const b = new THREE.Mesh(new THREE.SphereGeometry(0.10 + (i % 3) * 0.03, 18, 18), matBrass);
  grpMeme.add(b); beads.push(b);
}
scene.add(grpMeme);

// Beat 4 Group: Delicate foreground brass dust + wire arcs over Astrolabe sculpture
const grpAstro = new THREE.Group();
const wireA = new THREE.Mesh(new THREE.TorusGeometry(2.8, 0.025, 12, 100), matBrass);
const wireB = new THREE.Mesh(new THREE.TorusGeometry(3.5, 0.02, 12, 100), matSlate);
grpAstro.add(wireA, wireB);
const motes = [];
for (let i = 0; i < 14; i++) {
  const m = new THREE.Mesh(new THREE.OctahedronGeometry(0.065 + (i % 2) * 0.025), i % 2 === 0 ? matBrass : matSlate);
  grpAstro.add(m); motes.push(m);
}
scene.add(grpAstro);

// Beat 6 Group: Rotating Hero Halo behind Speaker Cutout (upper half centered)
const grpHalo = new THREE.Group();
grpHalo.position.set(0, -0.95, -0.5);
const haloRing = new THREE.Mesh(new THREE.TorusGeometry(2.15, 0.09, 20, 120), matBrass);
const haloInner = new THREE.Mesh(new THREE.TorusGeometry(1.75, 0.035, 16, 120), matSlate);
const haloBeads = [];
for (let i = 0; i < 6; i++) {
  const hb = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 16), matBrass);
  grpHalo.add(hb); haloBeads.push(hb);
}
grpHalo.add(haloRing, haloInner);
scene.add(grpHalo);

const backOut = u => { const c1=1.55, c3=c1+1; u=Math.max(0,Math.min(1,u)); return 1 + c3*Math.pow(u-1,3) + c1*Math.pow(u-1,2); };
const cubicOut = u => { u=Math.max(0,Math.min(1,u)); return 1 - Math.pow(1-u, 3); };

window.__setPass = (mode) => {
  document.getElementById('layerBack').style.display = (mode === 'back') ? 'block' : 'none';
  document.getElementById('layerFront').style.display = (mode === 'front') ? 'block' : 'none';
};

window.__setTime = (t) => {
  // Toggle 3D groups
  grpMeme.visible = (t >= 2.45 && t < 5.55);
  grpAstro.visible = (t >= 8.15 && t < 11.85);
  grpHalo.visible = (t >= 15.15);

  if (grpMeme.visible) {
    const dt = t - 2.45;
    ringA.rotation.set(0.65 + dt * 0.45, dt * 0.55, 0.2);
    ringB.rotation.set(-0.45 - dt * 0.30, 0.5 + dt * 0.42, -0.35);
    slab1.rotation.y = 0.35 + Math.sin(dt * 1.1) * 0.16;
    slab2.rotation.y = -0.38 + Math.cos(dt * 0.9) * 0.16;
    beads.forEach((b, i) => {
      const a = dt * 0.9 + (i / beads.length) * Math.PI * 2;
      b.position.set(Math.cos(a) * 3.1, Math.sin(a * 1.2) * 2.1, Math.sin(a) * 1.8 - 0.5);
    });
    camera.position.set(Math.sin(dt * 0.6) * 0.25, Math.cos(dt * 0.5) * 0.18, 8.2 - dt * 0.22);
    camera.lookAt(0, 0.2, 0);
  } else if (grpAstro.visible) {
    const dt = t - 8.15;
    wireA.rotation.set(1.0 + dt * 0.22, dt * 0.35, 0.3);
    wireB.rotation.set(-0.8 - dt * 0.18, dt * 0.25, -0.4);
    motes.forEach((m, i) => {
      const a = dt * 0.65 + (i / motes.length) * Math.PI * 2;
      m.position.set(Math.cos(a) * (2.6 + (i % 3) * 0.5), Math.sin(a * 0.8 + i) * 3.1, Math.sin(a) * 1.4);
      m.rotation.set(dt + i, dt * 0.7, i);
    });
    camera.position.set(0, 0, 8.0 - dt * 0.15);
    camera.lookAt(0, 0, 0);
  } else if (grpHalo.visible) {
    const dt = t - 15.15;
    haloRing.rotation.set(0.28 + Math.sin(dt * 1.8) * 0.08, dt * 0.65, 0);
    haloInner.rotation.set(-0.22, -dt * 0.85, 0.25);
    haloBeads.forEach((hb, i) => {
      const a = dt * 1.4 + (i / haloBeads.length) * Math.PI * 2;
      hb.position.set(Math.cos(a) * 2.15, Math.sin(a) * 2.15, Math.sin(a) * 0.35);
    });
    camera.position.set(0, 0, 8.4);
    camera.lookAt(0, 0, 0);
  }
  renderer.render(scene, camera);

  // HUD
  const hl = document.getElementById('hudL'), hr = document.getElementById('hudR');
  const isDay = (t >= 11.85 && t < 15.15);
  hl.className = isDay ? 'hud-pill day' : 'hud-pill';
  hr.className = isDay ? 'hud-pill day' : 'hud-pill';
  if (t < 2.45) { hl.textContent = '● RAW HOOK'; hr.textContent = 'SLATE & OCHRE'; }
  else if (t < 5.55) { hl.textContent = '● 3D TAKEOVER'; hr.textContent = 'ORIGINAL MEME'; }
  else if (t < 8.15) { hl.textContent = '● CUTOUT ANCHOR'; hr.textContent = 'TIMELINE CHECK'; }
  else if (t < 11.85) { hl.textContent = '● 3D SCULPTURE'; hr.textContent = 'BESPOKE ART'; }
  else if (t < 15.15) { hl.textContent = '● LIVE RECEIPTS'; hr.textContent = 'SANDSTONE & COBALT'; }
  else { hl.textContent = '● CONVICTION'; hr.textContent = '2027 FINALE'; }

  // Beat 1
  const b1 = document.getElementById('b1Wrap');
  if (t < 2.45) {
    b1.style.opacity = 1;
    const off = 22 - cubicOut(t / 1.4) * 16;
    document.getElementById('b1ArcTxt').setAttribute('startOffset', off + '%');
    const p = backOut((t - 0.85) / 0.45);
    document.getElementById('b1Lead').style.opacity = t > 0.65 ? Math.min(1, (t - 0.65) * 4) : 0;
    const m = document.getElementById('b1Main');
    m.style.opacity = t > 0.85 ? Math.min(1, p * 1.4) : 0;
    m.style.transform = `scale(${0.78 + 0.22 * p})`;
  } else { b1.style.opacity = 0; }

  // Beat 2 Spiral
  const b2 = document.getElementById('b2Wrap');
  if (t >= 2.45 && t < 5.55) {
    b2.style.opacity = 1;
    const dt = t - 2.45;
    document.getElementById('spiralTxt').setAttribute('startOffset', (36 - cubicOut(dt / 2.8) * 32) + '%');
    document.getElementById('b2a1').style.opacity = dt < 1.3 ? 1 : 0.35;
    const p = backOut((dt - 1.25) / 0.42);
    const a2 = document.getElementById('b2a2');
    a2.style.opacity = dt > 1.25 ? Math.min(1, p * 1.4) : 0;
    a2.style.transform = `scale(${0.72 + 0.28 * p})`;
  } else { b2.style.opacity = 0; }

  // Beat 3 Dial + Cluster
  const b3d = document.getElementById('b3Dial');
  const b3c = document.getElementById('b3Cluster');
  if (t >= 5.55 && t < 8.15) {
    const dt = t - 5.55;
    const p = backOut(dt / 0.45);
    b3d.style.opacity = Math.min(1, p * 1.4);
    b3d.style.transform = `rotate(-2.5deg) translateY(${(1 - p) * 40}px)`;
    const prog = cubicOut(Math.min(1, dt / 1.45));
    document.getElementById('b3Fill').style.width = `${Math.round(prog * 99)}%`;
    document.getElementById('b3Day').textContent = `DAY ${String(1 + Math.round(prog * 363)).padStart(3, '0')} / 365`;
    b3c.style.opacity = Math.min(1, p * 1.4);
    document.getElementById('c3Dec').style.transform = `rotate(-3.5deg) scale(${0.80 + 0.20 * backOut((dt - 0.15) / 0.4)})`;
  } else { b3d.style.opacity = 0; b3c.style.opacity = 0; }

  // Beat 4 Dual S-Wave
  const b4 = document.getElementById('b4Wrap');
  if (t >= 8.15 && t < 11.85) {
    b4.style.opacity = 1;
    const dt = t - 8.15;
    document.getElementById('waveTopTxt').setAttribute('startOffset', (18 - cubicOut(dt / 1.9) * 14) + '%');
    document.getElementById('waveBotTxt').setAttribute('startOffset', (28 - cubicOut(Math.max(0, dt - 0.9) / 2.2) * 24) + '%');
    document.getElementById('waveBotTxt').style.opacity = dt > 0.75 ? Math.min(1, (dt - 0.75) * 3) : 0;
  } else { b4.style.opacity = 0; }

  // Beat 5 Corner-Orbiting Proof Stamps
  const b5 = document.getElementById('b5Wrap');
  const st = document.getElementById('b5Stamp');
  const cp = document.getElementById('b5Cap');
  if (t >= 11.85 && t < 15.15) {
    b5.style.opacity = 1;
    if (t < 12.82) {
      st.textContent = 'TECH.'; st.style.color = '#2857A4'; st.style.left = '60px'; st.style.right = 'auto'; st.style.transform = 'rotate(-4deg)';
      cp.textContent = 'Mashable · iPhone Duo → GPT-6';
    } else if (t < 13.52) {
      st.textContent = 'NEWS.'; st.style.color = '#B24026'; st.style.left = 'auto'; st.style.right = '60px'; st.style.transform = 'rotate(4deg)';
      cp.textContent = 'Wikipedia · 2026 in India';
    } else if (t < 14.22) {
      st.textContent = 'CRICKET.'; st.style.color = '#2857A4'; st.style.left = '56px'; st.style.right = 'auto'; st.style.transform = 'rotate(-3deg)';
      cp.textContent = 'SportsLine · T20 WC Trophy';
    } else {
      st.textContent = 'MEMES.'; st.style.color = '#181B22'; st.style.left = 'auto'; st.style.right = '60px'; st.style.transform = 'rotate(3deg)';
      cp.textContent = 'Google India · Top Meme “67”';
    }
  } else { b5.style.opacity = 0; }

  // Beat 6 Circular Crown Finale
  const b6 = document.getElementById('b6Wrap');
  if (t >= 15.15) {
    const dt = t - 15.15;
    b6.style.opacity = Math.min(1, backOut(dt / 0.42) * 1.4);
    document.getElementById('crownTxt').setAttribute('startOffset', (50 + Math.sin(dt * 1.8) * 1.5) + '%');
  } else { b6.style.opacity = 0; }
};
window.__setTime(0); window.__READY = true;
</script></body></html>"""


class _VendorSrv(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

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
        add_sfx_at(sfx, sfx_whoosh(0.16, 1720), max(0.0, ct - 0.12), 0.17)
    add_sfx_at(sfx, sfx_boom(0.24, 110, 46), 2.45, 0.22)
    add_sfx_at(sfx, sfx_pop(360, 860, 0.06), 3.70, 0.18)
    add_sfx_at(sfx, sfx_pop(340, 820, 0.06), 5.65, 0.18)
    add_sfx_at(sfx, sfx_chime(660, 0.50), 8.18, 0.16)
    add_sfx_at(sfx, sfx_boom(0.20, 128, 52), 11.85, 0.20)
    for dt in (12.82, 13.52, 14.22):
        add_sfx_at(sfx, sfx_pop(410, 930, 0.05), dt, 0.15)
    add_sfx_at(sfx, sfx_chime(880, 0.62), 15.18, 0.22)
    mixed = np.tanh((user_aud + sfx) * 1.04)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    save_stereo_wav(out_wav, mixed * (0.89 / peak), mixed * (0.89 / peak))


def make_contact_sheet(mp4: Path, out_jpg: Path, times: list[float], labels: list[str]) -> None:
    cap = cv2.VideoCapture(str(mp4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tw, th = 360, 640
    sheet = np.full((2 * th + 48, 4 * tw + 80, 3), (21, 25, 33), np.uint8)
    for i, ts in enumerate(times[:8]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(ts * fps)))
        ok, fr = cap.read()
        if not ok:
            continue
        cell = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        lbl = f"{ts:.1f}s · {labels[i]}"
        cv2.rectangle(cell, (8, th - 46), (min(tw - 8, 16 + len(lbl) * 11), th - 10), (21, 25, 33), -1)
        cv2.putText(cell, lbl, (14, th - 21), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (66, 162, 221), 2, cv2.LINE_AA)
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
    dark_bg, light_bg = build_backdrops()
    astro_raw = cv2.imread(str(ASTROLABE_JPG))
    if astro_raw is None:
        raise FileNotFoundError(f"Missing creative artwork: {ASTROLABE_JPG}")
    (OV_DIR / "ov.html").write_text(build_html(), encoding="utf-8")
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
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(_VendorSrv, directory=str(OV_DIR)))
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
            b = p.chromium.launch(
                executable_path="/usr/bin/google-chrome",
                args=[
                    "--no-sandbox", "--disable-dev-shm-usage",
                    "--use-gl=angle", "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
                ],
            )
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

                if t < 2.45:
                    # Beat 1: RAW CONVICTION HOOK (full-frame graded raw talking head)
                    z = 1.04 + 0.08 * _smoothstep(0.0, 2.45, t)
                    canvas = grade_raw_cinema(eye_crop(ufr, W, H, ex, ey, zoom=z, ty=0.38))
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('front'); }", t)
                    ov = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov)

                elif t < 5.55:
                    # Beat 2: 3D TAKEOVER (live Three.js rings + tilted original viral meme + SVG spiral!)
                    dt = t - 2.45
                    canvas = dark_bg.copy()
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                    ov_gl = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_gl)
                    # Real viral meme tilted in 3D perspective
                    mfr = clips["meme"].get(int(dt * FPS))
                    ty = -9.0 + 16.0 * _smoothstep(0.0, 3.1, dt)
                    canvas = paste_perspective_card(
                        canvas, cover_fit(mfr, 740, 560), 540, 860, 740, 560,
                        tilt_y_deg=ty, tilt_x_deg=4.0, roll_deg=-2.5 + 3.5 * _smoothstep(0.0, 3.1, dt),
                        border_bgr=(66, 162, 221), border_w=4, radius=24,
                        source_label="SOURCE: VIRAL MEME · JAN 2026", dark_card=True,
                    )
                    pg.evaluate("(t) => { window.__setPass('front'); }", t)
                    ov_f = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_f)

                elif t < 8.15:
                    # Beat 3: CUTOUT ANCHOR BRIDGE (Mineral Slate cutout +140px + glass dial + staggered shoulder cluster)
                    canvas = dark_bg.copy()
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                    ov_b = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_b)
                    off_x = int(round(145 * _smoothstep(5.55, 5.88, t)))
                    canvas = composite_slate_speaker(canvas, ufr, masks[min(ufi, len(masks) - 1)], ex, ey, offset_x=off_x, zoom=1.04)
                    pg.evaluate("(t) => { window.__setPass('front'); }", t)
                    ov_f = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_f)

                elif t < 11.85:
                    # Beat 4: BESPOKE 3D ART TAKEOVER (generated Astrolabe + live Three.js parallax + dual S-wave!)
                    dt = t - 8.15
                    sc = 1.00 + 0.13 * _smoothstep(0.0, 3.70, dt)
                    canvas = cover_fit(astro_raw, W, H, zoom=sc, yb=0.50)
                    # Gentle top/bottom slate scrim so S-wave poster text has APCA |Lc| > 85
                    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
                    scrim = 1.0 - 0.34 * np.clip((0.26 - yy) / 0.26, 0.0, 1.0) - 0.36 * np.clip((yy - 0.68) / 0.32, 0.0, 1.0)
                    canvas = np.clip(canvas.astype(np.float32) * scrim, 0, 255).astype(np.uint8)
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                    ov_gl = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_gl)
                    pg.evaluate("(t) => { window.__setPass('front'); }", t)
                    ov_f = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_f)

                elif t < 15.15:
                    # Beat 5: DAYLIGHT CONTRAST RESET — Sandstone & Cobalt 3D Real News Proof Carousel
                    canvas = light_bg.copy()
                    cards = [
                        (11.85, 12.82, "tech", "SOURCE: MASHABLE INDIA", (164, 87, 40)),
                        (12.82, 13.52, "news", "SOURCE: WIKIPEDIA · 2026", (38, 64, 178)),
                        (13.52, 14.22, "cricket", "SOURCE: SPORTSLINE", (164, 87, 40)),
                        (14.22, 15.15, "memes", "SOURCE: GOOGLE INDIA", (34, 27, 24)),
                    ]
                    active_idx = next(i for i, c in enumerate(cards) if c[0] <= t < c[1])
                    # Draw trailing blurred depth card first, then hero active card spinning in 3D
                    if active_idx > 0:
                        ps, pe, pk, plbl, pcol = cards[active_idx - 1]
                        pfr = clips[pk].get(int((t - ps) * FPS))
                        canvas = paste_perspective_card(
                            canvas, cover_fit(pfr, 780, 500), 310, 820, 740, 474,
                            tilt_y_deg=-26.0, roll_deg=-6.0, border_bgr=pcol, border_w=3,
                            alpha_mult=0.45, source_label=None, dark_card=False,
                        )
                    cs, ce, ck, clbl, ccol = cards[active_idx]
                    u = min(1.0, (t - cs) / 0.36)
                    ep = _back_out(u)
                    cfr = clips[ck].get(int((t - cs) * FPS))
                    cx = int(round(540 + (1.0 - ep) * (320 if active_idx % 2 == 0 else -320)))
                    ty = (1.0 - ep) * (24.0 if active_idx % 2 == 0 else -24.0) + (-4.0 if active_idx % 2 == 0 else 4.0)
                    canvas = paste_perspective_card(
                        canvas, cv2.resize(cfr, (900, 476), interpolation=cv2.INTER_AREA), cx, 860, 900, 476,
                        tilt_y_deg=ty, tilt_x_deg=2.5, roll_deg=(-2.0 if active_idx % 2 == 0 else 2.0),
                        border_bgr=ccol, border_w=5, radius=22, source_label=clbl, dark_card=False,
                    )
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('front'); }", t)
                    ov_f = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_f)

                else:
                    # Beat 6: HERO CONVICTION FINALE — Centered cutout + Three.js 3D Brass Halo + Circular Arc
                    canvas = dark_bg.copy()
                    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
                    ov_gl = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_gl)
                    canvas = composite_slate_speaker(canvas, ufr, masks[min(ufi, len(masks) - 1)], ex, ey, offset_x=0, zoom=1.02)
                    pg.evaluate("(t) => { window.__setPass('front'); }", t)
                    ov_f = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend_bgra(canvas, ov_f)

                ff.stdin.write(canvas.tobytes())
                n += 1
                ufi += 1
                if n % 100 == 0:
                    print(f"[06_kinetic_3d] frame {n} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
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
        [1.4, 4.1, 6.8, 9.8, 12.4, 13.8, 14.6, 16.0],
        ["RAW ARC", "3D SPIRAL", "CUTOUT DIAL", "ASTROLABE WAVE", "3D TECH", "3D CRICKET", "3D MEME", "HALO FINALE"],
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
