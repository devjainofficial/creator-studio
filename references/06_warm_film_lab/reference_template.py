#!/usr/bin/env python3
"""
Warm Film Lab v3 — Codex-Upgraded Motion Graphics & 5-Layer Cinema Sound.

Upgrades over v2 (from MOTION_CODEX.md):
  1. Verbatim 12 measured easing curves (motionmaxxing 4,288-move corpus):
     softLand, snapSettle, popOver (peak 1.08 @ t=0.72), accelExit, crashOut, whip, glide, softInOut.
  2. Dual Frame Clock: smooth 30fps camera/video + 12fps posterized hand-drawn SVG marker layers
     (Vox handmade warmth on ovals, underlines, strike bar, and converging arrows).
  3. Signature Codex Recipes:
     - Beat 1: reticle-lock-on (4 L-brackets flying 2.2x -> 0.94x -> 1.0x) + curved arc + accelExit whip
     - Beat 2: snapSettle card + strike-and-replace 12fps terracotta slash on "khatam hai!"
     - Beat 3: oversized December arrival (1.45x -> 1.0x) + G3 title-demote-to-label + 12-month unit strip
     - Beat 4: T2 carried-orb match cut + popOver nodes w/ G3 dim-demote + converging arrows + 1x line-carry
     - Act Flip (11.76-11.88s): T5 4-frame neutral flat contrast dip hiding obsidian -> sunlit cream flip
     - Beat 5: word-slot-cycle vertical drum + rack-focus-pair (real blur on parked card) + speech-locked cuts
     - Beat 6: 2026->2027 roll w/ dark-bookended amber glint sweep + 12fps double-pass oval + seamless loop
  4. 5-Layer Cinema Sound Architecture:
     - L1: Broadcast-EQ'd voiceover (hero)
     - L2: Mixkit #132 aligned to 11.82s drop, fixed 9 dB speech-envelope duck (80ms/300ms) + 0.28s pre-drop hush
     - L3: 3x Ric Viers 3-layer impacts (transient click + low body + room-matched air tail)
     - L4: Cohesive tactile Foley (paper flicks, clock ticks, marker swipes) snapped 0-2f ahead of speech
     - L5: Subtle warm room-tone/vinyl floor (-31 dB) so pauses feel filmed, never digital void
"""
import argparse
import functools
import gc
import http.server
import json
import math
import socketserver
import subprocess
import threading
import time
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

W, H, FPS = 1080, 1920, 30
RUN_DIR = Path("/home/antigravity/raw-video-studio/house_style_run")
ASSETS = RUN_DIR / "assets"
WORK = RUN_DIR / "work_v3"
OV_DIR = WORK / "ov"
CLEAN_MP4 = Path("/home/antigravity/raw-video-studio/ep_new_run/work/clean_cut_1200.mp4")
MASKS_NPY = Path("/home/antigravity/raw-video-studio/ref_04_run/work/masks_600.npy")
FACE_JSON = Path("/home/antigravity/raw-video-studio/ep_new_run/work/face_stats.json")
MEME_MP4 = Path("/home/antigravity/raw-video-studio/ep_new_run/broll_v2/hook_meme_clean.mp4")
BR_DIR = Path("/home/antigravity/raw-video-studio/ep_new_run/broll")
VENDOR_DIR = Path("/home/antigravity/video-skills-bench/vendor")
GSAP_JS = Path("/home/antigravity/external-skills/motionmaxxing/runtime/vendor/gsap.min.js")
SFX_DIR = Path("/home/antigravity/external-skills/motion-graphics/skills/sound-effects/sfx")
MUSIC_MP3 = RUN_DIR / "audio_cache/mixkit_132_hazy.mp3"

OUT_MP4 = RUN_DIR / "warm_film_lab_v3_master.mp4"
OUT_SHEET = RUN_DIR / "v3_stills_sheet.jpg"

CUT_HOOK_END = 2.86
CUT_MEME_END = 5.50
CUT_CLOCK_CU_END = 8.14
CUT_CLOCK_DIVE_END = 11.82  # EXACT alignment w/ Mixkit #132 15.96s bass drop (offset 4.14s)
CUT_PROOF_END = 15.16
MUSIC_OFFSET_S = 15.96 - CUT_CLOCK_DIVE_END  # 4.14s

# Cuts placed ~2f (0.067s) ahead of spoken phrases ("tech" 12.26, "news" 13.22, "cricket" 13.76, "random" 14.34)
PROOF_CARDS = [
    (11.82, 13.15, "tech",    "Mashable India · Dec 30, 2026"),
    (13.15, 13.69, "news",    "Wikipedia · 2026 in India"),
    (13.69, 14.28, "cricket", "SportsLine · Dec 29, 2026"),
    (14.28, 15.16, "memes",   "Google India · Top 10 Memes"),
]


# --- Verbatim measured easing curves (motionmaxxing/runtime/motion.js) ---
def _clamp01(t: float) -> float:
    return 0.0 if t <= 0.0 else (1.0 if t >= 1.0 else t)


def ease_soft_land(t: float) -> float:
    t = _clamp01(t)
    k = 3.41
    return (1.0 - math.exp(-k * t)) / (1.0 - math.exp(-k))


def ease_snap_settle(t: float) -> float:
    t = _clamp01(t)
    w, tau = 0.942, 0.118
    n = w * (1.0 - math.exp(-1.0 / tau)) + (1.0 - w)
    return (w * (1.0 - math.exp(-t / tau)) + (1.0 - w) * t) / n


def ease_accel_exit(t: float) -> float:
    return _clamp01(t) ** 2.6


def ease_whip(t: float) -> float:
    return 1.0 - (1.0 - _clamp01(t)) ** 2.52


def ease_soft_inout(t: float) -> float:
    t = _clamp01(t)
    a, b = t ** 1.42, (1.0 - t) ** 1.42
    return a / (a + b)


def _smoothstep(a: float, b: float, x: float) -> float:
    u = _clamp01((x - a) / max(b - a, 1e-6))
    return u * u * (3.0 - 2.0 * u)


class FaceTracker:
    def __init__(self, json_path: Path):
        d = json.loads(json_path.read_text())
        self.samples = d["samples"]
        self.med_x = float(d["median"]["eye_x"])
        self.med_y = float(d["median"]["eye_y"])

    def at(self, t: float) -> tuple[float, float]:
        ss = self.samples
        if t <= ss[0]["t"]:
            return ss[0]["ex"], ss[0]["ey"]
        if t >= ss[-1]["t"]:
            return ss[-1]["ex"], ss[-1]["ey"]
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            if a["t"] <= t <= b["t"]:
                u = _smoothstep(a["t"], b["t"], t)
                ex = 0.55 * self.med_x + 0.45 * (a["ex"] + (b["ex"] - a["ex"]) * u)
                ey = 0.55 * self.med_y + 0.45 * (a["ey"] + (b["ey"] - a["ey"]) * u)
                return ex, ey
        return self.med_x, self.med_y


class ClipReader:
    def __init__(self, path: Path, start_frame: int = 0):
        self.cap = cv2.VideoCapture(str(path))
        self.n = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
        self.start = start_frame % self.n
        self.cur_idx = -1
        self.last = None

    def get(self, offset: int) -> np.ndarray:
        idx = (self.start + max(0, offset)) % self.n
        if idx == self.cur_idx and self.last is not None:
            return self.last
        if idx != self.cur_idx + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, fr = self.cap.read()
            idx = 0
        self.cur_idx = idx
        self.last = fr
        return fr

    def close(self) -> None:
        self.cap.release()


