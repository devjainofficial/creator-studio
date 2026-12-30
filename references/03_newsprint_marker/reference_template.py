#!/usr/bin/env python3
"""
EP_NEW_RUN v2: Newsprint Marker Edition with REAL Original Viral Meme Cold-Open Hook!
  - 0.00 - 2.20s: REAL original "Abey '26 mein toh duniya khatam hai!" Chacha clip WITH HIS REAL AUDIO
                  inside a broadsheet Newsprint Marker front-page clipping!
  - 2.20 - 19.03s: User's denoised 16.83s take (YuNet eye-line locked, 238px head drift eliminated!)
                  in crisp #F5F1E8 archival paper + #141413 ink + #FFBE0B left-to-right marker swipe captions
                  + #1D4ED8 cobalt source tags + #B53318 crimson rubber stamp:
      * 2.20 - 6.05:  Muted loop of Chacha pointing -> "saal ke start mein ye wali reel..."
      * 6.05 - 7.78:  Meme freeze + crimson "PREDICTED!" stamp -> "'26 mein toh duniya khatam hai!"
      * 7.78 - 10.30: Flip Calendar JAN 01 -> DEC 30 + "STILL HERE ✓" -> "Ab December aa gaya hai..."
      * 10.30 - 14.20: Broadsheet 2026 REWIND 4-card filmstrip (DEC->JAN) -> "peeche mud ke dekho..."
      * 14.20 - 15.34: LIVE Mashable India ("From iPhone Duo To GPT-6", Dec 30) -> "tech ho,"
      * 15.34 - 15.86: LIVE Wikipedia "2026 in India" -> "news ho,"
      * 15.86 - 16.48: LIVE SportsLine T20 WC Trophy + Dhoni -> "cricket ho,"
      * 16.48 - 17.42: LIVE Google Top Memes "67" + Nihilist Penguin -> "random memes ho,"
      * 17.42 - 19.03: 4-Quadrant Broadsheet Collage (TOP-LEFT tags!) + "NOTHING STOPS → 2027"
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
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, "/home/antigravity/video-skills-bench")
from studio_lib import (  # noqa: E402
    SR, VENDOR_DIR, add_sfx_at, sfx_boom, sfx_pop, sfx_whoosh, sfx_chime,
    load_audio_mono_44k, save_stereo_wav,
)

W, H, FPS = 1080, 1920, 30
PAPER_BGR = (232, 241, 245)  # #F5F1E8
HOOK_DUR = 2.20
HOOK_FRAMES = 66  # 2.20s * 30fps exact!

EP = Path("/home/antigravity/raw-video-studio/ep_new_run")
CLEAN_MP4 = EP / "work/clean_cut_1200.mp4"
MEME_MP4 = EP / "broll_v2/hook_meme_clean.mp4"
FACE_JSON = EP / "work/face_stats.json"
BR = EP / "broll"
OUT_MP4 = EP / "exports/ep_2026_newsprint_meme.mp4"
OUT_SHEET = EP / "sheets/newsprint_v2_sheet.jpg"
OV_DIR = EP / "work/ov_newsprint_v2"
OV_DIR.mkdir(parents=True, exist_ok=True)

# Cold-open meme captions (0.00 - 2.20s)
MEME_WORDS = [
    {"w": "“Abey", "s": 0.02, "e": 0.36},
    {"w": "'26", "s": 0.36, "e": 0.66},
    {"w": "mein", "s": 0.66, "e": 0.90},
    {"w": "toh", "s": 0.90, "e": 1.08},
    {"w": "duniya", "s": 1.08, "e": 1.42},
    {"w": "khatam", "s": 1.42, "e": 1.72},
    {"w": "hai!”", "s": 1.72, "e": 2.18},
]

# User words shifted by +HOOK_DUR (2.20s)
USER_WORDS_BASE = [
    {"w": "Bhai,", "s": 0.16, "e": 0.42}, {"w": "saal", "s": 0.42, "e": 0.64},
    {"w": "ke", "s": 0.64, "e": 0.76}, {"w": "start", "s": 0.76, "e": 1.06},
    {"w": "mein", "s": 1.06, "e": 1.24}, {"w": "sab", "s": 1.24, "e": 1.44},
    {"w": "log", "s": 1.44, "e": 1.66}, {"w": "ye", "s": 1.66, "e": 1.80},
    {"w": "wali", "s": 1.80, "e": 2.02}, {"w": "reel", "s": 2.02, "e": 2.24},
    {"w": "dekh", "s": 2.24, "e": 2.44}, {"w": "kar", "s": 2.44, "e": 2.58},
    {"w": "has", "s": 2.58, "e": 2.74}, {"w": "rahe", "s": 2.74, "e": 2.94},
    {"w": "the.", "s": 2.94, "e": 3.12}, {"w": "Hai", "s": 3.18, "e": 3.30},
    {"w": "na?", "s": 3.30, "e": 3.60},
    {"w": "'26", "s": 4.06, "e": 4.32}, {"w": "mein", "s": 4.32, "e": 4.52},
    {"w": "toh", "s": 4.52, "e": 4.68}, {"w": "duniya", "s": 4.68, "e": 4.96},
    {"w": "khatam", "s": 4.96, "e": 5.18}, {"w": "hai!", "s": 5.18, "e": 5.48},
    {"w": "Ab", "s": 5.62, "e": 5.78}, {"w": "December", "s": 5.78, "e": 6.14},
    {"w": "aa", "s": 6.14, "e": 6.26}, {"w": "gaya", "s": 6.26, "e": 6.44},
    {"w": "hai,", "s": 6.44, "e": 6.68},
    {"w": "aur", "s": 6.84, "e": 7.02}, {"w": "sab", "s": 7.02, "e": 7.24},
    {"w": "log", "s": 7.24, "e": 7.44}, {"w": "wahin", "s": 7.44, "e": 7.64},
    {"w": "hain.", "s": 7.64, "e": 7.98},
    {"w": "Par", "s": 8.18, "e": 8.34}, {"w": "ek", "s": 8.34, "e": 8.46},
    {"w": "baar", "s": 8.46, "e": 8.68}, {"w": "peeche", "s": 8.68, "e": 9.02},
    {"w": "mud", "s": 9.02, "e": 9.20}, {"w": "ke", "s": 9.20, "e": 9.34},
    {"w": "dekho,", "s": 9.34, "e": 9.72},
    {"w": "toh", "s": 10.02, "e": 10.22}, {"w": "is", "s": 10.22, "e": 10.36},
    {"w": "saal", "s": 10.36, "e": 10.64}, {"w": "kitna", "s": 10.64, "e": 10.94},
    {"w": "kuch", "s": 10.94, "e": 11.20}, {"w": "ho", "s": 11.20, "e": 11.34},
    {"w": "gaya.", "s": 11.34, "e": 11.82},
    {"w": "Matlab", "s": 12.04, "e": 12.38}, {"w": "tech", "s": 12.38, "e": 12.74},
    {"w": "ho,", "s": 12.74, "e": 13.06},
    {"w": "news", "s": 13.18, "e": 13.44}, {"w": "ho,", "s": 13.44, "e": 13.64},
    {"w": "cricket", "s": 13.66, "e": 14.04}, {"w": "ho,", "s": 14.04, "e": 14.24},
    {"w": "random", "s": 14.28, "e": 14.58}, {"w": "memes", "s": 14.58, "e": 14.84},
    {"w": "ho —", "s": 14.84, "e": 15.20},
    {"w": "kuch", "s": 15.36, "e": 15.58}, {"w": "bhi", "s": 15.58, "e": 15.86},
    {"w": "ruk", "s": 15.86, "e": 16.10}, {"w": "nahi", "s": 16.10, "e": 16.30},
    {"w": "raha", "s": 16.30, "e": 16.48}, {"w": "hai.", "s": 16.48, "e": 16.80},
]

CUT_TIMES = [2.20, 6.05, 7.78, 10.30, 14.20, 15.34, 15.86, 16.48, 17.42]


def build_chunks() -> list[dict]:
    chunks = [{"s": 0.0, "e": HOOK_DUR, "words": MEME_WORDS, "meme": True}]
    shifted = [{"w": x["w"], "s": round(x["s"] + HOOK_DUR, 2), "e": round(x["e"] + HOOK_DUR, 2)} for x in USER_WORDS_BASE]
    groups = [
        (0, 5), (5, 10), (10, 15), (15, 17),
        (17, 23), (23, 28), (28, 33), (33, 40), (40, 47),
        (47, 50), (50, 52), (52, 54), (54, 57), (57, 63),
    ]
    for a, b in groups:
        ws = shifted[a:b]
        nxt_s = shifted[b]["s"] if b < len(shifted) else ws[-1]["e"] + 0.12
        chunks.append({"s": ws[0]["s"], "e": min(nxt_s, ws[-1]["e"] + 0.35), "words": ws, "meme": False})
    return chunks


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

    def at(self, ut: float) -> tuple[float, float]:
        return float(np.interp(ut, self.ts, self.exs)), float(np.interp(ut, self.ts, self.eys))


def eye_crop(fr: np.ndarray, tw: int, th: int, ex: float, ey: float, zoom: float = 1.08, ty: float = 0.38) -> np.ndarray:
    sh, sw = fr.shape[:2]
    if (tw / th) < (sw / sh):
        ch_b = sh
        cw_b = sh * (tw / th)
    else:
        cw_b = sw
        ch_b = sw * (th / tw)
    cw = max(220, int(round(cw_b / zoom)))
    ch = max(220, int(round(ch_b / zoom)))
    x0 = max(0, min(sw - cw, int(round(ex - 0.50 * cw))))
    y0 = max(0, min(sh - ch, int(round(ey - ty * ch))))
    return cv2.resize(fr[y0:y0 + ch, x0:x0 + cw], (tw, th), interpolation=cv2.INTER_CUBIC)


def grade_paper(bgr: np.ndarray) -> np.ndarray:
    f = bgr.astype(np.float32) / 255.0
    f = np.clip((f - 0.5) * 1.08 + 0.51, 0.0, 1.0)
    f = np.clip(f * 0.96 + 0.025, 0.0, 1.0)
    f[:, :, 2] = np.clip(f[:, :, 2] * 1.032, 0.0, 1.0)
    f[:, :, 1] = np.clip(f[:, :, 1] * 1.010, 0.0, 1.0)
    f[:, :, 0] = np.clip(f[:, :, 0] * 0.965, 0.0, 1.0)
    return (f * 255.0).astype(np.uint8)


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


def paste_print(
    canvas: np.ndarray, fr: np.ndarray, x: int, y: int, w: int, h: int,
    radius: int = 10, angle: float = 0.0, border_rgb=(20, 20, 19), border_w: int = 4, shadow_off: int = 10,
) -> np.ndarray:
    """Crisp editorial hard-offset print shadow (signature Newsprint Marker aesthetic!)."""
    resized = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
    pad = 42
    cw, ch = w + pad * 2, h + pad * 2
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if shadow_off > 0:
        d.rounded_rectangle([pad + shadow_off, pad + shadow_off, pad + w + shadow_off, pad + h + shadow_off],
                            radius=radius, fill=(207, 200, 185, 255))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    vid = Image.fromarray(cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)).convert("RGBA")
    vid.putalpha(m)
    im.paste(vid, (pad, pad), vid)
    if border_w > 0:
        d.rounded_rectangle([pad - 1, pad - 1, pad + w, pad + h], radius=radius + 1, outline=(*border_rgb, 255), width=border_w)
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


def build_html(chunks: list[dict]) -> str:
    tpl = """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Playfair Display'; font-weight:700; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Playfair Display'; font-weight:900; src:url('/vendor/node_modules/@fontsource/playfair-display/files/playfair-display-latin-900-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:600; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:700; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:600; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:700; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2') format('woff2'); }

