#!/usr/bin/env python3
"""
Cream Split-Screen + Real Internet B-Roll Renderer v2 (02_cream_split_broll)
Upgrades over v1:
  - Clean Hook Cut #1 uses 04_timeline_wide (zero stray YouTube text behind hook pill!)
  - Beat 2 (4.39-6.04s): Real LIVE scrolling github.com/devjainofficial/creator-studio video
    framed inside a crisp -2.5° tilted rounded browser card on #F2F0E6 cream!
  - Beat 3b (10.25-12.05s): Real LIVE scrolling github.com/SYSTRAN/faster-whisper video
    inside a flat rounded card with overlapping terracotta '01' corner index badge!
  - Beat 5 (14.30-16.40s): 16:9-in-9:16 blurred-fill w/ 0.22s cross-dissolve, live counting
    scale readout (0.0 -> -17.1s, 0 -> 48/48), and source credit pill!
  - Beat 6 (16.40-19.46s): Best purple AI cubes window (0.0-2.6s) + rotating dashed outer
    tracking reticle + 'TRACKED · 98%' chip + mini timeline thumbnail header in AI prompt card!
  - Beat 8 (22.02-23.52s): 50/50 split IG comment CTA ('studio|') -> Full-screen #F2F0E6
    closing FREE GUIDE numbered tool list card (01..06), matching @codewithnishant's ending!
Streams frame-by-frame to ffmpeg stdin (<450 MB RAM, 1080x1920 CFR 30fps, 48kHz AAC -14 LUFS).
"""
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
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

sys.path.insert(0, "/home/antigravity/video-skills-bench")
from studio_lib import (
    SR, VENDOR_DIR, add_sfx_at, sfx_boom, sfx_pop, sfx_whoosh, sfx_chime,
    load_audio_mono_44k, save_stereo_wav,
)

RUN = Path("/home/antigravity/raw-video-studio/real_run")
WORK = RUN / "work"
EXP = RUN / "exports"
SHEETS = RUN / "sheets"
REF_DIR = Path("/home/antigravity/raw-video-studio/references/02_cream_split_broll")
BROLL = REF_DIR / "broll"
YUNET = Path("/home/antigravity/raw-video-studio/repos/claude-video-effects/models/yunet.onnx")

W, H, FPS = 1080, 1920, 30
HALF = 960
CREAM_BGR = (230, 240, 242)  # #F2F0E6 in BGR


class ClipReader:
    def __init__(self, path: Path, max_frames: int | None = None):
        self.cap = cv2.VideoCapture(str(path))
        total = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        self.n = min(total, max_frames) if max_frames else total
        self.last_idx = -1
        self.last_fr = None

    def get(self, idx: int) -> np.ndarray:
        idx = max(0, min(self.n - 1, idx % self.n))
        if idx == self.last_idx and self.last_fr is not None:
            return self.last_fr
        if idx != self.last_idx + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, fr = self.cap.read()
        self.last_idx = idx
        self.last_fr = fr
        return fr

    def close(self):
        self.cap.release()


def cover_fit(fr: np.ndarray, tw: int, th: int, zoom: float = 1.0, y_bias: float = 0.5) -> np.ndarray:
    h, w = fr.shape[:2]
    scale = max(tw / w, th / h) * zoom
    nw, nh = max(tw, int(round(w * scale))), max(th, int(round(h * scale)))
    resized = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = (nw - tw) // 2
    y0 = max(0, min(nh - th, int((nh - th) * y_bias)))
    return resized[y0:y0 + th, x0:x0 + tw]