def cover_fit(img: np.ndarray, tw: int, th: int, zoom: float = 1.0,
              cx_frac: float = 0.5, cy_frac: float = 0.5, angle_deg: float = 0.0) -> np.ndarray:
    sh, sw = img.shape[:2]
    scale = max(tw / sw, th / sh) * zoom
    nw, nh = max(tw, int(round(sw * scale))), max(th, int(round(sh * scale)))
    rs = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = max(0, min(nw - tw, int(round((nw - tw) * cx_frac))))
    y0 = max(0, min(nh - th, int(round((nh - th) * cy_frac))))
    crop = rs[y0:y0 + th, x0:x0 + tw]
    if abs(angle_deg) > 0.02:
        M = cv2.getRotationMatrix2D((tw / 2, th / 2), angle_deg, 1.0 + abs(angle_deg) * 0.018)
        crop = cv2.warpAffine(crop, M, (tw, th), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
    return crop


def add_dust_motes(bgr: np.ndarray, t: float, count: int = 34, alpha: float = 0.44) -> np.ndarray:
    """Two-depth warm tungsten bokeh dust parallax (keeps atmosphere alive)."""
    ov = np.zeros((H, W, 3), dtype=np.float32)
    col = np.array([88.0, 182.0, 248.0], dtype=np.float32)
    for i in range(count):
        depth = 1.6 if i % 4 == 0 else 1.0  # foreground bokeh drifts 1.6x faster
        sd = i * 41.73
        bx = (math.sin(sd * 1.7) * 0.5 + 0.5) * W
        by = ((math.cos(sd * 2.3) * 0.5 + 0.5) * H - t * (32.0 + (i % 5) * 16.0) * depth) % H
        px = int((bx + math.sin(t * 1.35 + sd) * 42.0 * depth) % W)
        py = int(by)
        rad = (8 + (i % 5)) if i % 4 == 0 else (2 + (i % 3))
        br = 0.28 + 0.58 * (0.5 + 0.5 * math.sin(t * 2.6 + sd))
        cv2.circle(ov, (px, py), rad, (col * br * (0.42 if rad > 5 else 1.0)).tolist(), -1, cv2.LINE_AA)
    ov = cv2.GaussianBlur(ov, (11, 11), 0)
    return np.clip(bgr.astype(np.float32) + ov * alpha, 0, 255).astype(np.uint8)


def directional_motion_blur(bgr: np.ndarray, ksize: int, angle_deg: float = 0.0) -> np.ndarray:
    ksize = int(ksize)
    if ksize < 3:
        return bgr
    if ksize % 2 == 0:
        ksize += 1
    ksize = min(ksize, 45)
    ker = np.zeros((ksize, ksize), np.float32)
    ker[ksize // 2, :] = 1.0 / ksize
    if abs(angle_deg) > 1.0:
        M = cv2.getRotationMatrix2D((ksize / 2 - 0.5, ksize / 2 - 0.5), angle_deg, 1.0)
        ker = cv2.warpAffine(ker, M, (ksize, ksize))
        s = ker.sum()
        if s > 1e-6:
            ker /= s
    return cv2.filter2D(bgr, -1, ker)


def apply_t5_dip(bgr: np.ndarray, t: float, cut_t: float = CUT_CLOCK_DIVE_END) -> np.ndarray:
    """T5: 4-frame neutral flat grey/warm midtone dip hiding dark <-> sunlit cream flip + 1.5x continuity."""
    d = t - cut_t
    if not (-0.09 <= d <= 0.09):
        return bgr
    # Neutral warm-grey flat midtone matching #8A8377 in BGR
    flat = np.full_like(bgr, (119, 131, 138), dtype=np.uint8)
    ad = abs(d)
    if ad <= 0.020:       # Peak center frame ~1f flat wash
        w = 0.90
    elif ad <= 0.055:     # Veiled shoulder frames
        w = 0.58
    else:                 # Entry/exit edge frames
        w = 0.24
    return cv2.addWeighted(bgr, 1.0 - w, flat, w, 0.0)


def apply_camera_rig(bgr: np.ndarray, t: float) -> np.ndarray:
    """Codex camera rig: accelExit into cuts, whip out, damped shakes on 3 hero hits, 120 BPM pulse post-drop."""
    dx, dy, zoom = 0.0, 0.0, 1.0
    blur_px = 0
    blur_ang = 0.0

    # Damped micro shakes strictly on our 3 Ric Viers hero hits + final stamp
    for hit_t, amp in [(4.80, 16.0), (5.76, 12.0), (11.82, 20.0), (15.70, 9.0)]:
        dt = t - hit_t
        if 0.0 <= dt < 0.26:
            dec = math.exp(-dt * 15.5) * amp
            dx += math.sin(dt * 86.0) * dec
            dy += math.cos(dt * 70.0) * dec * 0.72
            zoom += 0.036 * math.exp(-dt * 12.5)

    # Rhythmic 120 BPM micro breathe on sunlit proof desk after the 11.82s drop
    if 11.82 <= t < 15.16:
        beat_ph = ((t - 11.82) % 0.50) / 0.50
        zoom += 0.026 * math.exp(-beat_ph * 8.0)

    # Asymmetric whip transitions (accelExit leaving, whip entering — skip heavy blur on T5 dip at 11.82)
    for ct in (CUT_HOOK_END, CUT_MEME_END, CUT_CLOCK_CU_END, CUT_PROOF_END):
        d = t - ct
        sign = -1.0 if ct in (CUT_MEME_END, CUT_PROOF_END) else 1.0
        if -0.11 <= d < 0.0:
            u = ease_accel_exit((d + 0.11) / 0.11)
            blur_px = max(blur_px, int(round(u * 28)))
            zoom += 0.08 * u
            dx += sign * u * 44.0
        elif 0.0 <= d < 0.13:
            u = 1.0 - ease_whip(d / 0.13)
            blur_px = max(blur_px, int(round(u * 24)))
            zoom += 0.06 * u
            dx += -sign * u * 38.0

    # Subtle T5 zoom-through magnification burst at 11.82s
    dt5 = t - CUT_CLOCK_DIVE_END
    if -0.12 <= dt5 < 0.0:
        u = ease_accel_exit((dt5 + 0.12) / 0.12)
        zoom += 0.18 * u
    elif 0.0 <= dt5 < 0.18:
        u = 1.0 - ease_soft_land(dt5 / 0.18)
        zoom += 0.14 * u

    if zoom != 1.0 or abs(dx) > 0.35 or abs(dy) > 0.35:
        M = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), 0.0, zoom)
        M[0, 2] += dx
        M[1, 2] += dy
        bgr = cv2.warpAffine(bgr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
    if blur_px >= 3:
        bgr = directional_motion_blur(bgr, blur_px, angle_deg=blur_ang)
    bgr = apply_t5_dip(bgr, t, CUT_CLOCK_DIVE_END)
    return bgr


def grade_speaker_warm_tungsten(bgr: np.ndarray) -> np.ndarray:
    f = bgr.astype(np.float32)
    f = np.clip((f - 128.0) * 1.10 + 123.0, 12.0, 245.0)
    lum = (0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2]) / 255.0
    sh = np.clip(1.0 - lum * 1.5, 0.0, 1.0)[..., None]
    hi = np.clip((lum - 0.34) / 0.66, 0.0, 1.0)[..., None]
    f += sh * np.array([11.0, 4.0, -4.0])
    f += hi * np.array([-10.0, 5.0, 17.0])
    return np.clip(f, 0, 255).astype(np.uint8)


def composite_speaker(
    bg: np.ndarray, ufr: np.ndarray, mask_600: np.ndarray,
    ex: float, ey: float, mode: str = "loft", zoom: float = 1.0, x_shift: int = 0, y_shift: int = 0
) -> np.ndarray:
    uh, uw = ufr.shape[:2]
    m_full = cv2.resize(mask_600, (uw, uh), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
    m_u8 = (m_full * 255.0).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    low = int(uh * 0.62)
    m_u8[low:, :] = cv2.morphologyEx(m_u8[low:, :], cv2.MORPH_CLOSE, k)
    m_full = m_u8.astype(np.float32) / 255.0

    fg = grade_speaker_warm_tungsten(ufr)
    core = (m_full > 0.72).astype(np.uint8)
    fg_core = fg * core[..., None]
    dil = cv2.dilate(fg_core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    dil_m = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))).astype(np.float32)[..., None]
    edge_zone = ((m_full > 0.03) & (m_full < 0.78)).astype(np.float32)[..., None]
    fg_clean = np.clip(np.where((edge_zone > 0) & (dil_m > 0), dil * 0.78 + fg * 0.22, fg), 0, 255).astype(np.uint8)

    if mode == "loft":
        target_h = int(round(1380 * zoom))
        curve_base, curve_edge = 34.0, 48.0
    else:
        target_h = int(round(1060 * zoom))
        curve_base, curve_edge = 28.0, 42.0
    target_w = target_h
    fg_r = cv2.resize(fg_clean, (target_w, target_h), interpolation=cv2.INTER_CUBIC)
    a_r = cv2.resize(m_full, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
    eye_px_x = ex / uw * target_w
    dx = int(round(W * 0.50 - eye_px_x + x_shift))
    dy = H - target_h + y_shift

    gx_n = np.linspace(-1.0, 1.0, target_w, dtype=np.float32)[None, :]
    gy_px = np.arange(target_h, dtype=np.float32)[:, None]
    curve_y = curve_base + curve_edge * (gx_n ** 2)
    a_r *= np.clip((gy_px - 4.0) / np.maximum(curve_y, 1.0), 0.0, 1.0) ** 1.35
    a_r = np.clip((a_r - 0.14) / 0.80, 0.0, 1.0)

    # Golden tungsten rim light right + cool slate fill left
    blur_a = cv2.GaussianBlur(a_r, (13, 13), 0)
    rim = np.clip((a_r - blur_a) * 2.45, 0.0, 0.80)
    gx = np.linspace(0.0, 1.0, target_w, dtype=np.float32)[None, :]
    fg_f = fg_r.astype(np.float32)
    fg_f[..., 0] = np.clip(fg_f[..., 0] + rim * ((1.0 - gx) * 62.0 + gx * 36.0), 0, 250)
    fg_f[..., 1] = np.clip(fg_f[..., 1] + rim * ((1.0 - gx) * 52.0 + gx * 98.0), 0, 250)
    fg_f[..., 2] = np.clip(fg_f[..., 2] + rim * ((1.0 - gx) * 34.0 + gx * 148.0), 0, 250)

    bot_fade = np.ones((target_h, 1, 1), dtype=np.float32)
    bf_h = min(target_h, 300)
    bot_fade[-bf_h:, 0, 0] = np.linspace(1.0, 0.40, bf_h, dtype=np.float32)
    fg_f *= bot_fade

    out = bg.copy().astype(np.float32)
    sx0, sy0 = max(0, -dx), max(0, -dy)
    dx0, dy0 = max(0, dx), max(0, dy)
    sx1, sy1 = min(target_w, W - dx), min(target_h, H - dy)
    if sx1 <= sx0 or sy1 <= sy0:
        return bg.copy()
    sub_a = a_r[sy0:sy1, sx0:sx1, None]
    ao = cv2.GaussianBlur(a_r, (61, 61), 0)[sy0:sy1, sx0:sx1, None] * 0.44
    dst = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)]
    dst *= (1.0 - ao)
    out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = fg_f[sy0:sy1, sx0:sx1] * sub_a + dst * (1.0 - sub_a)

    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    out *= (1.0 - 0.36 * np.clip((yy - 0.68) / 0.32, 0.0, 1.0) ** 1.3)
    return np.clip(out, 0, 255).astype(np.uint8)