:root { --paper:#F5F1E8; --ink:#141413; --muted:#524E46; --cobalt:#1D4ED8; --hi:#FFBE0B; --red:#B53318; --rule:#CFC8B9; }
* { box-sizing:border-box; }
html,body { width:1080px; height:1920px; margin:0; overflow:hidden; background:transparent; font-family:'Inter',sans-serif; color:var(--ink); }
.serif { font-family:'Playfair Display',serif; }
.mono { font-family:'JetBrains Mono',monospace; }

/* Persistent Editorial Masthead */
#masthead { position:absolute; left:52px; right:52px; top:50px; padding-bottom:12px; border-bottom:3px solid var(--ink); display:flex; justify-content:space-between; align-items:flex-end; z-index:45; }
.mh-title { font-size:30px; font-weight:900; letter-spacing:1.2px; }
.mh-meta { font-size:17px; font-weight:700; color:var(--muted); letter-spacing:1px; }
.mh-subrule { position:absolute; left:52px; right:52px; top:106px; border-top:1px solid var(--ink); z-index:45; }

/* Beat 0: Cold-Open Viral Meme Front Page (0.00 - 2.20s) */
#coldHead { position:absolute; left:56px; right:56px; top:142px; text-align:center; opacity:0; z-index:30; }
.ch-kicker { display:inline-block; background:var(--red); color:#FFFFFF; padding:7px 16px; border-radius:4px; font-size:17px; font-weight:800; letter-spacing:1.6px; margin-bottom:18px; }
.ch-h1 { font-size:90px; font-weight:900; line-height:0.98; letter-spacing:-2px; color:var(--ink); }
.mark-wrap { position:relative; display:inline-block; z-index:1; }
.mark-bg { position:absolute; left:-10px; right:-10px; bottom:4px; height:72%; background:var(--hi); z-index:-1; border-radius:6px; transform:scaleX(0); transform-origin:left center; }
.ch-sub { margin-top:18px; font-size:27px; font-weight:600; color:var(--muted); }
#coldTag { position:absolute; left:56px; right:56px; top:1126px; display:flex; justify-content:space-between; align-items:center; opacity:0; z-index:30; }
.src-pill { padding:8px 16px; border:2px solid var(--cobalt); background:#FFFFFF; color:var(--cobalt); border-radius:6px; font-size:17px; font-weight:800; letter-spacing:1px; }
.sound-pill { padding:8px 16px; background:var(--hi); border:2px solid var(--ink); color:var(--ink); border-radius:6px; font-size:17px; font-weight:800; letter-spacing:0.8px; }

/* Reusable Broadsheet Figure Header for Split Beats */
#figBar { position:absolute; left:56px; right:56px; top:130px; display:flex; justify-content:space-between; align-items:center; opacity:0; z-index:32; }
.fb-left { font-size:24px; font-weight:900; color:var(--ink); }
.fb-src { padding:6px 13px; border:2px solid var(--cobalt); background:#FFFFFF; color:var(--cobalt); border-radius:6px; font-size:15px; font-weight:800; letter-spacing:0.8px; }

/* Beat 2: Crimson Rubber Stamp over Meme Freeze (6.05 - 7.78s) */
#stampWrap { position:absolute; left:56px; right:56px; top:488px; text-align:center; opacity:0; z-index:36; }
.stamp-box { display:inline-block; padding:12px 42px; border:9px solid var(--red); border-radius:12px; color:var(--red); font-size:74px; font-weight:900; letter-spacing:5px; transform:rotate(-7deg); background:rgba(245,241,232,0.95); box-shadow:0 12px 26px rgba(0,0,0,0.28); }

/* Beat 3: Broadsheet Calendar Flip JAN 01 -> DEC 30 (7.78 - 10.30s) */
#calCard { position:absolute; left:56px; right:56px; top:198px; height:510px; background:#FFFFFF; border:3px solid var(--ink); box-shadow:10px 10px 0 var(--rule); border-radius:12px; display:flex; flex-direction:column; align-items:center; justify-content:center; opacity:0; z-index:32; }
.cal-row { display:flex; align-items:center; gap:30px; }
.cal-box { width:246px; height:214px; border:3px solid var(--ink); border-radius:14px; overflow:hidden; display:flex; flex-direction:column; background:var(--paper); }
.cal-top { height:54px; background:var(--red); color:#FFFFFF; font-size:24px; font-weight:900; letter-spacing:2px; display:flex; align-items:center; justify-content:center; }
.cal-top.dec { background:var(--cobalt); }
.cal-num { flex:1; display:flex; align-items:center; justify-content:center; font-size:94px; font-weight:900; letter-spacing:-4px; color:var(--ink); }
.cal-arrow { font-size:58px; font-weight:900; color:var(--ink); }
.still-pill { margin-top:34px; padding:12px 34px; background:var(--hi); border:3px solid var(--ink); border-radius:8px; font-size:36px; font-weight:900; letter-spacing:2px; box-shadow:5px 5px 0 var(--ink); }
.cal-note { margin-top:16px; font-size:24px; font-weight:700; color:var(--muted); }

/* Beat 4: Rewind Headline Strip (10.30 - 14.20s) */
#rwStrip { position:absolute; left:56px; right:56px; top:654px; display:flex; justify-content:space-between; align-items:center; opacity:0; z-index:35; }
.rw-chip { padding:10px 20px; border:2.5px solid var(--ink); border-radius:8px; font-size:22px; font-weight:900; background:var(--hi); box-shadow:4px 4px 0 var(--ink); }
.rw-mo { padding:10px 20px; border:2.5px solid var(--ink); border-radius:8px; font-size:22px; font-weight:900; background:#FFFFFF; color:var(--cobalt); }

/* Rapid-fire Bottom Annotation Chip inside Broadsheet area */
#annRow { position:absolute; left:56px; right:56px; top:688px; display:flex; justify-content:center; opacity:0; z-index:35; }
.ann-chip { padding:10px 22px; background:var(--hi); border:2.5px solid var(--ink); border-radius:8px; font-size:22px; font-weight:900; color:var(--ink); box-shadow:4px 4px 0 var(--ink); }

/* Beat 9: 4-Quadrant Labels cleanly at TOP-LEFT (zero text clipping!) */
#quadTags { position:absolute; left:56px; top:198px; width:968px; height:520px; display:grid; grid-template-columns:1fr 1fr; grid-template-rows:1fr 1fr; gap:14px; opacity:0; z-index:34; pointer-events:none; }
.qt { position:relative; border-radius:10px; }
.qt span { position:absolute; left:10px; top:10px; padding:5px 11px; background:#141413; color:#FFBE0B; border-radius:5px; font-size:15px; font-weight:800; letter-spacing:1px; }
#finBanner { position:absolute; left:56px; right:56px; top:426px; text-align:center; opacity:0; z-index:38; }
.fb-stamp { display:inline-block; padding:16px 38px; background:var(--hi); border:4px solid var(--ink); border-radius:10px; font-size:44px; font-weight:900; letter-spacing:1px; box-shadow:8px 8px 0 var(--ink); color:var(--ink); }

/* Newsprint Highlighter-Marker Captions (#141413 ink + left-to-right #FFBE0B swipe!) */
#capWrap { position:absolute; left:50px; right:50px; top:792px; display:flex; justify-content:center; z-index:42; opacity:0; }
#capBox { max-width:970px; text-align:center; padding:14px 26px; background:rgba(245,241,232,0.97); border-top:3px solid var(--ink); border-bottom:3px solid var(--ink); }
.cw { position:relative; display:inline-block; font-size:46px; font-weight:800; color:#141413; margin:0 5px; padding:2px 8px; z-index:1; line-height:1.28; }
.cw-mark { position:absolute; left:0; right:0; top:12%; bottom:6%; background:#FFBE0B; z-index:-1; border-radius:5px; transform:scaleX(0); transform-origin:left center; }
</style></head><body>

<div id="masthead">
  <div class="mh-title serif">THE CREATOR DESK</div>
  <div class="mh-meta mono" id="mhMeta">REWIND · 2026</div>
</div>
<div class="mh-subrule"></div>

<div id="coldHead">
  <div class="ch-kicker mono">ARCHIVE CLIP · 2025 → 2026</div>
  <div class="ch-h1 serif"><span class="mark-wrap"><span class="mark-bg" id="chMark"></span>Remember</span><br>This Viral Reel?</div>
  <div class="ch-sub">The dialogue that owned every feed in January.</div>
</div>
<div id="coldTag" class="mono">
  <span class="src-pill">SOURCE: ORIGINAL VIRAL MEME</span>
  <span class="sound-pill">🔊 ORIGINAL AUDIO</span>
</div>

<div id="figBar">
  <span class="fb-left serif" id="fbTitle">Fig. 01 — The Meme</span>
  <span class="fb-src mono" id="fbSrc">SOURCE</span>
</div>

<div id="stampWrap"><div class="stamp-box mono" id="stampBox">PREDICTED!</div></div>

<div id="calCard">
  <div class="cal-row">
    <div class="cal-box"><div class="cal-top mono">JAN</div><div class="cal-num mono">01</div></div>
    <div class="cal-arrow">→</div>
    <div class="cal-box"><div class="cal-top dec mono">DEC</div><div class="cal-num mono">30</div></div>
  </div>
  <div class="still-pill mono" id="stillPill">STILL HERE ✓</div>
  <div class="cal-note">Aur sab log abhi bhi wahin hain.</div>
</div>

<div id="rwStrip" class="mono">
  <span class="rw-chip">◀◀ 2026 REWIND</span>
  <span class="rw-mo" id="rwMo">DEC 2026</span>
</div>

<div id="annRow" class="mono"><span class="ann-chip" id="annChip"></span></div>

<div id="quadTags" class="mono">
  <div class="qt"><span>TECH · GPT-6</span></div>
  <div class="qt"><span>NEWS · 2026</span></div>
  <div class="qt"><span>CRICKET · WC</span></div>
  <div class="qt"><span>MEMES · “67”</span></div>
</div>
<div id="finBanner"><div class="fb-stamp mono">NOTHING STOPS → 2027</div></div>

<div id="capWrap"><div id="capBox"></div></div>

<script>
const CHUNKS = __CHUNKS__;
const MONTHS = ['DEC','NOV','OCT','SEP','AUG','JUL','JUN','MAY','APR','MAR','FEB','JAN'];
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const eo=x=>1-Math.pow(1-clamp(x,0,1),3);
let lastKey='';

function setCaption(t){
  const wrap=document.getElementById('capWrap'), box=document.getElementById('capBox');
  let ch=null;
  for(const c of CHUNKS){ if(t>=c.s && t<c.e){ ch=c; break; } }
  if(!ch){ wrap.style.opacity=0; return; }
  // Cold-open puts caption beneath the big tilted Chacha clipping; split beats put it right on the seam!
  wrap.style.top = ch.meme ? '1238px' : '790px';
  const k=String(ch.s);
  if(k!==lastKey){
    lastKey=k;
    box.innerHTML=ch.words.map((w,i)=>`<span class="cw"><span class="cw-mark" id="cm_${i}"></span>${w.w}</span>`).join('');
  }
  ch.words.forEach((w,i)=>{
    const mk=document.getElementById('cm_'+i);
    if(!mk) return;
    if(t>=w.s && t<w.e){
      const p=clamp((t-w.s)/Math.max(0.08,w.e-w.s),0,1);
      mk.style.transform=`scaleX(${eo(p*1.4).toFixed(3)})`;
      mk.style.opacity='1';
    } else if(t>=w.e){
      mk.style.transform='scaleX(1)';
      mk.style.opacity='0.26';
    } else {
      mk.style.transform='scaleX(0)';
      mk.style.opacity='0';
    }
  });
  wrap.style.opacity=clamp((t-ch.s)/0.07,0,1);
}

window.__setTime=t=>{
  setCaption(t);
  document.getElementById('mhMeta').textContent = t<2.20 ? 'COLD OPEN · ARCHIVE' : (t<10.30 ? 'DEC 30, 2026' : (t<14.20 ? '2026 REWIND' : '2026 → 2027'));

  // Beat 0: Cold-Open Viral Meme
  const ch=document.getElementById('coldHead'), ct=document.getElementById('coldTag');
  if(t<2.20){
    const p=eo(t/0.22);
    ch.style.opacity=1; ch.style.transform=`translateY(${(1-p)*14}px)`;
    document.getElementById('chMark').style.transform=`scaleX(${eo((t-0.12)/0.45)})`;
    ct.style.opacity=1;
  } else { ch.style.opacity=0; ct.style.opacity=0; }

  // Figure bar
  const fb=document.getElementById('figBar'), ft=document.getElementById('fbTitle'), fs=document.getElementById('fbSrc');
  if(t>=2.20 && t<6.05){ fb.style.opacity=1; ft.textContent='Fig. 01 — The Viral Reel'; fs.textContent='SOURCE: VIRAL MEME'; }
  else if(t>=6.05 && t<7.78){ fb.style.opacity=1; ft.textContent='Fig. 02 — The Claim'; fs.textContent='ARCHIVE · 2025'; }
  else if(t>=7.78 && t<10.30){ fb.style.opacity=1; ft.textContent='Fig. 03 — Reality Check'; fs.textContent='DEC 30, 2026'; }
  else if(t>=10.30 && t<14.20){ fb.style.opacity=1; ft.textContent='Fig. 04 — Look Back'; fs.textContent='YEAR IN REVIEW'; }
  else if(t>=14.20 && t<15.34){ fb.style.opacity=1; ft.textContent='Tech — iPhone Duo & GPT-6'; fs.textContent='MASHABLE INDIA'; }
  else if(t>=15.34 && t<15.86){ fb.style.opacity=1; ft.textContent='News — 2026 in India'; fs.textContent='WIKIPEDIA'; }
  else if(t>=15.86 && t<16.48){ fb.style.opacity=1; ft.textContent='Cricket — T20 WC & Dhoni'; fs.textContent='SPORTSLINE.NEWS'; }
  else if(t>=16.48 && t<17.42){ fb.style.opacity=1; ft.textContent='Memes — “67” & Penguin'; fs.textContent='MARKETING INSIDERS'; }
  else if(t>=17.42){ fb.style.opacity=1; ft.textContent='The Verdict — Still Rolling'; fs.textContent='2026 → 2027'; }
  else { fb.style.opacity=0; }

  // Crimson Stamp
  const sw=document.getElementById('stampWrap'), sb=document.getElementById('stampBox');
  if(t>=6.05 && t<7.78){
    const p=eo((t-6.25)/0.16);
    sw.style.opacity=t>=6.20?p:0;
    sb.style.transform=`rotate(-7deg) scale(${1.35-0.35*p})`;
  } else { sw.style.opacity=0; }

  // Flip Calendar
  const cc=document.getElementById('calCard');
  if(t>=7.78 && t<10.30){
    cc.style.opacity=eo((t-7.78)/0.18);
    const sp=eo((t-8.42)/0.18);
    const el=document.getElementById('stillPill');
    el.style.opacity=sp; el.style.transform=`scale(${1.2-0.2*sp})`;
  } else { cc.style.opacity=0; }

  // Rewind Ticker
  const rw=document.getElementById('rwStrip');
  if(t>=10.30 && t<14.20){
    rw.style.opacity=1;
    const idx=Math.min(11, Math.floor(((t-10.30)/3.90)*12));
    document.getElementById('rwMo').textContent=MONTHS[idx]+' 2026';
  } else { rw.style.opacity=0; }

  // Rapid-fire annotation chip
  const ar=document.getElementById('annRow'), ac=document.getElementById('annChip');
  if(t>=14.20 && t<15.34){ ar.style.opacity=1; ac.textContent='DEC 30, 2026 · iPhone Duo → GPT-6'; }
  else if(t>=15.34 && t<15.86){ ar.style.opacity=1; ac.textContent='INDIA–EU DEAL & 2026 HEADLINES'; }
  else if(t>=15.86 && t<16.48){ ar.style.opacity=1; ac.textContent='INDIA 3RD T20 WC · DHONI EXIT'; }
  else if(t>=16.48 && t<17.42){ ar.style.opacity=1; ac.textContent='GOOGLE INDIA #1 MEME: “67”'; }
  else { ar.style.opacity=0; }

  // 4-Quad finale
  const qt=document.getElementById('quadTags'), fn=document.getElementById('finBanner');
  if(t>=17.42){
    qt.style.opacity=1;
    const p=eo((t-17.42)/0.22);
    fn.style.opacity=p;
    fn.style.transform=`scale(${1.18-0.18*p})`;
  } else { qt.style.opacity=0; fn.style.opacity=0; }
};
window.__setTime(0); window.__READY=true;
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


def blend_bgra(dst: np.ndarray, ov: np.ndarray) -> np.ndarray:
    a = ov[:, :, 3:4].astype(np.float32) / 255.0
    return np.clip(ov[:, :, :3].astype(np.float32) * a + dst.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def make_audio(out_wav: Path) -> None:
    meme_aud = load_audio_mono_44k(MEME_MP4)
    user_aud = load_audio_mono_44k(CLEAN_MP4)
    target_hook_n = int(round(HOOK_DUR * SR))
    if len(meme_aud) >= target_hook_n:
        meme_aud = meme_aud[:target_hook_n]
    else:
        meme_aud = np.pad(meme_aud, (0, target_hook_n - len(meme_aud)))
    # Smooth 40ms micro-fade at seam
    fade_n = int(0.04 * SR)
    meme_aud[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    user_aud[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)

    full = np.concatenate([meme_aud, user_aud])
    na = len(full)
    sfx = np.zeros(na, dtype=np.float32)
    for ct in CUT_TIMES:
        add_sfx_at(sfx, sfx_whoosh(0.16, 1700), max(0.0, ct - 0.12), 0.17)
    add_sfx_at(sfx, sfx_boom(0.24, 115, 45), 6.22, 0.22)  # crimson stamp thud
    add_sfx_at(sfx, sfx_pop(340, 820, 0.07), 8.42, 0.20)  # STILL HERE pop
    for dt in (14.20, 15.34, 15.86, 16.48):
        add_sfx_at(sfx, sfx_pop(380, 880, 0.06), dt, 0.18)
    add_sfx_at(sfx, sfx_chime(880, 0.55), 17.42, 0.20)

    mixed = np.tanh((full + sfx) * 1.04)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    save_stereo_wav(out_wav, mixed * (0.89 / peak), mixed * (0.89 / peak))


def make_contact_sheet(mp4: Path, out_jpg: Path, times: list[float], labels: list[str]) -> None:
    cap = cv2.VideoCapture(str(mp4))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    tw, th = 360, 640
    sheet = np.full((2 * th + 48, 4 * tw + 80, 3), (22, 22, 20), np.uint8)
    for i, ts in enumerate(times[:8]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(ts * fps)))
        ok, fr = cap.read()
        if not ok:
            continue
        cell = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
        lbl = f"{ts:.1f}s · {labels[i]}"
        cv2.rectangle(cell, (8, th - 46), (min(tw - 8, 14 + len(lbl) * 11), th - 10), (20, 20, 19), -1)
        cv2.putText(cell, lbl, (16, th - 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 190, 11), 2, cv2.LINE_AA)
        r, c = divmod(i, 4)
        y0 = 16 + r * (th + 16)
        x0 = 16 + c * (tw + 16)
        sheet[y0:y0 + th, x0:x0 + tw] = cell
    cap.release()
    cv2.imwrite(str(out_jpg), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 90])


def main() -> None:
    t0 = time.time()
    tracker = FaceTracker(FACE_JSON)
    html = build_html(build_chunks())
    (OV_DIR / "ov.html").write_text(html, encoding="utf-8")
    wav = OV_DIR / "audio.wav"
    make_audio(wav)

    # Precomputed warm archival ruled paper canvas
    paper = np.full((H, W, 3), PAPER_BGR, dtype=np.uint8)
    for y in range(126, H, 54):
        paper[y:y + 1, 52:W - 52] = (212, 222, 228)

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

            # Part 1: Cold-Open Viral Meme Clip (0..HOOK_FRAMES-1) WITH HIS REAL AUDIO!
            for fi in range(HOOK_FRAMES):
                t = fi / FPS
                canvas = paper.copy()
                mfr = clips["meme"].get(fi)
                canvas = paste_print(canvas, cover_fit(mfr, 920, 550), 80, 536, 920, 550, radius=14, angle=-1.6, border_w=5, shadow_off=12)
                pg.evaluate("(t) => window.__setTime(t)", t)
                png = pg.screenshot(type="png", omit_background=True, animations="disabled")
                ov = cv2.imdecode(np.frombuffer(png, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                canvas = blend_bgra(canvas, ov)
                ff.stdin.write(canvas.tobytes())
                n += 1

            # Part 2: User's denoised 16.83s take with eye-line tracking + Newsprint Marker visuals!
            ufi = 0
            while True:
                ok, ufr = cap_user.read()
                if not ok:
                    break
                ut = ufi / FPS
                t = HOOK_DUR + ut
                ex, ey = tracker.at(ut)
                canvas = paper.copy()

                if t < 6.05:
                    z = 1.06
                    mfr = clips["meme"].get(ufi)
                    canvas = paste_print(canvas, cover_fit(mfr, 960, 520), 60, 198, 960, 520, radius=10, border_w=4, shadow_off=9)
                elif t < 7.78:
                    z = 1.16
                    # Dramatic freeze on pointing hand frame (idx 32)
                    mfr = clips["meme"].get(32)
                    canvas = paste_print(canvas, cover_fit(mfr, 820, 480), 130, 206, 820, 480, radius=10, angle=-2.2, border_w=5, shadow_off=10)
                elif t < 10.30:
                    z = 1.18  # Calendar card sits in HTML overlay
                elif t < 14.20:
                    z = 1.06
                    # Live 4-card filmstrip scrolling through real 2026 clips!
                    lt = int((t - 10.30) * FPS)
                    cw_q, ch_q, gap = 472, 210, 16
                    canvas = paste_print(canvas, cover_fit(clips["tech"].get(lt), cw_q, ch_q), 60, 196, cw_q, ch_q, radius=8, border_w=3, shadow_off=6)
                    canvas = paste_print(canvas, cover_fit(clips["news"].get(lt), cw_q, ch_q), 60 + cw_q + gap, 196, cw_q, ch_q, radius=8, border_w=3, shadow_off=6)
                    canvas = paste_print(canvas, cover_fit(clips["cricket"].get(lt), cw_q, ch_q), 60, 196 + ch_q + gap, cw_q, ch_q, radius=8, border_w=3, shadow_off=6)
                    canvas = paste_print(canvas, cover_fit(clips["memes"].get(lt), cw_q, ch_q), 60 + cw_q + gap, 196 + ch_q + gap, cw_q, ch_q, radius=8, border_w=3, shadow_off=6)
                elif t < 15.34:
                    z = 1.16
                    canvas = paste_print(canvas, cover_fit(clips["tech"].get(int((t - 14.20) * FPS)), 960, 476), 60, 196, 960, 476, radius=10, border_w=4, shadow_off=9)
                elif t < 15.86:
                    z = 1.08
                    canvas = paste_print(canvas, cover_fit(clips["news"].get(int((t - 15.34) * FPS)), 960, 476), 60, 196, 960, 476, radius=10, border_w=4, shadow_off=9)
                elif t < 16.48:
                    z = 1.16
                    canvas = paste_print(canvas, cover_fit(clips["cricket"].get(int((t - 15.86) * FPS)), 960, 476), 60, 196, 960, 476, radius=10, border_w=4, shadow_off=9)
                elif t < 17.42:
                    z = 1.08
                    canvas = paste_print(canvas, cover_fit(clips["memes"].get(int((t - 16.48) * FPS)), 960, 476), 60, 196, 960, 476, radius=10, border_w=4, shadow_off=9)
                else:
                    z = 1.12
                    lt = int((t - 17.42) * FPS)
                    qw, qh, gap = 477, 253, 14
                    canvas = paste_print(canvas, cover_fit(clips["tech"].get(lt), qw, qh), 56, 198, qw, qh, radius=10, border_w=3, shadow_off=5)
                    canvas = paste_print(canvas, cover_fit(clips["news"].get(lt), qw, qh), 56 + qw + gap, 198, qw, qh, radius=10, border_w=3, shadow_off=5)
                    canvas = paste_print(canvas, cover_fit(clips["cricket"].get(lt), qw, qh), 56, 198 + qh + gap, qw, qh, radius=10, border_w=3, shadow_off=5)
                    canvas = paste_print(canvas, cover_fit(clips["memes"].get(lt), qw, qh), 56 + qw + gap, 198 + qh + gap, qw, qh, radius=10, border_w=3, shadow_off=5)

                sp = grade_paper(eye_crop(ufr, 960, 916, ex, ey, zoom=z, ty=0.36))
                canvas = paste_print(canvas, sp, 60, 944, 960, 916, radius=12, border_w=4, shadow_off=10)

                pg.evaluate("(t) => window.__setTime(t)", t)
                png = pg.screenshot(type="png", omit_background=True, animations="disabled")
                ov = cv2.imdecode(np.frombuffer(png, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                canvas = blend_bgra(canvas, ov)
                ff.stdin.write(canvas.tobytes())
                n += 1
                ufi += 1
                if n % 120 == 0:
                    print(f"[newsprint_2026] frame {n} ({t:.1f}s) elapsed={time.time()-t0:.1f}s", flush=True)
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
        [1.1, 4.0, 6.8, 9.0, 14.7, 16.1, 16.9, 18.2],
        ["MEME HOOK", "REEL LOOP", "PREDICTED", "JAN->DEC", "TECH GPT-6", "CRICKET WC", "MEME 67", "2027 FINALE"],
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
