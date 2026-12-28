#!/usr/bin/env python3
"""
Dark Terminal Bento / Orbital Hook Style Renderer (render_terminal_bento.py)
Faithfully replicates the two-act dark-mode technical explainer aesthetic:
  Act 1 (0.00 - 4.39s): Full-bleed 9:16 talking-head hook, 2-line outlined caption (no box),
      tilted concentric dotted orbital rings + stacked white/amber display title masked BEHIND hair!
  Act 2 (4.39 - 23.52s): Crisp hard cut to #050507 obsidian canvas w/ subtle dot-matrix starfield,
      persistent top-right 3:4 rounded PiP box w/ thin glowing coral-red border, dynamic top-left
      mono eyebrow + bold white title + swapping subtitle, and custom animated bento UI cards
      (sine dot-wave, SEQ audit rows, glowing orbital particle sphere + 4 satellite nodes,
      dead-air dot barrier, 01/02/03 zero-cost stack, dashed CTA banner).
No continuous karaoke subtitles! Clean subtle cross-fades & micro-animations every 1-2s.
Streams directly frame-by-frame to ffmpeg (<500 MB RAM).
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
YUNET = Path("/home/antigravity/raw-video-studio/repos/claude-video-effects/models/yunet.onnx")
for d in (WORK, EXP, SHEETS):
    d.mkdir(parents=True, exist_ok=True)

W, H, FPS = 1080, 1920, 30
CROP_W = 675  # 675x1200 -> 1080x1920 exact 9:16
T_CUT = 4.39  # Exact hard cut from Act 1 hook to Act 2 dashboard!

# PiP geometry in Act 2 (top-right rounded 3:4 portrait box, ~27% width!)
PIP_X, PIP_Y, PIP_W, PIP_H, PIP_R = 736, 78, 290, 386, 24


def crop_916(fr_1200: np.ndarray, cx_norm: float = 0.514) -> np.ndarray:
    h0, w0 = fr_1200.shape[:2]
    cx = int(cx_norm * w0)
    x0 = max(0, min(w0 - CROP_W, cx - CROP_W // 2))
    return cv2.resize(fr_1200[:, x0:x0 + CROP_W], (W, H), interpolation=cv2.INTER_CUBIC)


def crop_pip_34(fr_1200: np.ndarray, cx_norm: float = 0.514) -> np.ndarray:
    """Clean portrait 3:4 crop of speaker centered tightly for the top-right PiP box."""
    h0, w0 = fr_1200.shape[:2]
    pw = int(h0 * 3 / 4)  # 900x1200
    cx = int(cx_norm * w0)
    x0 = max(0, min(w0 - pw, cx - pw // 2))
    # Slight trim at top & bottom to frame head + upper shoulders cleanly
    sub = fr_1200[80:1190, x0:x0 + pw]
    return cv2.resize(sub, (PIP_W, PIP_H), interpolation=cv2.INTER_AREA)


def detect_face_916(clean_1200: Path, cx_norm: float = 0.514) -> dict:
    cap = cv2.VideoCapture(str(clean_1200))
    det = cv2.FaceDetectorYN.create(str(YUNET), "", (270, 480), score_threshold=0.5)
    boxes = []
    # Scan only Act 1 hook frames (0..135) for rock-solid behind-head alignment!
    for fi in range(0, min(140, int(cap.get(cv2.CAP_PROP_FRAME_COUNT))), 6):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        if not ok:
            break
        c = crop_916(fr, cx_norm)
        _, fs = det.detect(cv2.resize(c, (270, 480)))
        if fs is not None and len(fs) > 0:
            x, y, bw, bh = [float(v) * 4.0 for v in fs[0][:4]]
            boxes.append((x, y, bw, bh))
    cap.release()
    if boxes:
        mx, my, mbw, mbh = np.median(np.array(boxes), axis=0)
        return {"x": float(mx), "y": float(my), "w": float(mbw), "h": float(mbh),
                "cx": float(mx + mbw / 2), "cy": float(my + mbh / 2)}
    return {"x": 218.0, "y": 770.0, "w": 660.0, "h": 890.0, "cx": 548.0, "cy": 1215.0}


def person_mask_916(fr_916: np.ndarray, face: dict) -> np.ndarray:
    fx, fy, fw, fh = face["x"], face["y"], face["w"], face["h"]
    sw, sh = 270, 480
    sm = cv2.resize(fr_916, (sw, sh))
    gray = cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY)
    m = np.full((sh, sw), cv2.GC_PR_BGD, np.uint8)
    top_wall = max(8, int((fy - fh * 0.46) / 4))
    m[:top_wall, :] = cv2.GC_BGD
    l_end = max(4, int((fx - fw * 0.25) / 4))
    r_beg = min(sw - 4, int((fx + fw * 1.25) / 4))
    mid_y = int((fy + fh * 0.65) / 4)
    m[:mid_y, :l_end] = cv2.GC_BGD
    m[:mid_y, r_beg:] = cv2.GC_BGD
    cv2.ellipse(m, (int((fx + fw / 2) / 4), int((fy + fh * 0.48) / 4)),
                (int(fw * 0.38 / 4), int(fh * 0.42 / 4)), 0, 0, 360, cv2.GC_FGD, -1)
    hx0 = max(0, int((fx + fw * 0.12) / 4))
    hx1 = min(sw, int((fx + fw * 0.88) / 4))
    hy0 = max(top_wall, int((fy - fh * 0.34) / 4))
    hy1 = min(sh, int((fy + fh * 0.08) / 4))
    if hy1 > hy0 and hx1 > hx0:
        m[hy0:hy1, hx0:hx1][gray[hy0:hy1, hx0:hx1] < 78] = cv2.GC_FGD
    cv2.ellipse(m, (int((fx + fw / 2) / 4), int((fy + fh * 0.32) / 4)),
                (int(fw * 0.60 / 4), int(fh * 0.64 / 4)), 0, 0, 360, cv2.GC_PR_FGD, -1)
    cv2.ellipse(m, (int((fx + fw / 2) / 4), int(sh * 0.98)),
                (int(sw * 0.56), int(sh * 0.24)), 0, 0, 360, cv2.GC_PR_FGD, -1)
    m[int((fy + fh * 1.06) / 4):, max(0, int((fx - fw * 0.45) / 4)):min(sw, int((fx + fw * 1.45) / 4))] = cv2.GC_FGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(sm, m, None, bgd, fgd, 3, cv2.GC_INIT_WITH_MASK)
    fg = np.where((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    num, lab, stats, _ = cv2.connectedComponentsWithStats(fg)
    if num > 1:
        best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        fg = np.where(lab == best, 255, 0).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    fg = cv2.GaussianBlur(fg, (5, 5), 0)
    return cv2.resize(fg, (W, H), interpolation=cv2.INTER_LINEAR)


def rounded_mask(w: int, h: int, r: int) -> np.ndarray:
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return np.array(im, dtype=np.float32) / 255.0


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


def build_act1_bg_html(face: dict) -> str:
    """Tilted concentric dotted orbital rings + stacked white/amber hook title rendered BEHIND hair."""
    cy = int(face["y"] + face["h"] * 0.08)
    title_top = max(255, int(face["y"] - face["h"] * 0.44))
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face {{ font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }}
@font-face {{ font-family:'Inter'; font-weight:900; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-900-normal.woff2') format('woff2'); }}
@font-face {{ font-family:'JetBrains Mono'; font-weight:600; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-600-normal.woff2') format('woff2'); }}
html,body{{width:1080px;height:1920px;margin:0;overflow:hidden;background:transparent;}}
canvas{{position:absolute;left:0;top:0;width:1080px;height:1920px;}}
#hookTitle{{position:absolute;left:0;right:0;top:{title_top}px;text-align:center;opacity:0;}}
#hookTitle .l1{{font-family:'Inter',sans-serif;font-weight:900;font-size:108px;letter-spacing:-3px;color:#ffffff;line-height:0.96;text-shadow:0 8px 34px rgba(0,0,0,0.65);}}
#hookTitle .l2{{font-family:'Inter',sans-serif;font-weight:900;font-size:100px;letter-spacing:-2px;color:#E69A42;line-height:1.0;text-shadow:0 0 38px rgba(230,154,66,0.55), 0 8px 28px rgba(0,0,0,0.6);margin-top:8px;}}
</style></head><body>
<canvas id="c" width="1080" height="1920"></canvas>
<div id="hookTitle"><div class="l1">30-SEC REEL</div><div class="l2">4 HOURS GONE</div></div>
<script>
const c=document.getElementById('c'), ctx=c.getContext('2d');
const cx=540, cy={cy};
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const easeOut=x=>1-Math.pow(1-clamp(x,0,1),3);
window.__setTime=t=>{{
  ctx.clearRect(0,0,1080,1920);
  // Subtle dark ambient halo behind head for glowing rings pop
  const rad=ctx.createRadialGradient(cx,cy-60,40,cx,cy-60,520);
  rad.addColorStop(0,'rgba(12,6,10,0.38)');
  rad.addColorStop(1,'rgba(12,6,10,0)');
  ctx.fillStyle=rad; ctx.fillRect(0,0,1080,1920);

  // 3 concentric tilted dotted elliptical orbital rings
  const rings=[
    {{rx:420,ry:120,tilt:-0.28,dots:64,col:'#E05252',spd:0.42,r:4.4}},
    {{rx:490,ry:155,tilt:0.18, dots:78,col:'#ffffff',spd:-0.28,r:3.2}},
    {{rx:350,ry:95, tilt:-0.12,dots:46,col:'#D99B4E',spd:0.60,r:3.5}},
  ];
  const fadeIn=easeOut(t/0.45);
  const fadeOut=1-easeOut((t-3.95)/0.44);
  const alpha=fadeIn*fadeOut;
  for(const rg of rings){{
    ctx.save(); ctx.translate(cx,cy-120); ctx.rotate(rg.tilt);
    for(let i=0;i<rg.dots;i++){{
      const a=(i/rg.dots)*Math.PI*2 + t*rg.spd;
      const x=Math.cos(a)*rg.rx, y=Math.sin(a)*rg.ry;
      const depth=0.35+0.65*(0.5+0.5*Math.sin(a));
      ctx.globalAlpha=alpha*depth*0.92;
      ctx.fillStyle=rg.col;
      ctx.shadowColor=rg.col; ctx.shadowBlur=10;
      ctx.beginPath(); ctx.arc(x,y,rg.r*(0.7+0.4*depth),0,Math.PI*2); ctx.fill();
    }}
    ctx.restore();
  }}
  ctx.globalAlpha=1; ctx.shadowBlur=0;

  // Behind-the-head title enters at 2.35s, exits upward w/ motion-blur fade at 3.85s
  const ht=document.getElementById('hookTitle');
  if(t<2.30){{ ht.style.opacity=0; }}
  else if(t<3.82){{
    const p=easeOut((t-2.30)/0.34);
    ht.style.opacity=p;
    ht.style.transform=`translateY(${{(1-p)*48}}px) scale(${{0.92+0.08*p}})`;
    ht.style.filter='blur(0px)';
  }} else {{
    const p=easeOut((t-3.82)/0.48);
    ht.style.opacity=1-p;
    ht.style.transform=`translateY(${{-p*75}}px) scale(${{1+0.04*p}})`;
    ht.style.filter=`blur(${{p*14}}px)`;
  }}
}};
window.__setTime(0); window.__READY=true;
</script></body></html>"""