def paste_rounded_card(canvas: np.ndarray, clip_fr: np.ndarray, x: int, y: int, w: int, h: int,
                       radius: int = 20, angle: float = 0.0, border_rgb=(255, 255, 255)):
    """Composites a live video frame inside a crisp rounded, shadowed, optionally tilted card!"""
    resized = cv2.resize(clip_fr, (w, h), interpolation=cv2.INTER_AREA)
    # Draw crisp rounded alpha mask via PIL
    pad = 48
    cw, ch = w + pad * 2, h + pad * 2
    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([pad + 6, pad + 18, pad + w + 6, pad + h + 18], radius=radius, fill=(20, 20, 24, 92))
    # Soft blur on shadow using OpenCV
    sh_np = np.array(shadow)
    sh_np = cv2.GaussianBlur(sh_np, (0, 0), 14)

    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    mask_im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask_im).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    vid_im = Image.fromarray(rgb).convert("RGBA")
    vid_im.putalpha(mask_im)
    card.paste(vid_im, (pad, pad), vid_im)
    ImageDraw.Draw(card).rounded_rectangle([pad - 2, pad - 2, pad + w + 1, pad + h + 1],
                                           radius=radius + 1, outline=(*border_rgb, 255), width=4)

    comp = Image.alpha_composite(Image.fromarray(sh_np), card)
    if abs(angle) > 0.05:
        comp = comp.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)

    arr = np.array(comp)
    ah, aw = arr.shape[:2]
    cx, cy = x + w // 2, y + h // 2
    x0, y0 = cx - aw // 2, cy - ah // 2
    # Clip safely to canvas bounds
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(aw, canvas.shape[1] - x0), min(ah, canvas.shape[0] - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return canvas
    sub = arr[sy0:sy1, sx0:sx1]
    bgr = sub[:, :, [2, 1, 0]].astype(np.float32)
    a = sub[:, :, 3:4].astype(np.float32) / 255.0
    dst = canvas[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)].astype(np.float32)
    canvas[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(bgr * a + dst * (1.0 - a), 0, 255).astype(np.uint8)
    return canvas


def blurred_16_9_in_9_16(fr: np.ndarray) -> np.ndarray:
    bg = cover_fit(fr, W, H, zoom=1.18)
    bg = cv2.GaussianBlur(cv2.resize(bg, (270, 480)), (0, 0), 11)
    bg = cv2.resize(bg, (W, H), interpolation=cv2.INTER_LINEAR)
    bg = (bg.astype(np.float32) * 0.60).astype(np.uint8)
    return paste_rounded_card(bg, fr, (W - 1016) // 2, 616, 1016, 572, radius=18, angle=0.0, border_rgb=(242, 240, 230))


def detect_face_cx(clean_1200: Path) -> float:
    cap = cv2.VideoCapture(str(clean_1200))
    det = cv2.FaceDetectorYN.create(str(YUNET), "", (320, 320), score_threshold=0.5)
    cxs = []
    for fi in range(0, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 20):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        if not ok:
            break
        _, fs = det.detect(cv2.resize(fr, (320, 320)))
        if fs is not None and len(fs) > 0:
            x, _, bw, _ = fs[0][:4]
            cxs.append((x + bw / 2) / 320)
    cap.release()
    return float(np.median(cxs)) if cxs else 0.514


def talking_head_bottom(fr_1200: np.ndarray, cx_norm: float) -> np.ndarray:
    sub = fr_1200[190:1200, :]
    sh, sw = sub.shape[:2]
    cw = min(sw, int(sh * (W / HALF)))
    x0 = max(0, min(sw - cw, int(cx_norm * sw) - cw // 2))
    return cv2.resize(sub[:, x0:x0 + cw], (W, HALF), interpolation=cv2.INTER_CUBIC)


def talking_head_full(fr_1200: np.ndarray, cx_norm: float) -> np.ndarray:
    cw = 675
    x0 = max(0, min(1200 - cw, int(cx_norm * 1200) - cw // 2))
    return cv2.resize(fr_1200[:, x0:x0 + cw], (W, H), interpolation=cv2.INTER_CUBIC)


class _Srv(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def translate_path(self, path):
        clean = path.split("?", 1)[0]
        if clean.startswith("/vendor/"):
            return str(VENDOR_DIR / clean[len("/vendor/"):])
        return super().translate_path(path)


def blend(dst: np.ndarray, ov: np.ndarray) -> np.ndarray:
    a = ov[:, :, 3:4].astype(np.float32) / 255.0
    return np.clip(ov[:, :, :3].astype(np.float32) * a + dst.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def build_overlay_html() -> str:
    return """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Inter'; font-weight:600; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-600-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:700; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:900; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-900-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:500; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-500-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:600; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-600-normal.woff2') format('woff2'); }

:root{ --cream:#F2F0E6; --terra:#D96B43; --dark:#1C1C1C; --muted:#68665E; }
*{box-sizing:border-box;}
html,body{width:1080px;height:1920px;margin:0;overflow:hidden;background:transparent;font-family:'Inter',sans-serif;}
.mono{font-family:'JetBrains Mono',monospace;}
.layer{position:absolute;inset:0;opacity:0;pointer-events:none;}
.tc{color:var(--terra);}

#seamLine{position:absolute;left:0;right:0;top:958px;height:4px;background:rgba(28,28,28,0.22);opacity:0;}

#cap{position:absolute;left:48px;right:48px;text-align:center;font-weight:900;letter-spacing:-2px;line-height:1.06;opacity:0;}
#cap.seam{top:912px;font-size:66px;color:#fff;-webkit-text-stroke:10px #111;paint-order:stroke fill;text-shadow:0 8px 24px rgba(0,0,0,0.55);}
#cap.lower{top:1485px;font-size:74px;color:#fff;-webkit-text-stroke:10px #111;paint-order:stroke fill;text-shadow:0 10px 28px rgba(0,0,0,0.65);}
#cap.cream{top:1560px;font-size:68px;color:#1C1C1C;}

/* HOOK */
#hookDim{position:absolute;left:0;right:0;top:0;height:960px;background:linear-gradient(180deg,rgba(8,10,14,0.58) 0%,rgba(8,10,14,0.34) 58%,rgba(8,10,14,0.58) 100%);}
#hookHud{position:absolute;left:36px;top:36px;font-family:'JetBrains Mono';font-size:18px;letter-spacing:2px;color:rgba(255,255,255,0.88);background:rgba(0,0,0,0.52);padding:7px 15px;border-radius:8px;border:1px solid rgba(255,255,255,0.16);}
#hookHead{position:absolute;left:48px;right:48px;top:245px;text-align:center;font-size:78px;font-weight:900;line-height:1.05;letter-spacing:-3px;color:#fff;-webkit-text-stroke:6px #111;paint-order:stroke fill;text-shadow:0 12px 30px rgba(0,0,0,0.5);}
#hookPill{position:absolute;left:50%;top:510px;transform:translateX(-50%);background:#fff;color:#1C1C1C;border-radius:999px;padding:18px 34px;font-size:34px;font-weight:800;display:flex;align-items:center;gap:14px;box-shadow:0 16px 38px rgba(0,0,0,0.32);white-space:nowrap;}
#sun{width:32px;height:32px;border-radius:50%;background:radial-gradient(circle,#D96B43 36%,#f19e7e 72%,transparent 75%);border:3px solid #D96B43;}

/* LIVE REPO BADGES (over real scrolling GitHub MP4 cards!) */
.livePill{position:absolute;display:inline-flex;align-items:center;gap:10px;background:#1C1C1C;color:#fff;font-family:'JetBrains Mono';font-size:19px;font-weight:600;padding:10px 20px;border-radius:999px;box-shadow:0 12px 26px rgba(0,0,0,0.22);}
.liveDot{width:11px;height:11px;border-radius:50%;background:#3DD68C;box-shadow:0 0 10px #3DD68C;}
.idxBadge{position:absolute;left:66px;top:164px;background:var(--terra);color:#fff;font-family:'JetBrains Mono';font-weight:600;font-size:34px;padding:12px 22px;border-radius:16px;box-shadow:0 12px 26px rgba(217,107,67,0.42);}
.repoTag{position:absolute;right:78px;top:174px;background:#fff;color:#1C1C1C;border:1.5px solid rgba(28,28,28,0.12);font-family:'JetBrains Mono';font-size:20px;font-weight:600;padding:10px 18px;border-radius:999px;box-shadow:0 10px 24px rgba(0,0,0,0.10);}

/* FULL-SCREEN CREAM COUNTER + ICON GRID */
#gridCount{position:absolute;left:0;right:0;top:290px;text-align:center;font-size:220px;font-weight:900;color:var(--terra);letter-spacing:-10px;line-height:1;}
#gridSub{position:absolute;left:0;right:0;top:525px;text-align:center;font-family:'JetBrains Mono';font-size:26px;color:#5f5d55;letter-spacing:2px;text-transform:uppercase;}
#tileGrid{position:absolute;left:108px;right:108px;top:640px;display:grid;grid-template-columns:repeat(3,1fr);gap:28px;}
.tile{background:#fff;border-radius:26px;padding:34px 18px;text-align:center;box-shadow:0 16px 38px rgba(28,28,28,0.10);border:1px solid rgba(28,28,28,0.06);}
.tile .ic{width:92px;height:92px;border-radius:22px;margin:0 auto 18px;display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono';font-size:30px;font-weight:600;color:#fff;}
.tile .nm{font-size:26px;font-weight:800;color:#1C1C1C;}
.tile .rl{font-family:'JetBrains Mono';font-size:17px;color:#6c6a61;margin-top:6px;}

/* 16:9 BLURRED-FILL SCALE BAR */
#srcChip{position:absolute;left:42px;top:556px;display:inline-flex;align-items:center;gap:9px;background:rgba(18,18,22,0.82);color:#fff;font-family:'JetBrains Mono';font-size:17px;font-weight:600;padding:8px 16px;border-radius:999px;border:1px solid rgba(255,255,255,0.2);}
#scaleWrap{position:absolute;left:140px;right:140px;top:370px;text-align:center;}
#scaleLbl{font-family:'JetBrains Mono';font-size:74px;font-weight:600;color:#fff;text-shadow:0 6px 24px rgba(0,0,0,0.68);}
#scaleSub{font-family:'JetBrains Mono';font-size:22px;letter-spacing:2.4px;color:rgba(255,255,255,0.92);margin-top:6px;text-transform:uppercase;}
#scaleBarTrack{height:9px;background:rgba(255,255,255,0.26);border-radius:999px;margin:20px auto 0;width:560px;overflow:hidden;}
#scaleBarFill{height:100%;background:#fff;border-radius:999px;}
#disc{position:absolute;left:0;right:0;top:1218px;text-align:center;font-family:'JetBrains Mono';font-size:18px;color:rgba(255,255,255,0.78);}

/* UPGRADED AI PROMPT EDITOR + ROTATING TRACKING RETICLE */
#retWrap{position:absolute;left:395px;top:108px;width:290px;height:290px;}
#spotOuter{position:absolute;inset:0;border-radius:50%;border:4px dashed rgba(217,107,67,0.92);}
#spotRing{position:absolute;inset:32px;border-radius:50%;border:6px solid var(--terra);box-shadow:0 0 32px rgba(217,107,67,0.78),inset 0 0 22px rgba(217,107,67,0.32);}
#trkPill{position:absolute;left:50%;top:-26px;transform:translateX(-50%);background:var(--terra);color:#fff;font-family:'JetBrains Mono';font-size:16px;font-weight:600;padding:5px 14px;border-radius:999px;white-space:nowrap;box-shadow:0 8px 18px rgba(0,0,0,0.28);}
#aiCard{position:absolute;left:64px;right:64px;top:492px;background:#fff;border-radius:22px;padding:22px 26px;color:#1C1C1C;box-shadow:0 24px 56px rgba(0,0,0,0.30);}
#aiMeta{display:flex;align-items:center;gap:14px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid #ece9df;}
#aiThumb{width:64px;height:40px;border-radius:8px;background:linear-gradient(135deg,#7f5af0,#D96B43);flex:none;}
#aiTools{display:flex;gap:9px;flex-wrap:wrap;margin-bottom:14px;}
.atag{background:#f3f1ea;color:#4a4943;font-family:'JetBrains Mono';font-size:15px;font-weight:600;padding:6px 13px;border-radius:999px;}
.atag.act{background:var(--terra);color:#fff;}
#aiInput{display:flex;align-items:center;gap:14px;background:#faf9f5;border:2px solid #e4e1d6;border-radius:14px;padding:14px 18px;font-family:'JetBrains Mono';font-size:23px;color:#1C1C1C;}
#aiSend{margin-left:auto;width:48px;height:48px;border-radius:12px;background:var(--terra);color:#fff;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:900;flex:none;}

/* ZERO COST BADGE */
#zeroBadge{position:absolute;left:50%;top:1280px;transform:translateX(-50%);background:#fff;color:#1C1C1C;padding:14px 36px;border-radius:999px;font-family:'JetBrains Mono';font-size:38px;font-weight:600;box-shadow:0 16px 38px rgba(0,0,0,0.35);}

/* SPLIT CTA (22.02 - 22.88s) */
#ctaTitle{position:absolute;left:0;right:0;top:110px;text-align:center;font-size:66px;font-weight:900;letter-spacing:-2.5px;color:#1C1C1C;}
#igComment{position:absolute;left:108px;right:108px;top:248px;background:#fff;border-radius:999px;padding:14px 16px 14px 18px;display:flex;align-items:center;gap:16px;box-shadow:0 14px 34px rgba(28,28,28,0.12);border:1.5px solid rgba(28,28,28,0.08);}
#igAv{width:54px;height:54px;border-radius:50%;background:#d8d5cb;flex:none;}
#igTxt{font-size:32px;font-weight:600;color:#1C1C1C;flex:1;}
#igSend{width:58px;height:58px;border-radius:50%;background:var(--terra);color:#fff;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:900;flex:none;}
#guideCard{position:absolute;left:118px;right:118px;top:402px;background:#1C1C1C;color:#fff;border-radius:24px;padding:38px 42px;box-shadow:0 26px 56px rgba(0,0,0,0.28);}
#fgPill{display:inline-block;background:var(--terra);color:#fff;font-family:'JetBrains Mono';font-size:18px;font-weight:600;letter-spacing:1.4px;padding:6px 16px;border-radius:999px;}
#fgTitle{font-size:48px;font-weight:900;letter-spacing:-1.5px;margin:16px 0 8px;line-height:1.08;}
#fgSub{font-family:'JetBrains Mono';font-size:21px;color:#a8a69d;}

/* FINAL FULL-SCREEN CREAM FREE GUIDE CARD (22.88 - 23.52s) */
#finalCard{position:absolute;left:86px;right:86px;top:175px;background:#fff;border-radius:28px;padding:48px 50px;color:#1C1C1C;box-shadow:0 28px 70px rgba(28,28,28,0.14);border:1px solid rgba(28,28,28,0.06);}
.fRow{display:flex;align-items:center;gap:22px;padding:24px 0;border-bottom:1.5px solid #ece9df;}
.fRow:last-child{border-bottom:0;}
.fNum{font-family:'JetBrains Mono';font-size:28px;font-weight:600;color:var(--terra);width:54px;}
.fName{font-size:34px;font-weight:800;flex:1;}
.fMeta{font-family:'JetBrains Mono';font-size:22px;color:#68665E;}
</style></head><body>

<div id="seamLine"></div>

<!-- HOOK -->
<div class="layer" id="lHook">
  <div id="hookDim"></div>
  <div id="hookHud">MANUAL TIMELINE · 4 HRS</div>
  <div id="hookHead">Premiere &amp; CapCut<br>are <span class="tc">cooked?</span></div>
  <div id="hookPill"><span id="sun"></span><span>₹0 Auto Edit live</span></div>
</div>

<!-- LIVE GITHUB REPO 1 OVERLAY -->
<div class="layer" id="lGh1">
  <div class="livePill" style="left:82px;top:112px;"><span class="liveDot"></span>LIVE · github.com/devjainofficial/creator-studio</div>
</div>

<!-- LIVE GITHUB REPO 2 OVERLAY (BADGE 01) -->
<div class="layer" id="lGh2">
  <div class="idxBadge">01</div>
  <div class="repoTag">SYSTRAN/faster-whisper · 27.9k ★</div>
</div>

<!-- FULL-SCREEN CREAM COUNTER + ICON GRID -->
<div class="layer" id="lGrid">
  <div id="gridCount">6</div>
  <div id="gridSub">open-source tools · ₹0 stack</div>
  <div id="tileGrid">
    <div class="tile" id="t0"><div class="ic" style="background:#1F8E57;">GD</div><div class="nm">Drive</div><div class="rl">Raw Inbox</div></div>
    <div class="tile" id="t1"><div class="ic" style="background:#2A2E39;">FW</div><div class="nm">Whisper</div><div class="rl">Mistake Cut</div></div>
    <div class="tile" id="t2"><div class="ic" style="background:#2176B8;">YN</div><div class="nm">YuNet</div><div class="rl">Face Track</div></div>
    <div class="tile" id="t3"><div class="ic" style="background:#D96B43;">GC</div><div class="nm">GrabCut</div><div class="rl">Depth Mask</div></div>
    <div class="tile" id="t4"><div class="ic" style="background:#3B9C6B;">PW</div><div class="nm">Playwright</div><div class="rl">Motion UI</div></div>
    <div class="tile" id="t5"><div class="ic" style="background:#1C1C1C;">FF</div><div class="nm">ffmpeg</div><div class="rl">Master MP4</div></div>
  </div>
</div>

<!-- 16:9 BLURRED-FILL SCALE BAR -->
<div class="layer" id="lScale">
  <div id="srcChip"><span class="liveDot"></span><span id="srcTxt">SOURCE · PEXELS HD</span></div>
  <div id="scaleWrap">
    <div id="scaleLbl">-17.1 s</div>
    <div id="scaleSub">DEAD AIR &amp; RETAKES CUT</div>
    <div id="scaleBarTrack"><div id="scaleBarFill" style="width:65%;"></div></div>
  </div>
  <div id="disc">Real Internet Footage · Verified Royalty-Free</div>
</div>

<!-- UPGRADED AI PROMPT EDITOR + ROTATING RETICLE -->
<div class="layer" id="lAi">
  <div id="retWrap">
    <div id="spotOuter"></div>
    <div id="spotRing"></div>
    <div id="trkPill">TRACKED · 98%</div>
  </div>
  <div id="aiCard">
    <div id="aiMeta">
      <div id="aiThumb"></div>
      <div>
        <div style="font-size:21px;font-weight:800;">02.02s · Marked on frame</div>
        <div class="mono" style="font-size:15px;color:#68665E;">Subject locked via YuNet + GrabCut</div>
      </div>
    </div>
    <div id="aiTools">
      <span class="atag">Zoom</span><span class="atag">Track</span><span class="atag">Spotlight</span><span class="atag act">Behind Head</span>
    </div>
    <div id="aiInput"><span id="aiTxt">add behind-head</span><span id="aiSend">↑</span></div>
  </div>
</div>

<!-- ZERO RUPEES BADGE -->
<div class="layer" id="lZero">
  <div id="zeroBadge">₹0 · ZERO APPS</div>
</div>

<!-- SPLIT CTA -->
<div class="layer" id="lCta">
  <div id="ctaTitle">Want the full <span class="tc">setup?</span></div>
  <div id="igComment">
    <div id="igAv"></div>
    <div id="igTxt">studio|</div>
    <div id="igSend">➤</div>
  </div>
  <div id="guideCard">
    <span id="fgPill">FREE GUIDE</span>
    <div id="fgTitle">6 open-source tools<br>for ₹0 motion reels</div>
    <div id="fgSub">Drive → Whisper → YuNet → Playwright → ffmpeg</div>
  </div>
</div>

<!-- FULL-SCREEN CREAM CLOSING GUIDE CARD -->
<div class="layer" id="lFinal">
  <div id="finalCard">
    <span id="fgPill">FREE GUIDE · 2026</span>
    <div style="font-size:52px;font-weight:900;letter-spacing:-2px;margin:20px 0 8px;line-height:1.06;">6 free tools for your<br><span class="tc">AI motion studio</span></div>
    <div class="mono" style="font-size:20px;color:#68665E;margin-bottom:28px;">comment "studio" • zero paid apps • ₹0</div>
    <div class="fRow"><span class="fNum">01</span><span class="fName">Google Drive</span><span class="fMeta">RAW INBOX</span></div>
    <div class="fRow"><span class="fNum">02</span><span class="fName">faster-whisper</span><span class="fMeta">27.9k ★</span></div>
    <div class="fRow"><span class="fNum">03</span><span class="fName">OpenCV YuNet</span><span class="fMeta">FACE TRACK</span></div>
    <div class="fRow"><span class="fNum">04</span><span class="fName">GrabCut Mask</span><span class="fMeta">DEPTH FX</span></div>
    <div class="fRow"><span class="fNum">05</span><span class="fName">Playwright</span><span class="fMeta">MOTION UI</span></div>
    <div class="fRow"><span class="fNum">06</span><span class="fName">ffmpeg 6</span><span class="fMeta">-14 LUFS</span></div>
  </div>
</div>

<div id="cap" class="seam"></div>

<script>
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const easeOut=x=>1-Math.pow(1-clamp(x,0,1),3);
const backOut=x=>{const u=clamp(x,0,1),c=1.7;return 1+(c+1)*Math.pow(u-1,3)+c*Math.pow(u-1,2);};

window.__setTime=t=>{
  document.querySelectorAll('.layer').forEach(el=>el.style.opacity=0);
  const cap=document.getElementById('cap'); cap.style.opacity=0;
  const isSplit=(t<6.04)||(t>=10.25&&t<12.05)||(t>=16.40&&t<19.46)||(t>=22.02&&t<22.86);
  document.getElementById('seamLine').style.opacity=isSplit?1:0;
  const setCap=(cls,html)=>{ cap.className=cls; cap.innerHTML=html; cap.style.opacity=1; };

  if(t<4.39){
    document.getElementById('lHook').style.opacity=1;
    const p=backOut(t/0.32);
    document.getElementById('hookPill').style.transform=`translateX(-50%) scale(${0.86+0.14*p})`;
    document.getElementById('hookHud').textContent=t<2.15?'MANUAL TIMELINE · 4 HRS':'AI PIPELINE · 30FPS AUTO';
    setCap('seam', t<2.15 ? '30-sec <span class="tc">reel</span>' : 'chaar <span class="tc">ghante</span>');
  } else if(t<6.04){
    document.getElementById('lGh1').style.opacity=1;
    setCap('seam','<span class="tc">band</span> kar diya');
  } else if(t<8.80){
    setCap('lower','sirf ek <span class="tc">raw take</span>');
  } else if(t<10.25){
    setCap('lower','phone par <span class="tc">record</span>');
  } else if(t<12.05){
    document.getElementById('lGh2').style.opacity=1;
    setCap('seam','pauses + <span class="tc">mistakes</span>');
  } else if(t<14.30){
    document.getElementById('lGrid').style.opacity=1;
    const lt=t-12.05;
    document.getElementById('gridCount').textContent=Math.min(6, 1 + Math.floor(lt/0.24));
    for(let i=0;i<6;i++){
      const el=document.getElementById('t'+i);
      const p=lt>=i*0.20 ? backOut((lt-i*0.20)/0.28) : 0;
      el.style.opacity=p>0.01?1:0;
      el.style.transform=`translateY(${(1-clamp(p,0,1))*26}px) scale(${0.86+0.14*p})`;
    }
    setCap('cream','google drive <span class="tc">→ ai</span>');
  } else if(t<16.40){
    document.getElementById('lScale').style.opacity=1;
    const lt=t-14.30;
    if(lt<1.05){
      const val=(17.1*easeOut(lt/0.75)).toFixed(1);
      document.getElementById('scaleLbl').textContent=`-${val} s`;
      document.getElementById('scaleSub').textContent='SILENCE & RETAKES CUT';
      document.getElementById('srcTxt').textContent='SOURCE · PEXELS HD · TIMELINE';
      document.getElementById('scaleBarFill').style.width=(20+easeOut(lt/0.8)*50)+'%';
      setCap('lower','silence <span class="tc">cut</span>');
    } else {
      const cnt=Math.round(48*easeOut((lt-1.05)/0.65));
      document.getElementById('scaleLbl').textContent=`${cnt} / 48`;
      document.getElementById('scaleSub').textContent='YUNET FACE TRACK LOCKED';
      document.getElementById('srcTxt').textContent='SOURCE · PEXELS HD · DEV STACK';
      document.getElementById('scaleBarFill').style.width=(70+easeOut((lt-1.05)/0.8)*30)+'%';
      setCap('lower','face <span class="tc">track</span>');
    }
  } else if(t<19.46){
    document.getElementById('lAi').style.opacity=1;
    const lt=t-16.40;
    const sp=backOut(lt/0.32);
    document.getElementById('spotOuter').style.transform=`rotate(${lt*55}deg)`;
    document.getElementById('spotRing').style.transform=`scale(${0.80+0.20*sp+0.03*Math.sin(lt*6)})`;
    const full='add behind-head animation';
    const n=Math.min(full.length, Math.floor(lt*15));
    document.getElementById('aiTxt').textContent=full.slice(0,n)+((Math.floor(lt*3)%2===0)?'|':'');
    setCap('seam', lt<1.4 ? 'sar ke <span class="tc">peeche</span>' : '<span class="tc">animations</span>');
  } else if(t<21.82){
    document.getElementById('lZero').style.opacity=1;
    const zb=document.getElementById('zeroBadge');
    if(t<20.18){ zb.textContent='0 APPS'; setCap('lower','zero <span class="tc">apps</span>'); }
    else if(t<21.04){ zb.textContent='0 TIMELINE'; setCap('lower','zero <span class="tc">timeline</span>'); }
    else { zb.textContent='₹0 TOTAL COST'; setCap('lower','zero <span class="tc">rupaye</span>'); }
  } else if(t<22.02){
    // Solid #F2F0E6 cream wipe transition (6 frames!)
  } else if(t<22.86){
    document.getElementById('lCta').style.opacity=1;
    const lt=t-22.02;
    const word='studio';
    const n=Math.min(word.length, Math.floor(lt*11)+1);
    document.getElementById('igTxt').textContent=word.slice(0,n)+((Math.floor(lt*4)%2===0)?'|':'');
    const gp=backOut((lt-0.12)/0.34);
    document.getElementById('guideCard').style.transform=`translateY(${(1-clamp(gp,0,1))*50}px) scale(${0.94+0.06*gp})`;
    document.getElementById('guideCard').style.opacity=clamp((lt-0.08)/0.16,0,1);
    setCap('seam','<span class="tc">follow</span> karo');
  } else {
    document.getElementById('lFinal').style.opacity=1;
    const p=backOut((t-22.86)/0.28);
    document.getElementById('finalCard').style.transform=`translateY(${(1-clamp(p,0,1))*34}px) scale(${0.95+0.05*p})`;
    setCap('cream','a proper <span class="tc">setup</span>');
  }
};
window.__setTime(0); window.__READY=true;
</script></body></html>"""


def make_contact_sheet(video_path: Path, out_jpg: Path, timestamps: list[float]):
    imgs = []
    for k, ts in enumerate(timestamps):
        fp = Path(f"/tmp/cs_cream2_{k}.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}",
                        "-i", str(video_path), "-frames:v", "1", "-q:v", "3", str(fp)], check=True)
        imgs.append(Image.open(fp).convert("RGB"))
        fp.unlink(missing_ok=True)
    cols, rows = 3, 2
    tw = 360
    th = int(tw * imgs[0].height / imgs[0].width)
    pad = 8
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (242, 240, 230))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    for i, (im, ts) in enumerate(zip(imgs, timestamps)):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), pad + r * (th + pad)
        sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle([x + 8, y + 8, x + 84, y + 32], fill=(28, 28, 28))
        draw.text((x + 14, y + 10), f"{ts:.1f}s", fill=(255, 224, 102), font=font)
    sheet.save(str(out_jpg), quality=90)


def main():
    t0 = time.time()
    clean_1200 = WORK / "clean_cut_1200.mp4"
    out_mp4 = EXP / "07_cream_split_broll.mp4"
    ov_dir = WORK / "ov_cream_split_broll_v2"
    ov_dir.mkdir(parents=True, exist_ok=True)
    (ov_dir / "ov.html").write_text(build_overlay_html(), encoding="utf-8")

    cx_norm = detect_face_cx(clean_1200)
    print(f"Detected face cx_norm={cx_norm:.3f}", flush=True)

    clips = {
        "timeline_wide": ClipReader(BROLL / "04_timeline_wide.mp4"),
        "neon_3d":       ClipReader(BROLL / "02_neon_cyber_3d.mp4"),
        "phone_vert":    ClipReader(BROLL / "03_phone_record_vert.mp4"),
        "devs_coding":   ClipReader(BROLL / "05_devs_coding.mp4"),
        "ai_3d":         ClipReader(BROLL / "06_ai_sculpture_3d.mp4", max_frames=78),  # locked to best purple cubes!
        "live_cs":       ClipReader(BROLL / "07_live_creator_studio.mp4"),
        "live_fw":       ClipReader(BROLL / "08_live_faster_whisper.mp4"),
    }

    aud = load_audio_mono_44k(clean_1200)
    na = len(aud)
    tax = np.arange(na, dtype=np.float32) / SR
    pulse = np.power(0.5 + 0.5 * np.sin(2 * np.pi * 2.0 * tax), 6.0)
    bed = (np.sin(2 * np.pi * 98.0 * tax) * 0.030 + np.sin(2 * np.pi * 146.83 * tax) * 0.018) * (0.55 + 0.45 * pulse)
    sfx = np.zeros(na, dtype=np.float32)
    for dt in (2.15, 4.39, 6.04, 8.80, 10.25, 12.05, 14.30, 16.40, 19.46, 22.02, 22.86):
        add_sfx_at(sfx, sfx_whoosh(0.18, 2100), max(0.0, dt - 0.04), 0.20)
    add_sfx_at(sfx, sfx_boom(0.28, 125, 44), 4.39, 0.26)
    for i in range(6):
        add_sfx_at(sfx, sfx_pop(360 + i * 40, 800 + i * 35, 0.06), 12.05 + i * 0.20, 0.14)
    for dt in (19.46, 20.18, 21.04):
        add_sfx_at(sfx, sfx_pop(320, 820, 0.08), dt, 0.26)
    add_sfx_at(sfx, sfx_chime(880, 0.65), 22.02, 0.26)

    mixed = np.tanh((aud + bed + sfx) * 1.05)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    wav_out = ov_dir / "audio.wav"
    save_stereo_wav(wav_out, mixed * (0.88 / peak), mixed * (0.88 / peak))

    handler = functools.partial(_Srv, directory=str(ov_dir))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    cap = cv2.VideoCapture(str(clean_1200))
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(wav_out),
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest",
        str(out_mp4),
    ], stdin=subprocess.PIPE)

    n_done = 0
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(
                executable_path="/usr/bin/google-chrome",
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.goto(f"http://127.0.0.1:{port}/ov.html", wait_until="load")
            pg.wait_for_function("() => window.__READY === true")
            pg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            while True:
                ok, fr_1200 = cap.read()
                if not ok:
                    break
                t = n_done / FPS

                if t < 2.15:
                    canvas = np.empty((H, W, 3), dtype=np.uint8)
                    canvas[:HALF] = cover_fit(clips["timeline_wide"].get(n_done), W, HALF, 1.05)
                    canvas[HALF:] = talking_head_bottom(fr_1200, cx_norm)
                elif t < 4.39:
                    canvas = np.empty((H, W, 3), dtype=np.uint8)
                    canvas[:HALF] = cover_fit(clips["neon_3d"].get(int((t - 2.15) * FPS)), W, HALF, 1.02)
                    canvas[HALF:] = talking_head_bottom(fr_1200, cx_norm)
                elif t < 6.04:
                    canvas = np.full((H, W, 3), CREAM_BGR, dtype=np.uint8)
                    # Live scrolling GitHub repo card tilted -2.5°!
                    fr_gh = clips["live_cs"].get(int((t - 4.39) * FPS))
                    canvas = paste_rounded_card(canvas, fr_gh, 92, 200, 896, 504, radius=20, angle=-2.5)
                    canvas[HALF:] = talking_head_bottom(fr_1200, cx_norm)
                elif t < 8.80:
                    z = 1.0 + 0.06 * ((t - 6.04) / 2.76)
                    canvas = cover_fit(clips["phone_vert"].get(int((t - 6.04) * FPS)), W, H, zoom=z)
                elif t < 10.25:
                    canvas = talking_head_full(fr_1200, cx_norm)
                elif t < 12.05:
                    canvas = np.full((H, W, 3), CREAM_BGR, dtype=np.uint8)
                    # Live scrolling faster-whisper GitHub repo card (flat for badge 01)!
                    fr_fw = clips["live_fw"].get(int((t - 10.25) * FPS))
                    canvas = paste_rounded_card(canvas, fr_fw, 88, 198, 904, 508, radius=20, angle=0.0)
                    canvas[HALF:] = talking_head_bottom(fr_1200, cx_norm)
                elif t < 14.30:
                    canvas = np.full((H, W, 3), CREAM_BGR, dtype=np.uint8)
                elif t < 16.40:
                    lt = t - 14.30
                    if lt < 0.94:
                        canvas = blurred_16_9_in_9_16(clips["timeline_wide"].get(int(lt * FPS)))
                    elif lt < 1.16:
                        # Smooth 0.22s cross-dissolve!
                        a = (lt - 0.94) / 0.22
                        c1 = blurred_16_9_in_9_16(clips["timeline_wide"].get(int(lt * FPS)))
                        c2 = blurred_16_9_in_9_16(clips["devs_coding"].get(int((lt - 0.94) * FPS)))
                        canvas = cv2.addWeighted(c1, 1.0 - a, c2, a, 0.0)
                    else:
                        canvas = blurred_16_9_in_9_16(clips["devs_coding"].get(int((lt - 0.94) * FPS)))
                elif t < 19.46:
                    canvas = np.empty((H, W, 3), dtype=np.uint8)
                    canvas[:HALF] = cover_fit(clips["ai_3d"].get(int((t - 16.40) * FPS)), W, HALF, 1.02)
                    canvas[HALF:] = talking_head_bottom(fr_1200, cx_norm)
                elif t < 21.82:
                    z = 1.02 + 0.08 * ((t - 19.46) / 2.36)
                    canvas = cover_fit(clips["neon_3d"].get(int((t - 18.0) * FPS)), W, H, zoom=z)
                elif t < 22.02:
                    canvas = np.full((H, W, 3), CREAM_BGR, dtype=np.uint8)
                elif t < 22.86:
                    canvas = np.full((H, W, 3), CREAM_BGR, dtype=np.uint8)
                    canvas[HALF:] = talking_head_bottom(fr_1200, cx_norm)
                else:
                    canvas = np.full((H, W, 3), CREAM_BGR, dtype=np.uint8)

                if not (21.82 <= t < 22.02):
                    pg.evaluate("(t) => window.__setTime(t)", t)
                    png = pg.screenshot(type="png", omit_background=True, animations="disabled")
                    ov = cv2.imdecode(np.frombuffer(png, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend(canvas, ov)

                ff.stdin.write(canvas.tobytes())
                n_done += 1
            b.close()
    finally:
        cap.release()
        for cl in clips.values():
            cl.close()
        ff.stdin.close()
        ff.wait()
        srv.shutdown()
        srv.server_close()
        gc.collect()

    sheet = SHEETS / "07_cream_split_broll_sheet.jpg"
    make_contact_sheet(out_mp4, sheet, [1.2, 5.2, 11.2, 15.8, 18.2, 23.2])
    print("DONE:", json.dumps({
        "style": "02_cream_split_broll_v2",
        "video": str(out_mp4),
        "sheet": str(sheet),
        "frames": n_done,
        "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "render_sec": round(time.time() - t0, 1),
    }), flush=True)


if __name__ == "__main__":
    main()