def paste_editorial_card(
    canvas: np.ndarray, fr: np.ndarray, cx: int, cy: int, w: int, h: int,
    angle_deg: float = 0.0, radius: int = 22, border_rgba=(20, 19, 17, 232),
    border_w: int = 3, shadow_alpha: int = 98, shadow_off=(0, 24),
    opacity: float = 1.0, fit_mode: str = "stretch", blur_k: int = 0,
    inner_hairline: bool = False,
) -> np.ndarray:
    resized = cover_fit(fr, w, h, zoom=1.0) if fit_mode == "cover" else cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
    if blur_k >= 3:
        bk = blur_k if blur_k % 2 == 1 else blur_k + 1
        resized = cv2.GaussianBlur(resized, (bk, bk), 0)
    pad = 68
    card_im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    media = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)).convert("RGBA")
    media.putalpha(mask)
    card_im.paste(media, (pad, pad), media)
    dr = ImageDraw.Draw(card_im)
    if border_w > 0:
        dr.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=radius, outline=border_rgba, width=border_w)
    if inner_hairline:
        dr.rounded_rectangle([pad + 4, pad + 4, pad + w - 5, pad + h - 5], radius=max(4, radius - 4), outline=(255, 255, 255, 95), width=1)
    if abs(angle_deg) > 0.02:
        card_im = card_im.rotate(angle_deg, resample=Image.BICUBIC, expand=True)
    arr = np.array(card_im)
    ch, cw = arr.shape[:2]
    a = (arr[..., 3].astype(np.float32) / 255.0) * opacity
    rgb_bgr = arr[..., [2, 1, 0]].astype(np.float32)
    sh_a = cv2.GaussianBlur(a, (57, 57), 0) * (shadow_alpha / 255.0)
    out = canvas.astype(np.float32)

    def _blit(xc, yc, sa_full, sbgr=None):
        x0, y0 = xc - cw // 2, yc - ch // 2
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        sx1, sy1 = min(cw, W - x0), min(ch, H - y0)
        if sx1 <= sx0 or sy1 <= sy0:
            return
        sa = sa_full[sy0:sy1, sx0:sx1, None]
        roi = out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)]
        if sbgr is None:
            roi *= (1.0 - sa)
        else:
            out[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = sbgr[sy0:sy1, sx0:sx1] * sa + roi * (1.0 - sa)

    _blit(cx + shadow_off[0], cy + shadow_off[1], sh_a, None)
    _blit(cx, cy, a, rgb_bgr)
    return np.clip(out, 0, 255).astype(np.uint8)


def blend_bgra(dst: np.ndarray, ov: np.ndarray) -> np.ndarray:
    if ov.ndim == 3 and ov.shape[2] == 3:
        return ov
    a = ov[..., 3:4].astype(np.float32) / 255.0
    return np.clip(ov[..., :3].astype(np.float32) * a + dst.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def gear_svg_path(cx: float, cy: float, r_out: float, r_in: float, teeth: int) -> str:
    pts = []
    step = 2.0 * math.pi / teeth
    for i in range(teeth):
        a0 = i * step
        for frac, rad in [(0.0, r_in), (0.18, r_out), (0.50, r_out), (0.68, r_in)]:
            a = a0 + frac * step
            x, y = cx + math.cos(a) * rad, cy + math.sin(a) * rad
            pts.append(f"{'M' if not pts else 'L'} {x:.1f} {y:.1f}")
    pts.append("Z")
    return " ".join(pts)


def build_html() -> str:
    g1 = gear_svg_path(0, 0, 146, 122, 18)
    g2 = gear_svg_path(0, 0, 97, 79, 12)
    g3 = gear_svg_path(0, 0, 72, 56, 9)

    phrases = [
        {"s": 0.00, "e": 1.15, "theme": "dark", "words": [("Bhai,", 0.00, 0.24), ("saal ke", 0.24, 0.70), ("start mein", 0.70, 1.10)]},
        {"s": 1.15, "e": 2.10, "theme": "dark", "words": [("sab log", 1.10, 1.42), ("ye wali", 1.42, 1.76), ("reel", 1.76, 2.04, True)]},
        {"s": 2.10, "e": 2.86, "theme": "dark", "words": [("dekh kar", 2.04, 2.36), ("has", 2.36, 2.54, True), ("rahe the.", 2.54, 2.84)]},
        {"s": 2.94, "e": 3.78, "theme": "dark", "words": [("Hai", 2.96, 3.26), ("na?", 3.26, 3.65, True)]},
        {"s": 3.80, "e": 5.50, "theme": "dark", "words": [("’26 mein toh", 3.84, 4.80), ("duniya", 4.80, 5.04, True), ("khatam hai!", 5.04, 5.46)]},
        {"s": 5.54, "e": 6.72, "theme": "dark", "words": [("Ab", 5.60, 5.76), ("December", 5.76, 6.08, True), ("aa gaya hai,", 6.08, 6.66)]},
        {"s": 6.74, "e": 8.14, "theme": "dark", "words": [("aur sab log", 6.84, 7.32), ("wahin", 7.32, 7.72, True), ("hain.", 7.72, 8.12)]},
        {"s": 8.14, "e": 9.76, "theme": "dark", "words": [("par ek baar", 8.16, 8.82), ("peeche", 8.82, 9.08, True), ("mud ke dekho,", 9.08, 9.68)]},
        {"s": 9.80, "e": 11.78, "theme": "dark", "words": [("toh is saal", 9.86, 10.62), ("kitna kuch", 10.62, 11.30, True), ("ho gaya.", 11.30, 11.70)]},
        {"s": 11.86, "e": 13.13, "theme": "light", "words": [("Matlab", 11.98, 12.26), ("tech", 12.26, 12.64, True), ("ho,", 12.64, 13.06)]},
        {"s": 13.15, "e": 13.69, "theme": "light", "words": [("news", 13.22, 13.44, True), ("ho,", 13.44, 13.66)]},
        {"s": 13.69, "e": 14.28, "theme": "light", "words": [("cricket", 13.76, 14.00, True), ("ho,", 14.00, 14.26)]},
        {"s": 14.28, "e": 15.16, "theme": "light", "words": [("random", 14.34, 14.50), ("memes", 14.50, 14.80, True), ("ho,", 14.80, 15.10)]},
        {"s": 15.22, "e": 16.84, "theme": "dark", "words": [("kuch bhi", 15.36, 15.70), ("ruk nahi", 15.70, 16.52, True), ("raha hai.", 16.52, 16.82)]},
    ]
    months_strip_html = "".join(
        f'<div class="m-cell" id="mc{i}"><div class="m-dot"></div><div class="m-lbl mono">{m}</div></div>'
        for i, m in enumerate(["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
    )
    ph_json = json.dumps(phrases, ensure_ascii=False)
    cards_json = json.dumps(PROOF_CARDS, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<script src="/vendor/gsap/gsap.min.js"></script>
<style>
@font-face {{ font-family:'Playfair Display'; font-weight:700; font-style:normal; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-normal.woff2') format('woff2'); }}
@font-face {{ font-family:'Playfair Display'; font-weight:700; font-style:italic; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-italic.woff2') format('woff2'); }}
@font-face {{ font-family:'Inter'; font-weight:500; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-500-normal.woff2') format('woff2'); }}
@font-face {{ font-family:'Inter'; font-weight:700; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-700-normal.woff2') format('woff2'); }}
@font-face {{ font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }}
@font-face {{ font-family:'JetBrains Mono'; font-weight:700; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2') format('woff2'); }}

:root {{ --amber:#F5B041; --cream:#F2EEE6; --ink:#161513; --terra:#C2591B; }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:transparent; font-family:'Inter',sans-serif; }}
.serif {{ font-family:'Playfair Display',serif; font-style:italic; font-weight:700; }}
.mono {{ font-family:'JetBrains Mono',monospace; }}
.layer {{ position:absolute; inset:0; pointer-events:none; }}

/* Anamorphic tungsten beam behind Beat 1 & Beat 6 */
#amberBeam {{
  position:absolute; top:-200px; left:-420px; width:620px; height:2400px;
  background:linear-gradient(90deg, transparent, rgba(245,176,65,0.20), rgba(245,176,65,0.06), transparent);
  transform:rotate(18deg); opacity:0;
}}

/* Beat 1: reticle-lock-on (4 off-screen L-brackets biting inward!) */
#b1RetWrap {{ position:absolute; left:324px; top:688px; width:432px; height:366px; opacity:0; }}
.rl {{ position:absolute; width:42px; height:42px; border-color:#F5B041; border-style:solid; }}
.rl.tl {{ left:0; top:0; border-width:4px 0 0 4px; border-radius:6px 0 0 0; }}
.rl.tr {{ right:0; top:0; border-width:4px 4px 0 0; border-radius:0 6px 0 0; }}
.rl.bl {{ left:0; bottom:0; border-width:0 0 4px 4px; border-radius:0 0 0 6px; }}
.rl.br {{ right:0; bottom:0; border-width:0 4px 4px 0; border-radius:0 0 6px 0; }}
#retFlash {{ position:absolute; inset:0; border-radius:10px; border:2px solid #F2EEE6; opacity:0; }}
#retSub {{ position:absolute; left:4px; top:-34px; font-size:18px; font-weight:700; letter-spacing:2px; color:#F5B041; opacity:0.9; text-shadow:0 2px 10px rgba(0,0,0,0.9); }}
.arc-txt {{ font-family:'Playfair Display',serif; font-style:italic; font-weight:700; font-size:62px; fill:#F2EEE6; letter-spacing:-1px; filter:drop-shadow(0 8px 26px rgba(0,0,0,0.88)); }}

/* Beat 2: Strike-and-replace headline + shockwave */
.b2-top {{ position:absolute; left:68px; right:68px; top:324px; text-align:center; }}
.b2-lead {{ font-size:38px; font-weight:500; color:#DCD6CA; letter-spacing:-0.4px; }}
.b2-mark-wrap {{ position:relative; display:inline-block; margin-top:10px; padding:6px 30px; }}
.b2-mark-bg {{ position:absolute; inset:0; background:#F5B041; border-radius:14px; transform-origin:left center; transform:scaleX(0); z-index:0; box-shadow:0 12px 34px rgba(245,176,65,0.38); }}
.b2-title {{ position:relative; z-index:1; font-size:90px; line-height:1.02; color:#141311; letter-spacing:-1.8px; }}
#b2StrikeSvg {{ position:absolute; left:18px; right:18px; top:50%; width:calc(100% - 36px); height:44px; transform:translateY(-50%); z-index:2; pointer-events:none; }}
#b2Truth {{ position:absolute; left:0; right:0; top:1292px; text-align:center; }}
.b2-truth-pill {{ display:inline-block; font-size:28px; font-weight:700; color:#F2EEE6; padding:6px 20px; border-radius:10px; background:rgba(194,89,27,0.92); box-shadow:0 8px 24px rgba(0,0,0,0.55); opacity:0; }}

/* Beat 3: G3 title-demote-to-label + 12-month unit strip */
#b3HeroWrap {{ position:absolute; left:68px; right:68px; top:188px; text-align:center; transform-origin:left top; }}
#b3Kick {{ font-size:36px; font-weight:500; color:#E4DDD0; letter-spacing:-0.4px; }}
#b3Hero {{ font-size:120px; color:#F5B041; line-height:0.98; letter-spacing:-2.4px; text-shadow:0 14px 36px rgba(0,0,0,0.92); display:inline-block; position:relative; }}
#b3Meta {{ position:absolute; left:50%; top:374px; transform:translateX(-50%); display:flex; align-items:center; gap:14px; font-size:23px; font-weight:700; color:#F2EEE6; letter-spacing:2.4px; text-shadow:0 3px 14px rgba(0,0,0,0.98), 0 0 18px rgba(0,0,0,0.88); }}
#b3Meta span.dot {{ width:8px; height:8px; border-radius:50%; background:#F5B041; display:inline-block; box-shadow:0 0 12px rgba(245,176,65,0.85); }}
#monthGrid {{
  position:absolute; left:88px; right:88px; top:326px; padding:12px 10px 14px; border-radius:20px;
  background:radial-gradient(ellipse at center, rgba(11,13,16,0.58) 0%, rgba(11,13,16,0.0) 78%);
  display:flex; justify-content:space-between; align-items:center; opacity:0;
}}
.m-cell {{ display:flex; flex-direction:column; align-items:center; gap:10px; }}
.m-dot {{ width:42px; height:42px; border-radius:50%; background:rgba(242,238,230,0.18); border:2px solid rgba(242,238,230,0.40); transform:scale(0.6); transition:none; box-shadow:0 6px 16px rgba(0,0,0,0.65); }}
.m-lbl {{ font-size:19px; font-weight:700; color:rgba(242,238,230,0.45); text-shadow:0 2px 10px rgba(0,0,0,0.98), 0 0 12px rgba(0,0,0,0.90); }}

/* Beat 4: Journey rail + G3 dimming milestone cards + converging arrows */
.node-card {{
  position:absolute; width:326px; padding:16px 22px; border-radius:18px;
  background:rgba(16,18,22,0.93); border:2px solid rgba(245,176,65,0.78);
  box-shadow:0 18px 46px rgba(0,0,0,0.78), 0 0 28px rgba(245,176,65,0.18);
  opacity:0; transform-origin:center center;
}}
.node-tag {{ font-size:17px; font-weight:700; letter-spacing:1.8px; color:#F5B041; }}
.node-txt {{ font-size:29px; font-weight:800; color:#F2EEE6; line-height:1.14; margin-top:2px; white-space:nowrap; letter-spacing:-0.6px; }}
.b4-kicker {{ position:absolute; left:0; right:0; top:142px; text-align:center; }}
.b4-k-sm {{ font-size:36px; font-weight:500; color:#DFD9CD; }}
.b4-k-lg {{ font-size:88px; color:#F5B041; line-height:1.0; letter-spacing:-1.8px; text-shadow:0 12px 30px rgba(0,0,0,0.88); }}

/* Beat 5: word-slot-cycle vertical drum + terracotta underline */
.b5-slot-wrap {{ position:absolute; left:72px; top:276px; height:146px; overflow:hidden; width:820px; }}
.b5-drum {{ position:relative; width:820px; }}
.b5-word {{ height:146px; line-height:146px; font-size:122px; color:#161513; letter-spacing:-3px; }}
.b5-under-svg {{ position:absolute; left:72px; top:416px; width:490px; height:42px; }}
.b5-credit {{ position:absolute; left:72px; right:72px; top:1228px; text-align:center; font-size:21px; font-weight:700; letter-spacing:1.1px; color:#575148; text-transform:uppercase; }}
#tapRipple {{
  position:absolute; width:96px; height:96px; border-radius:50%; margin:-48px 0 0 -48px;
  border:4px solid #C2591B; background:rgba(194,89,27,0.16); opacity:0;
}}

/* Beat 6: 2026->2027 roll w/ dark-bookended amber glint sweep */
#yearRoll {{
  position:absolute; left:0; right:0; top:328px; height:140px;
  display:flex; justify-content:center; align-items:center; gap:2px;
  font-size:120px; font-weight:800; color:#F2EEE6; letter-spacing:-3px;
  text-shadow:0 12px 32px rgba(0,0,0,0.90);
}}
.roll-win {{ height:128px; overflow:hidden; display:inline-block; width:78px; position:relative; text-align:left; }}
.roll-strip {{ display:flex; flex-direction:column; line-height:128px; }}
.glint-7 {{
  background:linear-gradient(90deg, #F5B041 0%, #F5B041 25%, #FFF4DA 48%, #F8C86A 62%, #F5B041 80%, #F5B041 100%);
  background-size:320% 100%; -webkit-background-clip:text; -webkit-text-fill-color:transparent;
}}
.b6-block {{ position:absolute; left:68px; right:68px; top:1376px; text-align:center; text-shadow:0 12px 32px rgba(0,0,0,0.92); }}
.b6-sm {{ font-size:44px; font-weight:500; color:#EAE4D9; }}
.b6-xl {{ font-size:94px; color:#F5B041; line-height:1.0; margin-top:2px; letter-spacing:-1.8px; }}

/* Caption Pill Strip */
#capZone {{
  position:absolute; left:52px; right:68px; top:1490px;
  display:flex; justify-content:center; align-items:center; gap:12px; opacity:0;
}}
.cw {{ display:inline-block; padding:8px 16px; border-radius:14px; font-size:44px; font-weight:700; letter-spacing:-0.8px; line-height:1.08; white-space:nowrap; }}
.cw.dark-idle {{ color:rgba(242,238,230,0.58); text-shadow:0 4px 18px rgba(0,0,0,0.85); }}
.cw.dark-act {{ color:#141311; background:#F2EEE6; box-shadow:0 10px 28px rgba(0,0,0,0.50); }}
.cw.dark-act.hero {{ background:#F5B041; color:#141311; }}
.cw.light-idle {{ color:rgba(22,21,19,0.42); }}
.cw.light-act {{ color:#F2EEE6; background:#161513; box-shadow:0 10px 26px rgba(22,21,19,0.28); }}
.cw.light-act.hero {{ background:#C2591B; color:#F6F2EA; }}
</style></head><body>

<div id="amberBeam"></div>

<!-- BACK LAYER (behind speaker cutout) -->
<div id="backLayer" class="layer">
  <svg id="b3Gears" width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;opacity:0;">
    <defs>
      <radialGradient id="brassG" cx="40%" cy="35%">
        <stop offset="0%" stop-color="#F8C86A" stop-opacity="0.76"/>
        <stop offset="60%" stop-color="#9A6D27" stop-opacity="0.60"/>
        <stop offset="100%" stop-color="#282014" stop-opacity="0.45"/>
      </radialGradient>
    </defs>
    <g transform="translate(256,722)"><g id="gear1"><path d="{g1}" fill="url(#brassG)" stroke="#F5B041" stroke-opacity="0.58" stroke-width="2.5"/><circle r="52" fill="#0B0D10" stroke="#F5B041" stroke-opacity="0.52" stroke-width="3"/><circle r="18" fill="#F5B041" fill-opacity="0.7"/></g></g>
    <g transform="translate(836,696)"><g id="gear2"><path d="{g2}" fill="none" stroke="#F2EEE6" stroke-opacity="0.54" stroke-width="4"/><circle r="36" fill="none" stroke="#F5B041" stroke-opacity="0.68" stroke-width="3"/><circle r="10" fill="#F2EEE6" fill-opacity="0.74"/></g></g>
    <g transform="translate(766,866)"><g id="gear3"><path d="{g3}" fill="url(#brassG)" stroke="#F2EEE6" stroke-opacity="0.48" stroke-width="2"/><circle r="24" fill="#0B0D10"/></g></g>
    <g transform="translate(540,700)"><g id="secHand">
      <line x1="0" y1="34" x2="0" y2="-198" stroke="#F5B041" stroke-width="5" stroke-linecap="round"/>
      <circle cx="0" cy="-198" r="9" fill="#F2EEE6"/>
      <circle cx="0" cy="0" r="14" fill="#F5B041"/>
    </g></g>
  </svg>
</div>

<!-- FRONT LAYER -->
<div id="frontLayer" class="layer">
  <!-- Beat 1 -->
  <div id="b1Layer" class="layer" style="opacity:0;">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <defs>
        <path id="hookArc" d="M 106 606 Q 540 426 974 606" />
      </defs>
      <path id="ribDraw" d="M 142 648 Q 540 468 938 648" fill="none" stroke="#F5B041" stroke-width="6" stroke-linecap="round" style="filter:drop-shadow(0 0 16px rgba(245,176,65,0.68));"/>
      <text class="arc-txt" text-anchor="middle"><textPath href="#hookArc" id="hookArcTxt" startOffset="50%">saal ke start mein</textPath></text>
    </svg>
    <div id="b1RetWrap">
      <div id="retSub" class="mono">AF · 50MM</div>
      <div id="retFlash"></div>
      <div class="rl tl" id="rlTL"></div><div class="rl tr" id="rlTR"></div>
      <div class="rl bl" id="rlBL"></div><div class="rl br" id="rlBR"></div>
    </div>
  </div>

  <!-- Beat 2 -->
  <div id="b2Layer" class="layer" style="opacity:0;">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <circle id="sw1" cx="540" cy="935" r="240" fill="none" stroke="#F5B041" stroke-width="6" opacity="0"/>
      <circle id="sw2" cx="540" cy="935" r="240" fill="none" stroke="#F2EEE6" stroke-width="3" opacity="0"/>
      <circle id="sw3" cx="540" cy="935" r="240" fill="none" stroke="#F5B041" stroke-width="2" opacity="0"/>
    </svg>
    <div class="b2-top">
      <div class="b2-lead" id="b2Lead">har koi has raha tha</div>
      <div class="b2-mark-wrap">
        <div class="b2-mark-bg" id="b2Mark"></div>
        <div class="b2-title serif" id="b2Title">2026 meme</div>
        <svg id="b2StrikeSvg" viewBox="0 0 500 44" preserveAspectRatio="none">
          <path id="b2Strike" d="M 8 28 Q 230 14 492 24" fill="none" stroke="#C2591B" stroke-width="11" stroke-linecap="round"/>
        </svg>
      </div>
    </div>
    <div id="b2Truth"><span class="b2-truth-pill mono" id="b2TruthPill">WAIT — CHECK DECEMBER</span></div>
  </div>

  <!-- Beat 3: G3 Demote + 12-Month Unit Strip + 12fps Hand-Drawn Ellipse -->
  <div id="b3Layer" class="layer" style="opacity:0;">
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <path id="decOval" d="M 218 286 C 245 198, 842 192, 868 292 C 884 366, 200 374, 218 286 Z"
            fill="none" stroke="#F5B041" stroke-width="6" stroke-linecap="round"
            style="filter:drop-shadow(0 0 14px rgba(245,176,65,0.62));"/>
    </svg>
    <div id="b3HeroWrap">
      <div id="b3Kick">par reality check —</div>
      <div id="b3Hero" class="serif">December</div>
    </div>
    <div id="b3Meta" class="mono"><span>JAN</span><span class="dot"></span><span>DEC · 2026</span></div>
    <div id="monthGrid">{months_strip_html}</div>
  </div>

  <!-- Beat 4: Winding Rail + G3 Node Dimming + 12fps Converging Arrows -->
  <div id="b4Layer" class="layer" style="opacity:0;">
    <div class="b4-kicker">
      <div class="b4-k-sm">ek baar peeche mud ke</div>
      <div class="b4-k-lg serif">kitna kuch hua!</div>
    </div>
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <path id="arrL" d="M 110 218 Q 168 258 212 248 M 192 232 L 214 248 L 194 268" fill="none" stroke="#F5B041" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
      <path id="arrR" d="M 970 218 Q 912 258 868 248 M 888 232 L 866 248 L 886 268" fill="none" stroke="#F5B041" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
      <path id="railBase" d="M 160 460 C 900 500, 920 740, 220 820 C -40 850, 960 1040, 840 1200 C 760 1310, 320 1310, 540 1440"
            fill="none" stroke="rgba(242,238,230,0.16)" stroke-width="8" stroke-linecap="round"/>
      <path id="railGlow" d="M 160 460 C 900 500, 920 740, 220 820 C -40 850, 960 1040, 840 1200 C 760 1310, 320 1310, 540 1440"
            fill="none" stroke="#F5B041" stroke-width="9" stroke-linecap="round"
            style="filter:drop-shadow(0 0 22px rgba(245,176,65,0.92));"/>
      <!-- 1x signature line-carry connector diving straight to Beat 5 cream frame -->
      <path id="carryLine" d="M 540 1440 L 540 960 L 1060 960" fill="none" stroke="#F5B041" stroke-width="11" stroke-linecap="round"
            style="filter:drop-shadow(0 0 26px rgba(245,176,65,1));"/>
      <circle id="orbTail2" cx="160" cy="460" r="14" fill="#F5B041" opacity="0.28"/>
      <circle id="orbTail1" cx="160" cy="460" r="18" fill="#F5B041" opacity="0.52"/>
      <circle id="orbHead" cx="160" cy="460" r="24" fill="#F2EEE6" stroke="#F5B041" stroke-width="7"
              style="filter:drop-shadow(0 0 24px rgba(245,176,65,1));"/>
    </svg>
    <div id="nd0" class="node-card" style="left:88px;top:508px;"><div class="node-tag mono">01 · TECH</div><div class="node-txt">iPhone → GPT-6</div></div>
    <div id="nd1" class="node-card" style="right:74px;top:708px;"><div class="node-tag mono">02 · NEWS</div><div class="node-txt">2026 in India</div></div>
    <div id="nd2" class="node-card" style="left:80px;top:972px;"><div class="node-tag mono">03 · CRICKET</div><div class="node-txt">T20 WC Trophy</div></div>
    <div id="nd3" class="node-card" style="right:82px;top:1162px;"><div class="node-tag mono">04 · MEMES</div><div class="node-txt">Google Top “67”</div></div>
  </div>

  <!-- Beat 5: word-slot-cycle drum + 12fps terracotta underline -->
  <div id="b5Layer" class="layer" style="opacity:0;">
    <div class="b5-slot-wrap">
      <div class="b5-drum" id="b5Drum">
        <div class="b5-word serif">Tech.</div>
        <div class="b5-word serif">News.</div>
        <div class="b5-word serif">Cricket.</div>
        <div class="b5-word serif">Memes.</div>
      </div>
    </div>
    <svg class="b5-under-svg" viewBox="0 0 490 42">
      <path id="b5Line" d="M 6 26 Q 235 4 480 20" fill="none" stroke="#C2591B" stroke-width="9" stroke-linecap="round"/>
    </svg>
    <div id="tapRipple"></div>
    <div class="b5-credit mono" id="b5Credit">Mashable India · Dec 30, 2026</div>
  </div>

  <!-- Beat 6: 2026->2027 Glint Roll + Double-Pass 12fps Fountain Oval -->
  <div id="b6Layer" class="layer" style="opacity:0;">
    <div id="yearRoll">
      <span>202</span>
      <span class="roll-win"><span class="roll-strip" id="yrStrip"><span>6</span><span class="glint-7" id="glint7">7</span></span></span>
    </div>
    <svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;inset:0;">
      <path id="endRing1" d="M 114 1456 C 180 1296, 922 1290, 966 1460 C 998 1602, 86 1622, 114 1456 Z"
            fill="none" stroke="#F5B041" stroke-width="6" stroke-linecap="round"
            style="filter:drop-shadow(0 0 16px rgba(245,176,65,0.68));"/>
      <path id="endRing2" d="M 126 1448 C 194 1308, 908 1304, 954 1464 C 986 1588, 102 1604, 126 1448 Z"
            fill="none" stroke="#F2EEE6" stroke-opacity="0.55" stroke-width="2.5" stroke-linecap="round"/>
    </svg>
    <div class="b6-block" id="b6Block">
      <div class="b6-sm">kuch bhi</div>
      <div class="b6-xl serif">ruk nahi raha hai.</div>
    </div>
  </div>

  <div id="capZone"></div>
</div>

<script>
const PHRASES = {ph_json};
const CARDS = {cards_json};
const clamp01 = u => Math.max(0, Math.min(1, u));
const q12 = t => Math.floor(t * 12) / 12; // 12fps posterized clock for hand-drawn accents!

// Verbatim motionmaxxing measured eases
const softLand = t => {{ t=clamp01(t); const k=3.41; return (1-Math.exp(-k*t))/(1-Math.exp(-k)); }};
const snapSettle = t => {{ t=clamp01(t); const w=0.942, tau=0.118, n=w*(1-Math.exp(-1/tau))+(1-w); return (w*(1-Math.exp(-t/tau))+(1-w)*t)/n; }};
const softInOut = t => {{ t=clamp01(t); const a=Math.pow(t,1.42), b=Math.pow(1-t,1.42); return a/(a+b); }};
const accelExit = t => Math.pow(clamp01(t), 2.6);
const spring = (c, om) => {{ const f = t => 1-Math.exp(-c*t)*(Math.cos(om*t)+(c/om)*Math.sin(om*t)); const n=f(1); return t => {{ t=clamp01(t); return t<=0?0:t>=1?1:f(t)/n; }}; }};
const popOver = spring(2.67, 4.36); // Late lean peaking 1.08 @ t=0.72!

const prepStroke = id => {{
  const el = document.getElementById(id);
  const len = el.getTotalLength();
  el.style.strokeDasharray = len;
  el.style.strokeDashoffset = len;
  return {{ el, len }};
}};
const S = {{
  rib: prepStroke('ribDraw'),
  b2Strike: prepStroke('b2Strike'),
  decOval: prepStroke('decOval'),
  arrL: prepStroke('arrL'),
  arrR: prepStroke('arrR'),
  rail: prepStroke('railGlow'),
  carry: prepStroke('carryLine'),
  b5Line: prepStroke('b5Line'),
  end1: prepStroke('endRing1'),
  end2: prepStroke('endRing2'),
}};

window.__setPass = (mode) => {{
  document.getElementById('backLayer').style.display = (mode === 'back') ? 'block' : 'none';
  document.getElementById('frontLayer').style.display = (mode === 'front') ? 'block' : 'none';
  document.getElementById('amberBeam').style.display = (mode === 'back') ? 'block' : 'none';
}};

window.__setTime = (t) => {{
  const t12 = q12(t);

  // Anamorphic light sweep beam behind Beat 1 & Beat 6
  const beam = document.getElementById('amberBeam');
  if (t < {CUT_HOOK_END}) {{
    const p = t / {CUT_HOOK_END};
    beam.style.opacity = 1;
    beam.style.transform = `translateX(${{-240 + p * 1500}}px) rotate(18deg)`;
  }} else if (t >= {CUT_PROOF_END}) {{
    const p = (t - {CUT_PROOF_END}) / (16.80 - {CUT_PROOF_END});
    beam.style.opacity = 0.88;
    beam.style.transform = `translateX(${{1200 - p * 1280}}px) rotate(18deg)`;
  }} else {{ beam.style.opacity = 0; }}

  // --- Beat 1: reticle-lock-on (4 off-screen L-brackets biting inward!) + 12fps arc ---
  const b1 = document.getElementById('b1Layer');
  if (t < {CUT_HOOK_END}) {{
    b1.style.opacity = 1;
    const pRib = softLand((t12 - 0.12) / 0.65);
    S.rib.el.style.strokeDashoffset = S.rib.len * (1 - pRib);
    const pTxt = snapSettle((t - 0.16) / 0.42);
    const exU = t > 2.66 ? accelExit((t - 2.66) / 0.20) : 0;
    const at = document.getElementById('hookArcTxt');
    at.setAttribute('startOffset', (50 + (1 - pTxt) * 14 - exU * 18) + '%');
    at.style.opacity = Math.min(1, pTxt * 1.3) * (1 - exU * 0.7);

    const rw = document.getElementById('b1RetWrap');
    if (t >= 0.04 && t < 1.56) {{
      const uIn = clamp01((t - 0.04) / 0.36);
      const bite = uIn < 0.72 ? (2.15 - (2.15 - 0.94) * snapSettle(uIn / 0.72)) : (0.94 + 0.06 * softLand((uIn - 0.72) / 0.28));
      const fadeOut = t > 1.24 ? (1 - accelExit((t - 1.24) / 0.30)) : 1;
      rw.style.opacity = Math.min(1, uIn * 2.5) * fadeOut;
      const spread = (bite - 1.0) * 260;
      document.getElementById('rlTL').style.transform = `translate(${{-spread}}px,${{-spread}}px)`;
      document.getElementById('rlTR').style.transform = `translate(${{spread}}px,${{-spread}}px)`;
      document.getElementById('rlBL').style.transform = `translate(${{-spread}}px,${{spread}}px)`;
      document.getElementById('rlBR').style.transform = `translate(${{spread}}px,${{spread}}px)`;
      // Crisp 1-frame optical flash at lock moment (~0.30s)
      document.getElementById('retFlash').style.opacity = (t >= 0.29 && t < 0.38) ? (1 - (t - 0.29) / 0.09) * 0.75 : 0;
    }} else {{ rw.style.opacity = 0; }}
  }} else {{ b1.style.opacity = 0; }}

  // --- Beat 2: Shockwave + strike-and-replace terracotta slash ---
  const b2 = document.getElementById('b2Layer');
  if (t >= {CUT_HOOK_END} && t < {CUT_MEME_END}) {{
    b2.style.opacity = 1;
    const dt = t - {CUT_HOOK_END};
    const pL = softLand(dt / 0.28);
    document.getElementById('b2Lead').style.transform = `translateY(${{(1 - pL) * 24}}px)`;
    document.getElementById('b2Lead').style.opacity = pL;
    document.getElementById('b2Mark').style.transform = `scaleX(${{snapSettle((dt - 0.08) / 0.34)}})`;
    const pT = popOver((dt - 0.06) / 0.42);
    document.getElementById('b2Title').style.transform = `scale(${{0.82 + 0.18 * pT}})`;
    // 12fps terracotta strike-through across "2026 meme" right on "khatam hai!" (5.00..5.28s)
    const stP = softLand((t12 - 4.98) / 0.28);
    S.b2Strike.el.style.strokeDashoffset = S.b2Strike.len * (1 - stP);
    // Replacement pill pops right after slash closes
    const pill = document.getElementById('b2TruthPill');
    const tp = popOver((t - 5.08) / 0.30);
    pill.style.opacity = t >= 5.06 ? Math.min(1, tp * 2.2) : 0;
    pill.style.transform = `scale(${{0.78 + 0.22 * tp}}) translateY(${{(1 - Math.min(1, tp)) * 18}}px)`;

    ['sw1','sw2','sw3'].forEach((id, i) => {{
      const el = document.getElementById(id);
      const sd = t - (4.76 + i * 0.08);
      if (sd >= 0 && sd < 0.72) {{
        const u = sd / 0.72;
        el.setAttribute('r', (240 + snapSettle(u) * (390 + i * 95)).toFixed(1));
        el.setAttribute('opacity', ((1 - u) * 0.88).toFixed(2));
      }} else {{ el.setAttribute('opacity', 0); }}
    }});
  }} else {{ b2.style.opacity = 0; }}

  // --- Beat 3: Oversized December -> G3 title-demote-to-label + 12-Month Unit Strip ---
  const b3G = document.getElementById('b3Gears');
  const b3L = document.getElementById('b3Layer');
  if (t >= {CUT_MEME_END} && t < {CUT_CLOCK_CU_END}) {{
    b3G.style.opacity = 1; b3L.style.opacity = 1;
    const dt = t - {CUT_MEME_END};
    const ang = dt * 56.0;
    document.getElementById('gear1').setAttribute('transform', `rotate(${{ang.toFixed(2)}})`);
    document.getElementById('gear2').setAttribute('transform', `rotate(${{(-ang * 1.5).toFixed(2)}})`);
    document.getElementById('gear3').setAttribute('transform', `rotate(${{(ang * 2.0).toFixed(2)}})`);
    const step = Math.floor(dt / 0.50);
    const sub = (dt % 0.50) / 0.16;
    const tickAng = step * 30.0 + (sub < 1 ? popOver(sub) * 6.0 : 0.0);
    document.getElementById('secHand').setAttribute('transform', `rotate(${{tickAng.toFixed(2)}})`);

    // Oversized arrival (1.42x -> 1.0x) right at 5.72s (-2f ahead of "December" 5.76s!)
    const pArr = snapSettle((t - 5.66) / 0.38);
    // G3 title-demote-to-label starting at 6.70s as 12-month unit strip appears!
    const pDem = softInOut((t - 6.70) / 0.44);
    const hw = document.getElementById('b3HeroWrap');
    const scHero = (t < 5.66 ? 1.38 : (1.42 - 0.42 * pArr)) * (1.0 - 0.46 * pDem);
    const tx = pDem * 12;
    const ty = -pDem * 34;
    hw.style.transform = `translate(${{tx.toFixed(1)}}px, ${{ty.toFixed(1)}}px) scale(${{scHero.toFixed(3)}})`;
    hw.style.opacity = t < 5.56 ? 0.6 : 1;
    document.getElementById('b3Kick').style.opacity = Math.max(0, 1 - pDem * 2.1).toFixed(2);

    // 12fps hand-drawn oval circling "December" (fades quietly during demotion)
    const ovP = softLand((t12 - 5.88) / 0.42);
    S.decOval.el.style.strokeDashoffset = S.decOval.len * (1 - ovP);
    S.decOval.el.style.opacity = Math.max(0, 1 - pDem * 1.8).toFixed(2);

    // Meta line fades out cleanly to hand slot to 12-month unit strip
    document.getElementById('b3Meta').style.opacity = Math.max(0, 1 - pDem * 1.8).toFixed(2);

    // 12-month unit-grid-proportion strip ripples in during "aur sab log wahin hain"
    const mg = document.getElementById('monthGrid');
    mg.style.opacity = pDem.toFixed(2);
    for (let i = 0; i < 12; i++) {{
      const cell = document.getElementById('mc' + i);
      const dot = cell.querySelector('.m-dot');
      const lbl = cell.querySelector('.m-lbl');
      const u = clamp01((t - (6.80 + i * 0.045)) / 0.16);
      const isDec = (i === 11);
      dot.style.transform = `scale(${{(0.6 + 0.4 * softLand(u)).toFixed(3)}})`;
      if (u > 0.05) {{
        dot.style.background = isDec ? '#F5B041' : 'rgba(242,238,230,0.78)';
        dot.style.borderColor = isDec ? '#FFF4DA' : '#F2EEE6';
        dot.style.boxShadow = isDec ? '0 0 24px rgba(245,176,65,0.95)' : 'none';
        lbl.style.color = isDec ? '#F5B041' : 'rgba(242,238,230,0.88)';
      }}
    }}
  }} else {{ b3G.style.opacity = 0; b3L.style.opacity = 0; }}

  // --- Beat 4: Winding Journey Rail + G3 Node Dimming + Converging Arrows + 1x Line Carry ---
  const b4 = document.getElementById('b4Layer');
  if (t >= {CUT_CLOCK_CU_END} && t < {CUT_CLOCK_DIVE_END}) {{
    b4.style.opacity = 1;
    const dt = t - {CUT_CLOCK_CU_END};
    const prog = clamp01((dt - 0.04) / 3.16); // reaches end by 11.34s
    S.rail.el.style.strokeDashoffset = S.rail.len * (1 - prog);
    const pt = S.rail.el.getPointAtLength(S.rail.len * prog);
    const pt1 = S.rail.el.getPointAtLength(S.rail.len * Math.max(0, prog - 0.03));
    const pt2 = S.rail.el.getPointAtLength(S.rail.len * Math.max(0, prog - 0.065));
    document.getElementById('orbHead').setAttribute('cx', pt.x.toFixed(1));
    document.getElementById('orbHead').setAttribute('cy', pt.y.toFixed(1));
    document.getElementById('orbTail1').setAttribute('cx', pt1.x.toFixed(1));
    document.getElementById('orbTail1').setAttribute('cy', pt1.y.toFixed(1));
    document.getElementById('orbTail2').setAttribute('cx', pt2.x.toFixed(1));
    document.getElementById('orbTail2').setAttribute('cy', pt2.y.toFixed(1));

    // popOver nodes + G3 demote older nodes until constellation payoff (11.00s)!
    const thresh = [0.16, 0.36, 0.58, 0.78];
    const allLit = t >= 10.95;
    thresh.forEach((th, i) => {{
      const el = document.getElementById('nd' + i);
      const u = (prog - th) / 0.14;
      if (u > 0) {{
        const s = popOver(clamp01(u));
        const nextActive = (i < 3) && (prog >= thresh[i + 1]);
        const dim = (nextActive && !allLit) ? 1.0 : 0.0;
        const sc = (0.72 + 0.28 * s) * (1.0 - 0.06 * dim);
        el.style.opacity = (Math.min(1, u * 2.5) * (1.0 - 0.36 * dim)).toFixed(2);
        el.style.transform = `scale(${{sc.toFixed(3)}}) translateY(${{((1 - clamp01(u)) * 20).toFixed(1)}}px)`;
        el.style.filter = dim > 0 ? 'blur(1.5px)' : 'none';
      }} else {{ el.style.opacity = 0; }}
    }});

    // 12fps hand-drawn converging arrows framing "kitna kuch hua!" right at 10.62s
    const ap = softLand((t12 - 10.58) / 0.42);
    S.arrL.el.style.strokeDashoffset = S.arrL.len * (1 - ap);
    S.arrR.el.style.strokeDashoffset = S.arrR.len * (1 - ap);

    // 1x Signature line-carry shooting center -> edge right into T5 dip (11.42..11.82s)
    const cp = accelExit((t - 11.40) / 0.40);
    S.carry.el.style.strokeDashoffset = S.carry.len * (1 - cp);
  }} else {{ b4.style.opacity = 0; }}

  // --- Beat 5: word-slot-cycle vertical drum + 12fps terracotta underline ---
  const b5 = document.getElementById('b5Layer');
  if (t >= {CUT_CLOCK_DIVE_END} && t < {CUT_PROOF_END}) {{
    b5.style.opacity = 1;
    let acIdx = 0;
    for (let i = 0; i < CARDS.length; i++) if (t >= CARDS[i][0] && t < CARDS[i][1]) acIdx = i;
    const ac = CARDS[acIdx];
    const dtc = t - ac[0];
    // Vertical drum roll (~8f = 0.27s smooth snapSettle from previous word slot!)
    const prevIdx = Math.max(0, acIdx - 1);
    const drumPos = (acIdx === 0) ? 0 : (prevIdx + snapSettle(dtc / 0.27));
    document.getElementById('b5Drum').style.transform = `translateY(${{(-drumPos * 146).toFixed(1)}}px)`;
    S.b5Line.el.style.strokeDashoffset = S.b5Line.len * (1 - softLand((t12 - ac[0] - 0.04) / 0.30));
    document.getElementById('b5Credit').textContent = ac[3];
    const rip = document.getElementById('tapRipple');
    if (dtc >= 0.10 && dtc < 0.46) {{
      const ru = (dtc - 0.10) / 0.36;
      rip.style.left = (acIdx % 2 === 1 ? 690 : 390) + 'px';
      rip.style.top = (acIdx === 2 ? 915 : 855) + 'px';
      rip.style.opacity = (1 - ru) * 0.86;
      rip.style.transform = `scale(${{0.4 + snapSettle(ru) * 2.2}})`;
    }} else {{ rip.style.opacity = 0; }}
  }} else {{ b5.style.opacity = 0; }}

  // --- Beat 6: 2026->2027 Glint Roll + 12fps Double-Pass Fountain Oval ---
  const b6 = document.getElementById('b6Layer');
  if (t >= {CUT_PROOF_END}) {{
    b6.style.opacity = 1;
    const dt = t - {CUT_PROOF_END};
    const rollP = popOver((dt - 0.16) / 0.50);
    document.getElementById('yrStrip').style.transform = `translateY(${{(-128 * Math.max(0, rollP)).toFixed(1)}}px)`;
    const glPos = 100 - clamp01((dt - 0.48) / 0.72) * 100;
    document.getElementById('glint7').style.backgroundPosition = `${{glPos.toFixed(1)}}% 0`;
    S.end1.el.style.strokeDashoffset = S.end1.len * (1 - softLand((t12 - 15.46) / 0.58));
    S.end2.el.style.strokeDashoffset = S.end2.len * (1 - softLand((t12 - 15.62) / 0.58));
    const bp = popOver(dt / 0.40);
    document.getElementById('b6Block').style.transform = `scale(${{(0.84 + 0.16 * bp).toFixed(3)}})`;
  }} else {{ b6.style.opacity = 0; }}

  // --- Active-Word Focus Pill Captions (Dgh0T2_KxNa discipline) ---
  const capZone = document.getElementById('capZone');
  if (t >= {CUT_PROOF_END}) {{
    capZone.style.opacity = 0;
  }} else {{
    const ph = PHRASES.find(p => t >= p.s && t < p.e);
    if (!ph) {{ capZone.style.opacity = 0; }}
    else {{
      const pIn = snapSettle((t - ph.s) / 0.16);
      capZone.style.opacity = Math.min(1, pIn * 1.4);
      capZone.style.transform = `translateY(${{((1 - pIn) * 12).toFixed(1)}}px)`;
      capZone.style.top = (ph.theme === 'light') ? '1398px' : '1490px';
      let html = '';
      for (const wd of ph.words) {{
        const [txt, ws, we, isHero] = wd;
        const active = (t >= ws && t < we) || (wd === ph.words[ph.words.length - 1] && t >= we);
        const cls = ph.theme === 'light'
          ? (active ? ('light-act' + (isHero ? ' hero' : '')) : 'light-idle')
          : (active ? ('dark-act' + (isHero ? ' hero' : '')) : 'dark-idle');
        html += `<span class="cw ${{cls}}${{isHero && active ? ' serif' : ''}}">${{txt}}</span>`;
      }}
      capZone.innerHTML = html;
    }}
  }}
}};
window.__setTime(0);
window.__READY = true;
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
        if clean.startswith("/vendor/gsap/"):
            return str(GSAP_JS.parent / clean[len("/vendor/gsap/"):])
        if clean.startswith("/vendor/"):
            return str(VENDOR_DIR / clean[len("/vendor/"):])
        return super().translate_path(path)


def decode_f32_stereo_48k(path: Path, ss: float = 0.0, dur: float | None = None, af: str | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error"]
    if ss > 0:
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", str(path)]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    if af:
        cmd += ["-af", af]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", "48000", "-"]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def mix_cinema_audio_v3(out_wav: Path) -> dict:
    """5-Layer Cinema Sound Architecture: VO + 9dB-ducked groove + 0.28s hush + 3-layer impacts + Foley + room tone."""
    sr = 48000
    # L1: Broadcast-EQ'd Voiceover (loudest sustained layer)
    voice = decode_f32_stereo_48k(
        CLEAN_MP4,
        af="highpass=f=85,equalizer=f=3100:t=q:w=1.2:g=2.8,equalizer=f=220:t=q:w=1.0:g=1.4,acompressor=threshold=-18dB:ratio=3.2:attack=5:release=65:makeup=2,lowpass=f=14500",
    )
    n = len(voice)
    dur_s = n / sr
    voice *= (0.86 / max(float(np.max(np.abs(voice))), 1e-6))

    # L2: Mixkit #132 aligned so its 15.96s bass drop slams at t=11.82s
    music = decode_f32_stereo_48k(MUSIC_MP3, ss=MUSIC_OFFSET_S, dur=dur_s)
    if len(music) < n:
        music = np.pad(music, ((0, n - len(music)), (0, 0)))
    music = music[:n]
    music *= (0.74 / max(float(np.max(np.abs(music))), 1e-6))

    # Fixed 9 dB speech-envelope duck (80ms attack / 300ms release, per sound-sync.md §4a!)
    t_arr = np.arange(n, dtype=np.float32) / sr
    v_abs = np.abs(voice[:, 0])
    hop = int(sr * 0.01)
    env = np.zeros(n, dtype=np.float32)
    cur = 0.0
    a_c = math.exp(-1.0 / (0.080 * sr / hop))
    r_c = math.exp(-1.0 / (0.300 * sr / hop))
    for i in range(0, n, hop):
        blk = float(np.mean(v_abs[i:i + hop]))
        tgt = 1.0 if blk > 0.032 else 0.0
        cur = (a_c * cur + (1.0 - a_c) * tgt) if tgt > cur else (r_c * cur + (1.0 - r_c) * tgt)
        env[i:i + hop] = cur
    duck_lin = 10.0 ** ((-9.0 * env) / 20.0)  # exactly -9 dB during speech!
    drop_boost = np.where(t_arr >= CUT_CLOCK_DIVE_END, 1.38, 0.90)
    # 0.28s intentional pre-drop hush right in the natural speech pause (11.52..11.80s -> -13 dB!)
    hush = np.where((t_arr >= 11.52) & (t_arr < 11.80), 0.22, 1.0)
    fade_in = np.clip(t_arr / 0.14, 0.0, 1.0)
    fade_out = np.clip((dur_s - t_arr) / 0.22, 0.0, 1.0)
    music *= (0.40 * duck_lin * drop_boost * hush * fade_in * fade_out)[:, None]

    # L5: Subtle warm room-tone/vinyl floor (-31 dB) unifying cuts & breaths
    rng_a = np.random.default_rng(42)
    pink = rng_a.normal(0.0, 1.0, (n, 2)).astype(np.float32)
    # Simple warm low-pass smoothing
    room = np.zeros_like(pink)
    acc = np.zeros(2, dtype=np.float32)
    for step in range(0, n, 4):
        acc = 0.85 * acc + 0.15 * pink[step]
        room[step:step + 4] = acc
    room *= (10.0 ** (-31.0 / 20.0)) / max(float(np.std(room)), 1e-6) * 0.25

    # L3 + L4: 3x Ric Viers 3-layer hero impacts + cohesive tactile Foley
    sfx = np.zeros((n, 2), dtype=np.float32)
    cache = {}

    def load_sfx(rel: str, af: str | None = None):
        key = (rel, af)
        if key not in cache:
            p = SFX_DIR / rel
            if not p.exists():
                cache[key] = None
            else:
                x = decode_f32_stereo_48k(p, af=af)
                pk = max(float(np.max(np.abs(x))), 1e-6)
                cache[key] = x / pk
        return cache[key]

    def place(rel: str, ts: float, gain_db: float, end_align: bool = False, af: str | None = None):
        x = load_sfx(rel, af=af)
        if x is None:
            return
        xg = x * (10.0 ** (gain_db / 20.0))
        i0 = int(round((ts - len(xg) / sr) * sr)) if end_align else int(round(ts * sr))
        if i0 < 0:
            xg = xg[-i0:]
            i0 = 0
        if i0 >= n:
            return
        ln = min(len(xg), n - i0)
        sfx[i0:i0 + ln] += xg[:ln]

    def place_3layer_impact(ts: float, scale_db: float = 0.0):
        # Ric Viers 3-layer stack: (a) Transient snap + (b) Sub body + (c) Air shimmer tail
        place("click/fs788933.ogg", ts, -6.5 + scale_db, False)
        place("impact/fs-177242-cinematic-impact.ogg", ts, -5.0 + scale_db, False, af="lowpass=f=180")
        place("transition/fs-816262-broomstick-whoosh-3-quiet-okm1.ogg", max(0.0, ts - 0.02), -11.0 + scale_db, False)

    # Hero 3-layer impacts (ONLY 3 hand-picked moments!)
    place_3layer_impact(4.80, -1.8)   # "duniya"
    place_3layer_impact(5.74, -2.5)   # "December" slam
    place_3layer_impact(CUT_CLOCK_DIVE_END, 0.0)  # Massive Cream Desk Drop!

    cues = [
        # Beat 1: optical lock
        ("whoosh/fs-127197-fast-simple-chop-5-aif.ogg", 0.01, -9.0, False),
        ("click/kenney-interface-click-001.ogg", 0.29, -8.5, False),
        ("transition/fs-702773-swipe-wav.ogg", CUT_HOOK_END - 0.08, -7.2, False),
        # Beat 2: marker strike-through
        ("whoosh/fs-683101-quick-woosh.ogg", 4.98, -11.0, False),
        ("pop/kenney-interface-drop-001.ogg", 5.08, -9.5, False),
        ("transition/fs-786514-swoosh-v2.ogg", CUT_MEME_END - 0.09, -7.0, False),
        # Beat 3: clock ticks + sparse 12-month cascade ticks
        ("tick/fs384187.ogg", 6.00, -12.0, False),
        ("tick/fs528561.ogg", 6.50, -12.0, False),
        ("tick/fs721514.ogg", 6.84, -12.0, False),
        ("tick/fs384187.ogg", 7.06, -12.5, False),
        ("tick/fs528561.ogg", 7.34, -11.5, False),
        ("tick/fs721514.ogg", 7.50, -12.0, False),
        # Beat 4: carried-orb launch + popOver node cues + riser into hush/drop
        ("whoosh/fs-683101-quick-woosh.ogg", CUT_CLOCK_CU_END - 0.08, -7.5, False),
        ("pop/fs-824189-pop-in-sfx.ogg", 8.80, -10.0, False),
        ("pop/kenney-interface-drop-001.ogg", 9.48, -10.0, False),
        ("pop/kenney-interface-drop-002.ogg", 10.22, -10.0, False),
        ("pop/kenney-interface-drop-003.ogg", 10.88, -9.5, False),
        ("riser/fs-464250-echo-chromatic-riser-wav.ogg", 11.52, -11.5, True),
        # Beat 5: Crisp speech-locked paper-flick / shutter transients on EVERY card flip!
        ("transition/fs-850347-swipe-various.ogg", 13.10, -7.0, False),
        ("click/kenney-interface-click-001.ogg", 13.15, -6.5, False),
        ("transition/fs-683096-woosh.ogg", 13.64, -7.5, False),
        ("click/kenney-interface-click-001.ogg", 13.69, -6.5, False),
        ("transition/fs-850347-swipe-various.ogg", 14.23, -7.5, False),
        ("click/kenney-interface-click-001.ogg", 14.28, -6.5, False),
        ("pop/kenney-interface-pluck-001.ogg", 14.48, -9.5, False),
        # Beat 6: return whip + shimmer oval
        ("transition/fs-786514-swoosh-v2.ogg", CUT_PROOF_END - 0.09, -7.2, False),
        ("ding/kenney-interface-glass-001.ogg", 15.46, -10.5, False),
        ("ding/fs-349504-triangle-open-04.ogg", 15.70, -11.0, False),
    ]
    for rel, ts, gdb, end_al in cues:
        place(rel, ts, gdb, end_al)

    mix = np.tanh((voice + music + sfx + room) * 1.06)
    mix *= (0.89 / max(float(np.max(np.abs(mix))), 1e-6))
    pcm16 = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return {
        "layers": 5,
        "hero_3layer_impacts": 3,
        "foley_cues": len(cues),
        "music": "Mixkit #132 Hazy After Hours (offset 4.14s, 9dB fixed speech duck, 0.28s hush 11.52-11.80s)",
    }


def render_frame_at(
    t: float, ufi: int, ufr: np.ndarray, masks: np.ndarray, tracker: FaceTracker,
    loft_raw: np.ndarray, clock_raw: np.ndarray, desk_raw: np.ndarray,
    clips: dict[str, ClipReader], pg, rng: np.random.Generator
) -> np.ndarray:
    ex, ey = tracker.at(t)
    m = masks[min(ufi, len(masks) - 1)]

    pg.evaluate("(t) => { window.__setTime(t); window.__setPass('back'); }", t)
    ov_b = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)

    if t < CUT_HOOK_END:
        u = _smoothstep(0.0, CUT_HOOK_END, t)
        # Continuous G1 camera push (1.00 -> 1.07) after snap punch
        punch = 1.18 - 0.18 * ease_snap_settle(t / 0.38)
        bg = cover_fit(loft_raw, W, H, zoom=punch * (1.00 + 0.07 * u), cx_frac=0.50 + 0.07 * u, cy_frac=0.45)
        bg = add_dust_motes(bg, t, count=34, alpha=0.45)
        bg = blend_bgra(bg, ov_b)
        canvas = composite_speaker(bg, ufr, m, ex, ey, mode="loft", zoom=1.00 + 0.07 * u, x_shift=int(round(-16 * u)))

    elif t < CUT_MEME_END:
        dt = t - CUT_HOOK_END
        u = _smoothstep(0.0, CUT_MEME_END - CUT_HOOK_END, dt)
        bg = cover_fit(loft_raw, W, H, zoom=1.18 + 0.10 * u, cx_frac=0.40 + 0.06 * u, cy_frac=0.34)
        bg = (cv2.GaussianBlur(bg, (45, 45), 0).astype(np.float32) * 0.25).astype(np.uint8)
        bg = add_dust_motes(bg, t, count=22, alpha=0.32)
        mfr = clips["meme"].get(int(dt * FPS))
        pin = ease_snap_settle(dt / 0.26)
        pout = ease_accel_exit((dt - 2.38) / 0.26) if dt > 2.38 else 0.0
        cx = W // 2 - int(round(pout * 760))
        cy = int(round(940 + (1.0 - pin) * 116))
        sc = 0.94 + 0.09 * u
        canvas = paste_editorial_card(
            bg, mfr, cx, cy, int(896 * sc), int(622 * sc),
            angle_deg=-2.0 + 3.2 * u - pout * 9.0,
            radius=28, border_rgba=(245, 176, 65, 195), border_w=4,
            shadow_alpha=145, shadow_off=(0, 30), fit_mode="cover", inner_hairline=True,
        )

    elif t < CUT_CLOCK_CU_END:
        dt = t - CUT_MEME_END
        u = _smoothstep(0.0, CUT_CLOCK_CU_END - CUT_MEME_END, dt)
        bg = cover_fit(clock_raw, W, H, zoom=1.02 + 0.11 * u, cx_frac=0.50, cy_frac=0.30 + 0.04 * u, angle_deg=-2.8 + 5.6 * u)
        bg = add_dust_motes(bg, t, count=26, alpha=0.38)
        bg = blend_bgra(bg, ov_b)
        rise = int(round((1.0 - ease_snap_settle(dt / 0.30)) * 96))
        canvas = composite_speaker(bg, ufr, m, ex, ey, mode="clock", zoom=1.00 + 0.06 * u, y_shift=rise)

    elif t < CUT_CLOCK_DIVE_END:
        dt = t - CUT_CLOCK_CU_END
        u = _smoothstep(0.0, CUT_CLOCK_DIVE_END - CUT_CLOCK_CU_END, dt)
        bg = cover_fit(clock_raw, W, H, zoom=1.08 + 0.34 * u, cx_frac=0.50, cy_frac=0.44 + 0.09 * u, angle_deg=2.2 - 4.4 * u)
        bg = (cv2.GaussianBlur(bg, (15, 15), 0).astype(np.float32) * 0.42).astype(np.uint8)
        canvas = add_dust_motes(bg, t, count=42, alpha=0.50)

    elif t < CUT_PROOF_END:
        dt = t - CUT_CLOCK_DIVE_END
        u = _smoothstep(0.0, CUT_PROOF_END - CUT_CLOCK_DIVE_END, dt)
        canvas = cover_fit(desk_raw, W, H, zoom=1.00 + 0.07 * u, cx_frac=0.50, cy_frac=0.50)
        idx = next((i for i, c in enumerate(PROOF_CARDS) if c[0] <= t < c[1]), 0)
        # rack-focus-pair: real Gaussian defocus on parked left card so depth separates proof!
        if idx > 0:
            ps, _, pk, _ = PROOF_CARDS[idx - 1]
            pfr = clips[pk].get(int((t - ps) * FPS))
            canvas = paste_editorial_card(
                canvas, pfr, W // 2 - 72, 864, 824, 436,
                angle_deg=-4.2 if idx % 2 == 1 else 3.8, radius=18,
                border_rgba=(22, 21, 19, 130), border_w=2,
                shadow_alpha=52, shadow_off=(0, 14), opacity=0.48,
                fit_mode="stretch", blur_k=9,
            )
        cs, _, ck, _ = PROOF_CARDS[idx]
        p = ease_snap_settle((t - cs) / 0.22)
        cfr = clips[ck].get(int((t - cs) * FPS))
        off_x = int(round((1.0 - p) * (360 if idx % 2 == 0 else -360)))
        ang = (1.0 - p) * (8.0 if idx % 2 == 0 else -8.0) + (-1.2 if idx % 2 == 0 else 1.2)
        canvas = paste_editorial_card(
            canvas, cfr, W // 2 + off_x, 898, 938, 496,
            angle_deg=ang, radius=20, border_rgba=(22, 21, 19, 240), border_w=3,
            shadow_alpha=104, shadow_off=(0, 26), opacity=1.0,
            fit_mode="stretch", inner_hairline=True,
        )

    else:
        dt = t - CUT_PROOF_END
        u = _smoothstep(0.0, 16.80 - CUT_PROOF_END, dt)
        # Settle smoothly back toward exact Frame 0 framing (zoom=1.00!) for seamless replay loop
        bg = cover_fit(loft_raw, W, H, zoom=1.14 - 0.14 * ease_soft_land(dt / 0.65), cx_frac=0.50, cy_frac=0.45)
        bg = add_dust_motes(bg, t, count=34, alpha=0.45)
        bg = blend_bgra(bg, ov_b)
        canvas = composite_speaker(bg, ufr, m, ex, ey, mode="loft", zoom=1.06 - 0.06 * u)

    pg.evaluate("() => window.__setPass('front')")
    ov_f = cv2.imdecode(np.frombuffer(pg.screenshot(type="png", omit_background=True, animations="disabled"), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    canvas = blend_bgra(canvas, ov_f)
    canvas = apply_camera_rig(canvas, t)

    noise = rng.normal(0.0, 3.0, (H // 2, W // 2, 1)).astype(np.float32)
    noise = cv2.resize(noise, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
    return np.clip(canvas.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def make_sheet(paths: list[tuple[float, str, Path]], out_jpg: Path) -> None:
    tw, th = 360, 640
    cols = 4
    rows = (len(paths) + cols - 1) // cols
    sheet = np.full((rows * th + (rows + 1) * 16, cols * tw + (cols + 1) * 16, 3), (14, 15, 17), np.uint8)
    for i, (ts, lbl, p) in enumerate(paths):
        im = cv2.imread(str(p))
        if im is None:
            continue
        cell = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(cell, (8, th - 42), (min(tw - 8, 18 + len(lbl) * 11 + 65), th - 8), (14, 15, 17), -1)
        cv2.putText(cell, f"{ts:.1f}s · {lbl}", (14, th - 19), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (65, 176, 245), 2, cv2.LINE_AA)
        r, c = divmod(i, cols)
        y0, x0 = 16 + r * (th + 16), 16 + c * (tw + 16)
        sheet[y0:y0 + th, x0:x0 + tw] = cell
    cv2.imwrite(str(out_jpg), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 92])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    OV_DIR.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    (OV_DIR / "ov.html").write_text(build_html(), encoding="utf-8")

    masks = np.load(MASKS_NPY)
    tracker = FaceTracker(FACE_JSON)
    loft_raw = cv2.imread(str(ASSETS / "studio_loft.jpg"))
    clock_raw = cv2.imread(str(ASSETS / "clock_relic.jpg"))
    desk_raw = cv2.imread(str(ASSETS / "cream_desk.jpg"))
    clips = {
        "meme": ClipReader(MEME_MP4, 0),
        "tech": ClipReader(BR_DIR / "live_tech_mashable.mp4", 6),
        "news": ClipReader(BR_DIR / "live_news_wiki_2026.mp4", 6),
        "cricket": ClipReader(BR_DIR / "live_cricket_2026.mp4", 40),
        "memes": ClipReader(BR_DIR / "live_memes_2026.mp4", 66),
    }

    cap_user = cv2.VideoCapture(str(CLEAN_MP4))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(_VendorSrv, directory=str(OV_DIR)))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    rng = np.random.default_rng(11)

    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--disable-dev-shm-usage"])
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.goto(f"http://127.0.0.1:{port}/ov.html", wait_until="load")
            pg.wait_for_function("() => window.__READY === true")
            pg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            targets = [
                (0.32, "RETICLE LOCK"),
                (5.22, "STRIKE SLASH"),
                (6.05, "DEC OVAL"),
                (7.60, "G3 12-MONTH"),
                (11.18, "4 NODES+ARROWS"),
                (11.82, "T5 GREY DIP"),
                (13.95, "DRUM + RACK"),
                (16.05, "2027 GLINT"),
            ]
            if args.stills:
                sd = WORK / "stills"
                sd.mkdir(exist_ok=True)
                saved = []
                for ts, lbl in targets:
                    ufi = int(round(ts * FPS))
                    cap_user.set(cv2.CAP_PROP_POS_FRAMES, ufi)
                    ok, ufr = cap_user.read()
                    if not ok:
                        continue
                    fr = render_frame_at(ts, ufi, ufr, masks, tracker, loft_raw, clock_raw, desk_raw, clips, pg, rng)
                    op = sd / f"v3_{ts:.2f}.jpg"
                    cv2.imwrite(str(op), fr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                    saved.append((ts, lbl, op))
                make_sheet(saved, OUT_SHEET)
                print(json.dumps({"mode": "stills", "sheet": str(OUT_SHEET), "sec": round(time.time() - t0, 1)}))
            else:
                wav = WORK / "mix_v3_cinema.wav"
                aud = mix_cinema_audio_v3(wav)
                ff = subprocess.Popen([
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
                    "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                    "-i", str(wav),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
                    "-af", "loudnorm=I=-14:TP=-1.2:LRA=11", "-shortest",
                    str(OUT_MP4),
                ], stdin=subprocess.PIPE)
                ufi = 0
                while True:
                    ok, ufr = cap_user.read()
                    if not ok:
                        break
                    t = ufi / FPS
                    fr = render_frame_at(t, ufi, ufr, masks, tracker, loft_raw, clock_raw, desk_raw, clips, pg, rng)
                    ff.stdin.write(fr.tobytes())
                    ufi += 1
                    if ufi % 100 == 0:
                        print(f"[warm_film_v3] frame {ufi} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
                ff.stdin.close()
                ff.wait()

                cap_out = cv2.VideoCapture(str(OUT_MP4))
                saved = []
                fd = WORK / "final_kf"
                fd.mkdir(exist_ok=True)
                for ts, lbl in targets:
                    cap_out.set(cv2.CAP_PROP_POS_FRAMES, int(round(ts * FPS)))
                    ok, fr = cap_out.read()
                    if ok:
                        kp = fd / f"kf_{ts:.2f}.jpg"
                        cv2.imwrite(str(kp), fr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                        saved.append((ts, lbl, kp))
                cap_out.release()
                make_sheet(saved, RUN_DIR / "v3_contact_sheet.jpg")
                print("DONE:", json.dumps({
                    "video": str(OUT_MP4),
                    "sheet": str(RUN_DIR / "v3_contact_sheet.jpg"),
                    "frames": ufi,
                    "dur_sec": round(ufi / FPS, 2),
                    "size_mb": round(OUT_MP4.stat().st_size / (1024 * 1024), 2),
                    "render_sec": round(time.time() - t0, 1),
                    "audio": aud,
                }))
            b.close()
    finally:
        cap_user.release()
        for c in clips.values():
            c.close()
        srv.shutdown()
        srv.server_close()
        gc.collect()


if __name__ == "__main__":
    main()