def build_act1_fg_html() -> str:
    """Act 1 lower-third static 2-line heavy outlined hook caption (0.00-2.50s), NO box/pill."""
    return """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:900; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-900-normal.woff2') format('woff2'); }
html,body{width:1080px;height:1920px;margin:0;overflow:hidden;background:transparent;}
#vig{position:absolute;inset:0;background:linear-gradient(180deg,rgba(5,5,7,0.32) 0%,rgba(5,5,7,0) 26%,rgba(5,5,7,0) 64%,rgba(5,5,7,0.55) 100%);}
#cap{position:absolute;left:64px;right:64px;top:1380px;text-align:center;font-family:'Inter',sans-serif;font-weight:900;font-size:82px;line-height:1.10;letter-spacing:-2px;color:#ffffff;-webkit-text-stroke:10px #050507;paint-order:stroke fill;text-shadow:0 12px 32px rgba(0,0,0,0.82);}
</style></head><body>
<div id="vig"></div>
<div id="cap">4 hours just to<br>edit one reel?</div>
<script>
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const easeOut=x=>1-Math.pow(1-clamp(x,0,1),3);
window.__setTime=t=>{
  const el=document.getElementById('cap');
  if(t<2.28){
    const p=easeOut(t/0.26);
    el.style.opacity=p;
    el.style.transform=`translateY(${(1-p)*18}px)`;
  } else {
    const p=easeOut((t-2.28)/0.28);
    el.style.opacity=1-p;
    el.style.transform=`translateY(${-p*14}px)`;
  }
};
window.__setTime(0); window.__READY=true;
</script></body></html>"""


def build_act2_html() -> str:
    """
    Complete Obsidian #050507 Dark Terminal Bento Dashboard (4.39 - 23.52s).
    Chapters synced exactly to clean_edl.json:
      Ch1 [4.39 -  6.04s]: WORKFLOW • RESET      / No More
      Ch2 [6.04 - 12.05s]: INPUT • PHONE CAM     / Raw Take (dot-wave + SEQ_01..06 audit rows)
      Ch3 [12.05- 19.46s]: PIPELINE • DRIVE → AI / Auto Edit (particle sphere + 4 nodes + dot barrier)
      Ch4 [19.46- 22.01s]: REALITY CHECK • STACK / Zero Cost (01/02/03 cards)
      Ch5 [22.01- 23.52s]: READY • OPEN PIPELINE / Get Setup (+ bottom dashed CTA banner)
    """
    return """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
@font-face { font-family:'Inter'; font-weight:500; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-500-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:700; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-700-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:800; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-800-normal.woff2') format('woff2'); }
@font-face { font-family:'Inter'; font-weight:900; src:url('/vendor/node_modules/@fontsource/inter/files/inter-latin-900-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:500; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-500-normal.woff2') format('woff2'); }
@font-face { font-family:'JetBrains Mono'; font-weight:600; src:url('/vendor/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-600-normal.woff2') format('woff2'); }

:root{
  --bg:#050507; --card:#0b0b10; --card2:#101018;
  --red:#E05252; --amber:#D99B4E; --mint:#3DD68C; --cyan:#4DB8FF; --muted:#8E93A6;
}
*{box-sizing:border-box;}
html,body{width:1080px;height:1920px;margin:0;overflow:hidden;background:transparent;color:#fff;font-family:'Inter',sans-serif;}
canvas#bgc{position:absolute;inset:0;width:1080px;height:1920px;z-index:0;}
canvas#viz{position:absolute;inset:0;width:1080px;height:1920px;z-index:2;pointer-events:none;}

/* Thin hairline top progress */
#prog{position:absolute;top:0;left:0;height:4px;background:linear-gradient(90deg,var(--red),var(--amber),var(--mint));z-index:10;}

/* Persistent Top-Left Header aligned beside PiP (x=54..700, y=96..440) */
#hdr{position:absolute;left:58px;top:116px;width:640px;z-index:5;}
#eye{font-family:'JetBrains Mono',monospace;font-size:21px;font-weight:600;letter-spacing:3.2px;color:var(--red);text-transform:uppercase;}
#title{font-family:'Inter',sans-serif;font-weight:900;font-size:94px;line-height:0.98;letter-spacing:-3.5px;color:#fff;margin-top:16px;}
#sub{font-family:'JetBrains Mono',monospace;font-size:24px;font-weight:500;color:#C88D7C;margin-top:20px;line-height:1.35;}
#hdrRule{position:absolute;left:58px;right:54px;top:498px;height:1px;background:linear-gradient(90deg,rgba(224,82,82,0.5),rgba(255,255,255,0.08));z-index:4;}

/* Bottom Bento Region (y=530..1860) */
.chapter{position:absolute;left:58px;right:54px;top:538px;bottom:64px;z-index:3;opacity:0;pointer-events:none;}
.dcard{background:rgba(11,11,16,0.92);border:2px dashed rgba(224,82,82,0.68);border-radius:22px;padding:32px 36px;}
.dcard.amber{border-color:rgba(217,155,78,0.72);}
.dcard.mint{border-color:rgba(61,214,140,0.72);}
.dcard.cyan{border-color:rgba(77,184,255,0.72);}
.dcard.solid{border:1.5px solid rgba(255,255,255,0.16);background:rgba(13,13,18,0.96);}
.mono{font-family:'JetBrains Mono',monospace;}
.tag{display:inline-block;padding:6px 14px;border-radius:8px;font-family:'JetBrains Mono',monospace;font-size:17px;font-weight:600;letter-spacing:1px;border:1px solid rgba(255,255,255,0.18);color:#cfd4e6;}
.tag.red{border-color:rgba(224,82,82,0.65);color:#ff7b7b;background:rgba(224,82,82,0.14);}
.tag.mint{border-color:rgba(61,214,140,0.65);color:#5ef0aa;background:rgba(61,214,140,0.12);}
.tag.amber{border-color:rgba(217,155,78,0.65);color:#f3ba73;background:rgba(217,155,78,0.12);}
.tag.cyan{border-color:rgba(77,184,255,0.65);color:#7bcaff;background:rgba(77,184,255,0.12);}
.hilite-red{background:rgba(224,82,82,0.28);padding:2px 10px;border-radius:6px;color:#ffd0d0;}
.hilite-amber{background:rgba(217,155,78,0.25);padding:2px 10px;border-radius:6px;color:#ffe4be;}

/* CH1: Stopped Old Workflow */
#ch1-main{margin-top:46px;}
.avatar{width:62px;height:62px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono';font-weight:600;font-size:22px;background:#1b1214;border:2px solid var(--red);color:#ff8a8a;}
.barTrack{height:18px;border-radius:999px;background:#16161f;border:1px dashed rgba(255,255,255,0.18);overflow:hidden;margin-top:26px;}
.barFill{height:100%;border-radius:999px;}
.row2{display:flex;gap:24px;margin-top:34px;}
.mini{flex:1;padding:26px 28px;}

/* CH2: Raw Take Dot Wave + SEQ Audit Rows */
.seqRow{display:flex;align-items:center;justify-content:space-between;background:rgba(13,13,19,0.92);border:1.5px solid rgba(255,255,255,0.10);border-radius:16px;padding:18px 26px;margin-bottom:16px;}
.seqRow.err{border:1.5px dashed rgba(224,82,82,0.85);background:rgba(48,14,16,0.52);}
.seqRow.ok{border:1.5px dashed rgba(61,214,140,0.60);background:rgba(10,36,25,0.34);}
.seqId{font-family:'JetBrains Mono';font-size:21px;font-weight:600;color:#8E93A6;width:130px;}
.seqName{font-family:'Inter';font-size:26px;font-weight:700;color:#fff;flex:1;}

/* CH3: Particle Sphere Satellite Nodes */
.node{position:absolute;padding:14px 22px;border-radius:14px;background:rgba(10,10,15,0.94);border:2px dashed var(--cyan);font-family:'JetBrains Mono';font-size:20px;font-weight:600;letter-spacing:0.6px;white-space:nowrap;box-shadow:0 12px 32px rgba(0,0,0,0.65);}

/* CH4/CH5: Outro 01/02/03 Stack + CTA Banner */
.numCard{display:flex;align-items:center;gap:28px;padding:34px 36px;margin-bottom:26px;border-radius:22px;background:rgba(11,11,16,0.94);}
.numIdx{font-family:'JetBrains Mono';font-size:52px;font-weight:600;min-width:84px;}
.numBody{flex:1;}
.numTitle{font-family:'Inter';font-size:44px;font-weight:900;letter-spacing:-1px;}
.numDesc{font-family:'JetBrains Mono';font-size:21px;color:#A1A6BA;margin-top:8px;}
.numStat{font-family:'JetBrains Mono';font-size:48px;font-weight:600;}

/* Glowing PiP border overlay (actual video composited underneath at PIP_X,PIP_Y) */
#pipFrame{position:absolute;left:734px;top:76px;width:294px;height:390px;border-radius:25px;border:2.5px solid #E05252;box-shadow:0 0 28px rgba(224,82,82,0.36), inset 0 0 18px rgba(0,0,0,0.22);z-index:8;pointer-events:none;}
#pipDot{position:absolute;right:16px;top:16px;display:flex;align-items:center;gap:7px;background:rgba(5,5,7,0.72);padding:5px 11px;border-radius:999px;font-family:'JetBrains Mono';font-size:13px;font-weight:600;color:#fff;}
#pipDot span{width:8px;height:8px;border-radius:50%;background:#E05252;box-shadow:0 0 8px #E05252;}
</style></head><body>

<canvas id="bgc" width="1080" height="1920"></canvas>
<div id="prog"></div>

<div id="hdr">
  <div id="eye">WORKFLOW • RESET</div>
  <div id="title">No More</div>
  <div id="sub">old manual timeline • dropped</div>
</div>
<div id="hdrRule"></div>

<div id="pipFrame"><div id="pipDot"><span></span>RAW CAM</div></div>

<!-- CH1: [4.39 - 6.04s] Stopped Manual Editing -->
<div class="chapter" id="ch1">
  <div class="dcard solid" id="ch1-main">
    <div style="display:flex;align-items:center;gap:18px;">
      <div class="avatar">04h</div>
      <div>
        <div style="font-size:29px;font-weight:800;">Manual Reel Editing</div>
        <div class="mono" style="font-size:19px;color:#8E93A6;margin-top:4px;">@old_workflow • timeline + keyframes</div>
      </div>
      <span class="tag red" style="margin-left:auto;">STOPPED</span>
    </div>
    <div style="font-size:36px;font-weight:700;line-height:1.35;margin-top:34px;">
      “Spending <span class="hilite-red">4 hours manually</span> scrubbing dead air &amp; retakes for one 30-second reel.”
    </div>
    <div class="barTrack"><div class="barFill" id="ch1-bar" style="width:22%;background:linear-gradient(90deg,#E05252,#9b2626);"></div></div>
    <div class="mono" style="display:flex;justify-content:space-between;font-size:19px;color:#ff8484;margin-top:14px;">
      <span>MANUAL PROGRESS: STALLED</span><span>CANCELLED ✗</span>
    </div>
  </div>
  <div class="row2">
    <div class="dcard mini" id="ch1-a">
      <div class="mono" style="font-size:18px;color:#ff8484;">BEFORE</div>
      <div style="font-size:74px;font-weight:900;margin-top:10px;letter-spacing:-3px;">4.0h</div>
      <div class="mono" style="font-size:18px;color:#8E93A6;margin-top:6px;">PER 30s REEL</div>
    </div>
    <div class="dcard mint mini" id="ch1-b">
      <div class="mono" style="font-size:18px;color:#5ef0aa;">NOW</div>
      <div style="font-size:74px;font-weight:900;margin-top:10px;letter-spacing:-3px;color:#3DD68C;">0 min</div>
      <div class="mono" style="font-size:18px;color:#8E93A6;margin-top:6px;">FULLY AUTOMATED</div>
    </div>
  </div>
</div>

<!-- CH2: [6.04 - 12.05s] Raw Take Dot Wave + SEQ_01..06 Audit Rows -->
<div class="chapter" id="ch2">
  <div class="dcard amber" style="padding:26px 32px;height:256px;background:rgba(11,11,16,0.12);">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <span class="mono" style="font-size:19px;color:#f3ba73;letter-spacing:1.4px;">VID_20261228_184059.MP4</span>
      <span class="tag amber">RAW • 40.6s</span>
    </div>
    <div class="mono" style="font-size:16px;color:#8E93A6;margin-top:148px;display:flex;justify-content:space-between;">
      <span>AUDIO ENVELOPE · 10ms RMS SCAN</span><span id="ch2-scan">SCANNING...</span>
    </div>
  </div>
  <div style="margin-top:28px;">
    <div class="mono" style="font-size:18px;color:#8E93A6;letter-spacing:2px;margin-bottom:14px;">SEGMENT AUDIT LOG</div>
    <div class="seqRow" id="s0"><span class="seqId">SEG_01</span><span class="seqName">00:00  False Start #1</span><span class="tag red" id="st0">SCAN</span></div>
    <div class="seqRow" id="s1"><span class="seqId">SEG_02</span><span class="seqName">00:06  Hook · 4 Hours</span><span class="tag" id="st1">WAIT</span></div>
    <div class="seqRow" id="s2"><span class="seqId">SEG_03</span><span class="seqName">00:11  Band Kar Diya</span><span class="tag" id="st2">WAIT</span></div>
    <div class="seqRow" id="s3"><span class="seqId">SEG_04</span><span class="seqName">00:13  Raw Take + Pauses</span><span class="tag" id="st3">WAIT</span></div>
    <div class="seqRow" id="s4"><span class="seqId">SEG_05</span><span class="seqName">00:19  4× Drive Retakes</span><span class="tag red" id="st4">SCAN</span></div>
    <div class="seqRow" id="s5"><span class="seqId">SEG_06</span><span class="seqName">00:29  Drive → AI → ₹0</span><span class="tag" id="st5">WAIT</span></div>
  </div>
  <div class="dcard" id="ch2-foot" style="padding:20px 28px;margin-top:14px;display:flex;justify-content:space-between;align-items:center;border-color:rgba(217,155,78,0.55);">
    <span class="mono" style="font-size:20px;color:#ffe4be;">MISTAKES DETECTED: <b style="color:#ff7b7b;">5 RETAKES</b></span>
    <span class="mono" style="font-size:20px;color:#5ef0aa;">CUT: <b>-17.1s</b></span>
  </div>
</div>

<!-- CH3: [12.05 - 19.46s] Glowing Particle Sphere + 4 Satellite Nodes + Dot Barrier -->
<div class="chapter" id="ch3">
  <div style="position:relative;height:760px;">
    <div class="node" id="n0" style="left:6px;top:38px;border-color:#D99B4E;color:#f3ba73;">● G-DRIVE INBOX</div>
    <div class="node" id="n1" style="right:6px;top:38px;border-color:#E05252;color:#ff8a8a;">● SILENCE CUT -17s</div>
    <div class="node" id="n2" style="left:6px;top:630px;border-color:#4DB8FF;color:#7bcaff;">● FACE TRACK 48/48</div>
    <div class="node" id="n3" style="right:6px;top:630px;border-color:#3DD68C;color:#5ef0aa;">● DEPTH FX LAYER</div>
  </div>
  <div class="dcard" style="margin-top:40px;height:310px;padding:24px 30px;border-color:rgba(224,82,82,0.75);position:relative;background:rgba(11,11,16,0.12);">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <span class="mono" style="font-size:19px;color:#ff8a8a;letter-spacing:1.4px;">DEAD-AIR &amp; RETAKE FILTER</span>
      <span class="tag red">AUTO-BLOCKED</span>
    </div>
    <div class="mono" style="position:absolute;right:38px;top:118px;background:#240d0f;border:2px solid #E05252;border-radius:12px;padding:18px 22px;color:#ff8a8a;font-size:19px;text-align:center;line-height:1.45;">
      <b>5 RETAKES</b><br><span style="color:#fff;">BLOCKED</span><br><span style="font-size:15px;color:#d8a3a3;">-17.1s</span>
    </div>
    <div class="mono" style="position:absolute;left:30px;bottom:20px;font-size:17px;color:#8E93A6;">
      <span style="color:#ff8a8a;">●</span> RETAKES STOPPED &nbsp;&nbsp; <span style="color:#5ef0aa;">●</span> CLEAN SPEECH KEPT
    </div>
  </div>
</div>

<!-- CH4 & CH5: [19.46 - 23.52s] Zero Cost Stack + Dashed CTA Banner -->
<div class="chapter" id="ch4">
  <div class="dcard solid" id="oldBar" style="padding:24px 32px;margin-bottom:34px;border-color:rgba(224,82,82,0.45);">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <span class="mono" style="font-size:19px;color:#ff8a8a;">OLD STACK: PREMIERE • CAPCUT • PAID AI</span>
      <span class="tag red">REPLACED ✗</span>
    </div>
    <div class="barTrack" style="margin-top:16px;height:12px;"><div class="barFill" style="width:24%;background:#E05252;"></div></div>
  </div>

  <div class="numCard" id="z0" style="border:2px dashed #E05252;">
    <div class="numIdx" style="color:#ff7b7b;">01</div>
    <div class="numBody">
      <div class="numTitle">ZERO APPS</div>
      <div class="numDesc">No editing app • Drop raw take in Drive</div>
    </div>
    <div class="numStat" style="color:#ff7b7b;">0</div>
  </div>

  <div class="numCard" id="z1" style="border:2px dashed #D99B4E;">
    <div class="numIdx" style="color:#f3ba73;">02</div>
    <div class="numBody">
      <div class="numTitle">ZERO TIMELINE</div>
      <div class="numDesc">Auto 10ms RMS cuts + 30ms audio fades</div>
    </div>
    <div class="numStat" style="color:#f3ba73;">0</div>
  </div>

  <div class="numCard" id="z2" style="border:2px dashed #4DB8FF;">
    <div class="numIdx" style="color:#7bcaff;">03</div>
    <div class="numBody">
      <div class="numTitle">ZERO RUPAYE</div>
      <div class="numDesc">100% local open-source • Whisper + YuNet</div>
    </div>
    <div class="numStat" style="color:#7bcaff;">₹0</div>
  </div>

  <div class="dcard mint" id="ctaBanner" style="margin-top:44px;padding:34px 36px;text-align:center;background:rgba(10,28,20,0.88);opacity:0;">
    <div style="font-size:44px;font-weight:900;letter-spacing:-1px;color:#fff;">FOLLOW FOR THE SETUP →</div>
    <div class="mono" style="font-size:20px;color:#5ef0aa;letter-spacing:2px;margin-top:12px;">G-DRIVE INBOX • AUTO-CUT • BEHIND-HEAD FX</div>
  </div>
</div>

<canvas id="viz" width="1080" height="1920"></canvas>

<script>
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const easeOut=x=>1-Math.pow(1-clamp(x,0,1),3);
const backOut=x=>{const u=clamp(x,0,1),c=1.6;return 1+(c+1)*Math.pow(u-1,3)+c*Math.pow(u-1,2);};

// Deterministic sparse starfield/dot-matrix noise
const bgc=document.getElementById('bgc'), bctx=bgc.getContext('2d');
const stars=[];
let seed=42;
function rnd(){ seed=(seed*1664525+1013904223)%4294967296; return seed/4294967296; }
for(let i=0;i<155;i++) stars.push({x:rnd()*1080,y:rnd()*1920,r:0.8+rnd()*1.6,a:0.10+rnd()*0.28,sp:0.4+rnd()*1.4});

const viz=document.getElementById('viz'), vctx=viz.getContext('2d');

const HDRS=[
  [0.00,  'WORKFLOW • RESET',      '#E05252', 'No More',    'old manual timeline • dropped',     '#C88D7C'],
  [6.04,  'INPUT • PHONE CAM',     '#D99B4E', 'Raw Take',   'one unedited clip • 40.6s',         '#D8B181'],
  [9.20,  'INPUT • PHONE CAM',     '#D99B4E', 'Raw Take',   'pauses & 5 mistakes detected',      '#ff8a8a'],
  [12.05, 'PIPELINE • DRIVE → AI', '#4DB8FF', 'Auto Edit',  'dropped in google drive inbox',     '#8ecaff'],
  [14.20, 'PIPELINE • DRIVE → AI', '#E05252', 'Auto Edit',  'silence cut • -17.1s removed',      '#ff8a8a'],
  [15.40, 'PIPELINE • DRIVE → AI', '#4DB8FF', 'Auto Edit',  'yunet face tracking • 48/48 lock',  '#7bcaff'],
  [17.30, 'PIPELINE • DRIVE → AI', '#3DD68C', 'Auto Edit',  'behind-head depth layers added',    '#5ef0aa'],
  [19.46, 'REALITY CHECK • STACK', '#3DD68C', 'Zero Cost',  'no apps • no timeline • ₹0',        '#75e7b0'],
  [22.01, 'READY • OPEN PIPELINE', '#4DB8FF', 'Get Setup',  'follow for the exact workflow',     '#7bcaff'],
];

function drawStars(t){
  bctx.fillStyle='#050507'; bctx.fillRect(0,0,1080,1920);
  // Subtle corner obsidian glow
  const g=bctx.createRadialGradient(880,260,30,880,260,650);
  g.addColorStop(0,'rgba(224,82,82,0.09)'); g.addColorStop(1,'rgba(5,5,7,0)');
  bctx.fillStyle=g; bctx.fillRect(0,0,1080,1920);
  for(const s of stars){
    const tw=0.55+0.45*Math.sin(t*s.sp+s.x);
    bctx.globalAlpha=s.a*tw;
    bctx.fillStyle='#c9cedf';
    bctx.fillRect(s.x,s.y,s.r*1.6,s.r*1.6);
  }
  bctx.globalAlpha=1;
}

function drawCh2Wave(t){
  // Double-helix inspired dot waveform inside the CH2 top amber card (x=90..990, y=595..735)
  const lt=t-6.04;
  for(let i=0;i<54;i++){
    const u=i/53;
    const x=104+u*864;
    const env=0.35+0.65*Math.abs(Math.sin(u*Math.PI*3.2+lt*1.4));
    const y1=672+Math.sin(u*14+lt*4.8)*34*env;
    const y2=672-Math.sin(u*14+lt*4.8)*34*env;
    vctx.fillStyle=(i%6===0||i===4||i===34)?'#E05252':'#4DB8FF';
    vctx.beginPath(); vctx.arc(x,y1,4.6,0,Math.PI*2); vctx.fill();
    vctx.fillStyle=(i%6===0||i===4||i===34)?'#ff7b7b':'#D99B4E';
    vctx.beginPath(); vctx.arc(x,y2,4.2,0,Math.PI*2); vctx.fill();
    if(i%3===0){
      vctx.strokeStyle='rgba(255,255,255,0.14)'; vctx.lineWidth=1.4;
      vctx.beginPath(); vctx.moveTo(x,y1); vctx.lineTo(x,y2); vctx.stroke();
    }
  }
  // Scanning cursor line
  const sx=104+((lt*0.26)%1)*864;
  vctx.strokeStyle='#D99B4E'; vctx.lineWidth=2.5;
  vctx.beginPath(); vctx.moveTo(sx,620); vctx.lineTo(sx,726); vctx.stroke();
}

function drawCh3SphereAndBarrier(t){
  const lt=t-12.05;
  const cx=540, cy=918;
  // Dashed connector lines to 4 satellite nodes
  const targets=[[190,606,'#D99B4E',0.35],[890,606,'#E05252',2.15],[190,1194,'#4DB8FF',3.35],[890,1194,'#3DD68C',5.25]];
  for(const [tx,ty,col,dt] of targets){
    const p=easeOut((lt-dt)/0.45);
    if(p<=0) continue;
    vctx.save(); vctx.setLineDash([7,7]); vctx.strokeStyle=col; vctx.globalAlpha=0.65*p; vctx.lineWidth=2.2;
    vctx.beginPath(); vctx.moveTo(cx,cy); vctx.lineTo(cx+(tx-cx)*p,cy+(ty-cy)*p); vctx.stroke();
    vctx.restore();
  }
  // Concentric orbital dotted rings around AI sphere
  for(const [rx,ry,col,spd,cnt] of [[242,74,'#E05252',0.9,44],[288,108,'#ffffff',-0.55,54]]){
    vctx.save(); vctx.translate(cx,cy); vctx.rotate(col==='#E05252'?-0.22:0.24);
    for(let i=0;i<cnt;i++){
      const a=(i/cnt)*Math.PI*2+lt*spd;
      vctx.globalAlpha=0.30+0.62*(0.5+0.5*Math.sin(a));
      vctx.fillStyle=col;
      vctx.beginPath(); vctx.arc(Math.cos(a)*rx,Math.sin(a)*ry,3.2,0,Math.PI*2); vctx.fill();
    }
    vctx.restore();
  }
  // Glowing dotted sphere (AI CORE)
  for(let i=0;i<180;i++){
    const phi=Math.acos(1-2*(i+0.5)/180);
    const theta=Math.PI*(1+Math.sqrt(5))*i + lt*0.9;
    const R=128;
    const x=cx+R*Math.sin(phi)*Math.cos(theta);
    const y=cy+R*Math.cos(phi);
    const z=Math.sin(phi)*Math.sin(theta);
    if(z<-0.35) continue;
    vctx.globalAlpha=0.35+0.65*(z+1)/2;
    vctx.fillStyle=(i%3===0)?'#ffffff':'#E05252';
    vctx.beginPath(); vctx.arc(x,y,2.2+1.6*(z+1)/2,0,Math.PI*2); vctx.fill();
  }
  vctx.globalAlpha=1;
  // Center sphere badge
  vctx.fillStyle='rgba(5,5,7,0.80)';
  vctx.beginPath(); vctx.roundRect(cx-92,cy-26,184,52,12); vctx.fill();
  vctx.strokeStyle='#E05252'; vctx.lineWidth=1.8; vctx.stroke();
  vctx.fillStyle='#ffffff'; vctx.font='600 22px "JetBrains Mono",monospace'; vctx.textAlign='center'; vctx.textBaseline='middle';
  vctx.fillText('AI EDITOR',cx,cy+1);

  // Dead-air / retake barrier animation inside bottom card (y=1420..1600, barrier at x=730)
  const bx=722;
  vctx.save();
  vctx.strokeStyle='#E05252'; vctx.lineWidth=5; vctx.shadowColor='#E05252'; vctx.shadowBlur=16;
  vctx.beginPath(); vctx.moveTo(bx,1440); vctx.lineTo(bx,1605); vctx.stroke();
  vctx.restore();
  const rowsY=[1468,1524,1580];
  for(let r=0;r<3;r++){
    for(let k=0;k<9;k++){
      const rawX=118+((lt*185+k*74+r*22)%605);
      const isBad=(r!==1 || k%3===0);
      const x=isBad ? Math.min(rawX, bx-14) : 118+((lt*210+k*95)%640);
      vctx.fillStyle=isBad ? (rawX>bx-32?'#ff4d4d':'#D99B4E') : '#3DD68C';
      vctx.beginPath(); vctx.arc(x,rowsY[r],isBad?6.5:5.5,0,Math.PI*2); vctx.fill();
    }
  }
}

window.__setTime=t=>{
  drawStars(t);
  vctx.clearRect(0,0,1080,1920);
  document.getElementById('prog').style.width=(clamp(t/23.52,0,1)*100).toFixed(2)+'%';

  // Update header
  let h=HDRS[0]; for(const x of HDRS) if(t>=x[0]) h=x;
  const eye=document.getElementById('eye');
  eye.textContent=h[1]; eye.style.color=h[2];
  document.getElementById('title').textContent=h[3];
  const sub=document.getElementById('sub');
  sub.textContent=h[4]; sub.style.color=h[5];

  // Chapter visibility w/ crisp crossfade
  const setCh=(id,a,b)=>{
    const el=document.getElementById(id);
    if(t<a||t>b){ el.style.opacity=0; return 0; }
    const fi=easeOut((t-a)/0.22);
    const fo=b<23.4 ? 1-easeOut((t-(b-0.18))/0.18) : 1;
    const o=fi*fo;
    el.style.opacity=o;
    el.style.transform=`translateY(${(1-fi)*20}px)`;
    return o;
  };

  if(setCh('ch1',4.39,6.08)>0){
    const lt=t-4.39;
    document.getElementById('ch1-bar').style.width=(16+12*Math.sin(lt*3))+'%';
    document.getElementById('ch1-a').style.transform=`scale(${0.92+0.08*backOut(lt/0.28)})`;
    document.getElementById('ch1-b').style.transform=`scale(${0.92+0.08*backOut((lt-0.25)/0.28)})`;
  }

  if(setCh('ch2',6.04,12.08)>0){
    drawCh2Wave(t);
    const lt=t-6.04;
    const rows=[
      [0,0.4,'err','CUT ✗'], [1,1.0,'ok','KEEP ✓'], [2,1.6,'ok','KEEP ✓'],
      [3,2.2,'ok','KEEP ✓'], [4,3.1,'err','CUT ✗'], [5,3.7,'ok','KEEP ✓'],
    ];
    for(const [idx,dt,cls,lbl] of rows){
      const r=document.getElementById('s'+idx);
      const st=document.getElementById('st'+idx);
      const p=easeOut((lt-dt)/0.24);
      r.style.opacity=p;
      r.style.transform=`translateX(${(1-p)*-22}px)`;
      if(lt>=dt+0.35){
        r.className='seqRow '+cls;
        st.className='tag '+(cls==='err'?'red':'mint');
        st.textContent=lbl;
      } else {
        r.className='seqRow';
        st.className='tag';
        st.textContent='WAIT';
      }
    }
    document.getElementById('ch2-scan').textContent=lt>3.9?'AUDIT DONE ✓':'SCANNING...';
    document.getElementById('ch2-foot').style.opacity=easeOut((lt-3.5)/0.3);
  }

  if(setCh('ch3',12.05,19.48)>0){
    drawCh3SphereAndBarrier(t);
    const lt=t-12.05;
    [[0,0.35],[1,2.15],[2,3.35],[3,5.25]].forEach(([i,dt])=>{
      const el=document.getElementById('n'+i);
      const p=lt>=dt ? backOut((lt-dt)/0.32) : 0;
      el.style.transform=`scale(${p})`;
      el.style.opacity=p>0.01?1:0;
    });
  }

  if(setCh('ch4',19.46,24.0)>0){
    document.getElementById('oldBar').style.opacity=easeOut((t-19.46)/0.25);
    [[0,19.46],[1,20.18],[2,21.04]].forEach(([i,dt])=>{
      const el=document.getElementById('z'+i);
      const p=t>=dt ? backOut((t-dt)/0.28) : 0;
      el.style.transform=`translateY(${(1-clamp(p,0,1))*26}px) scale(${0.92+0.08*p})`;
      el.style.opacity=t>=dt?1:0;
    });
    const cb=document.getElementById('ctaBanner');
    const cp=t>=22.01 ? backOut((t-22.01)/0.30) : 0;
    cb.style.opacity=t>=22.01?1:0;
    cb.style.transform=`translateY(${(1-clamp(cp,0,1))*30}px) scale(${0.94+0.06*cp})`;
  }
};
window.__setTime(4.5); window.__READY=true;
</script></body></html>"""


def make_contact_sheet(video_path: Path, out_jpg: Path, timestamps: list[float]):
    imgs = []
    for k, ts in enumerate(timestamps):
        fp = Path(f"/tmp/cs_bento_{k}.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}",
                        "-i", str(video_path), "-frames:v", "1", "-q:v", "3", str(fp)], check=True)
        imgs.append(Image.open(fp).convert("RGB"))
        fp.unlink(missing_ok=True)
    cols, rows = 3, 2
    tw = 360
    th = int(tw * imgs[0].height / imgs[0].width)
    pad = 8
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (10, 12, 18))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    for i, (im, ts) in enumerate(zip(imgs, timestamps)):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), pad + r * (th + pad)
        sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle([x + 8, y + 8, x + 84, y + 32], fill=(0, 0, 0))
        draw.text((x + 14, y + 10), f"{ts:.1f}s", fill=(255, 224, 102), font=font)
    sheet.save(str(out_jpg), quality=90)


def main():
    t0 = time.time()
    clean_1200 = WORK / "clean_cut_1200.mp4"
    out_mp4 = EXP / "06_dark_terminal_bento.mp4"
    ov_dir = WORK / "ov_terminal_bento"
    ov_dir.mkdir(parents=True, exist_ok=True)

    cx_norm = 0.514
    face916 = detect_face_916(clean_1200, cx_norm)
    print("Act 1 face916:", face916, flush=True)

    (ov_dir / "act1_bg.html").write_text(build_act1_bg_html(face916), encoding="utf-8")
    (ov_dir / "act1_fg.html").write_text(build_act1_fg_html(), encoding="utf-8")
    (ov_dir / "act2.html").write_text(build_act2_html(), encoding="utf-8")

    # Subtle dark obsidian synth bed + crisp chapter/UI SFX synced to every cut & node pop!
    aud = load_audio_mono_44k(clean_1200)
    na = len(aud)
    tax = np.arange(na, dtype=np.float32) / SR
    bed = (
        np.sin(2 * np.pi * 55.0 * tax) * 0.048
        + np.sin(2 * np.pi * 82.41 * tax) * 0.022
    ) * (0.72 + 0.28 * np.sin(2 * np.pi * 1.1 * tax))
    sfx = np.zeros(na, dtype=np.float32)
    add_sfx_at(sfx, sfx_whoosh(0.28, 1600), 2.30, 0.22)  # behind-head title reveal
    add_sfx_at(sfx, sfx_boom(0.32, 118, 40), T_CUT, 0.34)  # hard cut -> dark dashboard
    add_sfx_at(sfx, sfx_whoosh(0.22, 1900), 6.04, 0.22)  # CH2 raw take
    for dt in (6.44, 7.04, 7.64, 8.24, 9.14, 9.74):
        add_sfx_at(sfx, sfx_pop(340, 760, 0.06), dt, 0.14)  # SEQ rows
    add_sfx_at(sfx, sfx_whoosh(0.24, 1800), 12.05, 0.25)  # CH3 sphere
    for dt in (12.40, 14.20, 15.40, 17.30):
        add_sfx_at(sfx, sfx_pop(280, 680, 0.08), dt, 0.22)  # 4 satellite nodes
    for dt in (19.46, 20.18, 21.04):
        add_sfx_at(sfx, sfx_pop(320, 820, 0.08), dt, 0.28)  # Zero apps / timeline / rupaye
    add_sfx_at(sfx, sfx_chime(880, 0.72), 22.01, 0.28)  # CTA banner

    mixed = np.tanh((aud + bed + sfx) * 1.05)
    peak = max(float(np.max(np.abs(mixed))), 1e-6)
    wav_out = ov_dir / "audio.wav"
    save_stereo_wav(wav_out, mixed * (0.88 / peak), mixed * (0.88 / peak))

    pip_alpha = rounded_mask(PIP_W, PIP_H, PIP_R)[:, :, None]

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
        "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest",
        str(out_mp4),
    ], stdin=subprocess.PIPE)

    n_done = 0
    last_mask = None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(
                executable_path="/usr/bin/google-chrome",
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            pg1_bg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg1_bg.goto(f"http://127.0.0.1:{port}/act1_bg.html", wait_until="load")
            pg1_bg.wait_for_function("() => window.__READY === true")
            pg1_bg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            pg1_fg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg1_fg.goto(f"http://127.0.0.1:{port}/act1_fg.html", wait_until="load")
            pg1_fg.wait_for_function("() => window.__READY === true")
            pg1_fg.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            pg2 = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg2.goto(f"http://127.0.0.1:{port}/act2.html", wait_until="load")
            pg2.wait_for_function("() => window.__READY === true")
            pg2.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

            while True:
                ok, fr_1200 = cap.read()
                if not ok:
                    break
                t = n_done / FPS
                if t < T_CUT:
                    # ACT 1: full-bleed 9:16 + behind-head orbital rings/title + outlined hook caption
                    canvas = crop_916(fr_1200, cx_norm)
                    if n_done % 4 == 0 or last_mask is None:
                        last_mask = person_mask_916(canvas, face916)
                    pg1_bg.evaluate("(t) => window.__setTime(t)", t)
                    bg_png = pg1_bg.screenshot(type="png", omit_background=True, animations="disabled")
                    bg_ov = cv2.imdecode(np.frombuffer(bg_png, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    with_bg = blend(canvas, bg_ov)
                    mf = (last_mask.astype(np.float32) / 255.0)[:, :, None]
                    canvas = np.clip(canvas.astype(np.float32) * mf + with_bg.astype(np.float32) * (1.0 - mf), 0, 255).astype(np.uint8)

                    pg1_fg.evaluate("(t) => window.__setTime(t)", t)
                    fg_png = pg1_fg.screenshot(type="png", omit_background=True, animations="disabled")
                    fg_ov = cv2.imdecode(np.frombuffer(fg_png, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
                    canvas = blend(canvas, fg_ov)
                else:
                    # ACT 2: obsidian bento dashboard rendered with opaque JPEG (fast!) + rounded PiP video
                    pg2.evaluate("(t) => window.__setTime(t)", t)
                    ui_jpg = pg2.screenshot(type="jpeg", quality=92, animations="disabled")
                    canvas = cv2.imdecode(np.frombuffer(ui_jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    # Composite persistent top-right 3:4 rounded PiP video cleanly INSIDE the glowing border!
                    pip_img = crop_pip_34(fr_1200, cx_norm)
                    roi = canvas[PIP_Y:PIP_Y + PIP_H, PIP_X:PIP_X + PIP_W].astype(np.float32)
                    canvas[PIP_Y:PIP_Y + PIP_H, PIP_X:PIP_X + PIP_W] = np.clip(
                        pip_img.astype(np.float32) * pip_alpha + roi * (1.0 - pip_alpha), 0, 255
                    ).astype(np.uint8)
                    # Re-stroke crisp thin coral-red rounded border & tiny RAW CAM dot on top of PiP
                    pts_overlay = Image.new("RGBA", (PIP_W + 12, PIP_H + 12), (0, 0, 0, 0))
                    d = ImageDraw.Draw(pts_overlay)
                    d.rounded_rectangle([5, 5, PIP_W + 6, PIP_H + 6], radius=PIP_R + 1, outline=(224, 82, 82, 235), width=3)
                    arr = np.array(pts_overlay)
                    bgr = arr[:, :, [2, 1, 0]].astype(np.float32)
                    a = arr[:, :, 3:4].astype(np.float32) / 255.0
                    y0, x0 = PIP_Y - 6, PIP_X - 6
                    dst = canvas[y0:y0 + PIP_H + 12, x0:x0 + PIP_W + 12].astype(np.float32)
                    canvas[y0:y0 + PIP_H + 12, x0:x0 + PIP_W + 12] = np.clip(bgr * a + dst * (1.0 - a), 0, 255).astype(np.uint8)

                ff.stdin.write(canvas.tobytes())
                n_done += 1
            b.close()
    finally:
        cap.release()
        ff.stdin.close()
        ff.wait()
        srv.shutdown()
        srv.server_close()
        gc.collect()

    # Sample ALL 6 key story beats across Act 1 & Act 2!
    sheet = SHEETS / "06_dark_terminal_bento_sheet.jpg"
    make_contact_sheet(out_mp4, sheet, [1.2, 3.2, 5.2, 10.6, 17.8, 22.8])
    res = {
        "style": "dark_terminal_bento",
        "video": str(out_mp4),
        "sheet": str(sheet),
        "frames": n_done,
        "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "render_sec": round(time.time() - t0, 1),
    }
    print("DONE:", json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
