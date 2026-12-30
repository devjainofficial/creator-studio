"""Snip Real Media Engine (`server/media_engine.py`).

Produces REAL playable 1080x1920 30fps MP4 Reels/Shorts, 1080x1350 PNG Carousels,
talking-head silence-cut auto-edits, and vertical podcast clips at $0 API cost:
  - Voiceover: `edge-tts` Indian neural voice (`en-IN-PrabhatNeural` / `hi-IN-MadhurNeural`)
               with word-level timings for karaoke captions (clean fallback if offline).
  - Music bed: Pure `ffmpeg` copyright-free ambient pad ducked under voice (-14 LUFS master).
  - Proof media: Real Playwright webpage capture of the episode's source URL (`Source:` badge).
  - Compositing: Playwright Chromium HTML/CSS motion graphics streamed into `ffmpeg stdin`.
"""
from __future__ import annotations

import asyncio
import base64
import html
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import carousel as carousel_script  # noqa: E402
import clipper as clipper_script  # noqa: E402

MEDIA_DIR = ROOT / "media"
CHROME_BIN = Path("/usr/bin/google-chrome")


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out) if out else 0.0


def _launch_chrome_kwargs() -> dict[str, Any]:
    kw: dict[str, Any] = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if CHROME_BIN.exists():
        kw["executable_path"] = str(CHROME_BIN)
    return kw


async def _edge_tts_synth(text: str, out_mp3: Path, voice: str, rate: str) -> list[dict[str, Any]]:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary="WordBoundary")
    words: list[dict[str, Any]] = []
    with out_mp3.open("wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = float(chunk["offset"]) / 10_000_000.0
                dur = float(chunk.get("duration", 2_000_000)) / 10_000_000.0
                words.append({"word": chunk["text"], "start": round(start, 3), "end": round(start + dur, 3)})
    return words


def synthesize_voiceover(
    beats: list[dict[str, Any]],
    work_dir: Path,
    voice: str = "en-IN-PrabhatNeural",
    rate: str = "+4%",
) -> tuple[Path, list[dict[str, Any]], list[dict[str, Any]], str]:
    """Generate per-beat neural voiceover audio + exact word timings & concat master WAV."""
    work_dir.mkdir(parents=True, exist_ok=True)
    beat_timings: list[dict[str, Any]] = []
    word_timings: list[dict[str, Any]] = []
    beat_files: list[Path] = []
    engine_used = f"edge-tts ({voice})"
    cursor = 0.0

    for idx, beat in enumerate(beats):
        line = (beat.get("line") or "").strip()
        if not line:
            continue
        mp3_path = work_dir / f"beat_{idx:02d}.mp3"
        try:
            words = asyncio.run(_edge_tts_synth(line, mp3_path, voice=voice, rate=rate))
            if not mp3_path.exists() or mp3_path.stat().st_size < 400:
                raise RuntimeError("Empty audio output from edge-tts")
            dur = _probe_duration(mp3_path)
            if not words:
                tokens = line.split()
                step = dur / max(1, len(tokens))
                words = [{"word": t, "start": round(i * step, 3), "end": round((i + 1) * step, 3)} for i, t in enumerate(tokens)]
        except Exception:
            try:
                from gtts import gTTS

                gTTS(text=line, lang="en", tld="co.in", slow=False).save(str(mp3_path))
                if not mp3_path.exists() or mp3_path.stat().st_size < 400:
                    raise RuntimeError("Empty gTTS output")
                engine_used = "gtts (en-co.in free fallback)"
                dur = _probe_duration(mp3_path)
                tokens = line.split()
                step = dur / max(1, len(tokens))
                words = [{"word": t, "start": round(i * step, 3), "end": round((i + 1) * step, 3)} for i, t in enumerate(tokens)]
            except Exception:
                engine_used = "timed-silent-fallback (tts unreachable)"
                tokens = line.split()
                dur = max(2.8, len(tokens) * 0.42)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                        "-i", "anullsrc=r=48000:cl=mono", "-t", f"{dur:.3f}",
                        "-c:a", "libmp3lame", "-q:a", "4", str(mp3_path),
                    ],
                    check=True,
                )
                step = dur / max(1, len(tokens))
                words = [{"word": t, "start": round(i * step, 3), "end": round((i + 1) * step, 3)} for i, t in enumerate(tokens)]

        # Small 0.14s breath pad between beats
        padded_wav = work_dir / f"beat_{idx:02d}.wav"
        pad = 0.14 if idx < len(beats) - 1 else 0.45
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(mp3_path),
                "-af", f"apad=pad_dur={pad:.2f}",
                "-ar", "48000", "-ac", "1", str(padded_wav),
            ],
            check=True,
        )
        full_dur = _probe_duration(padded_wav)
        beat_files.append(padded_wav)
        beat_timings.append({
            "index": idx,
            "start": round(cursor, 3),
            "end": round(cursor + full_dur, 3),
            "line": line,
            "cue": beat.get("cue", ""),
            "t_label": beat.get("t", ""),
        })
        for w in words:
            word_timings.append({
                "word": w["word"],
                "start": round(cursor + w["start"], 3),
                "end": round(cursor + min(full_dur, w["end"]), 3),
                "beat": idx,
            })
        cursor += full_dur

    concat_list = work_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in beat_files), encoding="utf-8")
    voice_wav = work_dir / "voice_master.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(voice_wav)],
        check=True,
    )
    return voice_wav, beat_timings, word_timings, engine_used


def generate_ambient_music(duration_sec: float, out_wav: Path) -> Path:
    """Create a warm, subtle copyright-free ambient chord pad via pure ffmpeg."""
    d = max(1.0, duration_sec + 0.5)
    fade_out_start = max(0.0, d - 1.2)
    expr = (
        "0.08*sin(2*PI*130.81*t)"
        "+0.06*sin(2*PI*196.00*t)"
        "+0.05*sin(2*PI*246.94*t)"
        "+0.03*sin(2*PI*293.66*t)*(0.5+0.5*sin(2*PI*0.18*t))"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
            "-i", f"aevalsrc={expr}:s=48000:d={d:.2f}",
            "-af", f"lowpass=f=720,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.2f}:d=1.2",
            "-ar", "48000", "-ac", "1", str(out_wav),
        ],
        check=True,
    )
    return out_wav


def capture_source_png(url: str, out_png: Path) -> bool:
    if not url or not url.startswith(("http://", "https://")):
        return False
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch(**_launch_chrome_kwargs())
            ctx = b.new_context(viewport={"width": 960, "height": 580}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto(url, wait_until="domcontentloaded", timeout=18000)
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(out_png), type="png")
            b.close()
        return out_png.exists() and out_png.stat().st_size > 2000
    except Exception:
        return False


def _reel_stage_html(ep: dict[str, Any], theme: str, source_img_b64: str | None) -> str:
    dark = theme == "01_dark_terminal_bento"
    pal = (
        {
            "bg": "#08090e",
            "card": "#131622",
            "border": "#2a3148",
            "text": "#f4f6fc",
            "muted": "#9aa6c2",
            "accent": "#4b74ff",
            "accent2": "#39c983",
            "pill_bg": "rgba(75,116,255,0.18)",
            "pill_txt": "#8db0ff",
        }
        if dark
        else {
            "bg": "#f2f0e6",
            "card": "#ffffff",
            "border": "#ddd7c4",
            "text": "#171717",
            "muted": "#5d584b",
            "accent": "#d96b43",
            "accent2": "#1d7a5a",
            "pill_bg": "rgba(217,107,67,0.14)",
            "pill_txt": "#b84e28",
        }
    )
    pillar = html.escape((ep.get("pillar") or "TECH UPDATE").upper())
    title = html.escape(ep.get("title") or "")
    src_label = ""
    if ep.get("sources"):
        s0 = ep["sources"][0]
        raw_src = f"Source: {s0.get('publisher', '').split('(')[0].strip()} ({s0.get('date', '')})"
        src_label = html.escape(raw_src[:58])
    img_block = (
        f'<div class="shot"><img src="data:image/png;base64,{source_img_b64}" alt="">'
        f'<div class="src-badge">{src_label}</div></div>'
        if source_img_b64
        else f'<div class="hero-card"><div class="eyebrow">{pillar}</div><div class="hero-title">{title}</div></div>'
    )
    cta_kw = (ep.get("cta_keyword") or "").strip().upper()
    if not cta_kw:
        haystack = " ".join([
            (ep.get("instagram") or {}).get("caption", ""),
            " ".join(b.get("line", "") for b in (ep.get("script") or [])),
        ])
        mk = re.search(r'\bcomment\s+["\']?([A-Za-z0-9]{3,14})', haystack, re.I)
        cta_kw = mk.group(1).upper() if mk else "SETUP"
    cta_kw = html.escape(cta_kw)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: {pal['bg']}; color: {pal['text']};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
    position: relative;
  }}
  .top-prog {{ position: absolute; top: 0; left: 0; height: 10px; background: {pal['accent']}; width: 0%; }}
  .wrap {{
    height: 100%; padding: 132px 72px 240px;
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .header {{ display: flex; justify-content: space-between; align-items: center; gap: 18px; }}
  .pill {{
    background: {pal['pill_bg']}; color: {pal['pill_txt']};
    border: 2px solid {pal['accent']}; border-radius: 999px;
    padding: 12px 26px; font-family: ui-monospace, monospace;
    font-size: 26px; font-weight: 800; letter-spacing: 0.1em;
  }}
  .beat-badge {{
    font-family: ui-monospace, monospace; font-size: 26px; font-weight: 700; color: {pal['muted']};
    border: 2px solid {pal['border']}; border-radius: 999px; padding: 10px 22px;
  }}
  .visual-slot {{
    width: 100%; height: 610px; display: flex; align-items: center; justify-content: center;
    margin: 28px 0;
  }}
  .shot {{
    width: 936px; height: 570px; border-radius: 28px; overflow: hidden;
    border: 3px solid {pal['border']}; position: relative;
    background: {pal['card']};
    box-shadow: 0 28px 60px rgba(0,0,0,0.22);
    transform: rotate(-1.2deg);
  }}
  .shot img {{ width: 100%; height: 100%; object-fit: cover; object-position: top center; }}
  .src-badge {{
    position: absolute; left: 20px; bottom: 20px;
    background: rgba(10,12,18,0.86); color: #f8fafc;
    font-family: ui-monospace, monospace; font-size: 21px; font-weight: 700;
    padding: 10px 18px; border-radius: 12px;
  }}
  .hero-card {{
    width: 100%; min-height: 460px; border-radius: 32px;
    background: {pal['card']}; border: 3px solid {pal['border']};
    padding: 58px 54px; display: flex; flex-direction: column; justify-content: center; gap: 26px;
  }}
  .eyebrow {{
    font-family: ui-monospace, monospace; font-size: 25px; font-weight: 800;
    color: {pal['accent']}; letter-spacing: 0.14em;
  }}
  .hero-title {{ font-size: 64px; font-weight: 800; line-height: 1.08; letter-spacing: -0.03em; }}
  .cue-bar {{
    background: {pal['card']}; border: 2px solid {pal['border']};
    border-radius: 20px; padding: 20px 28px;
    font-family: ui-monospace, monospace; font-size: 25px; color: {pal['muted']};
    display: flex; align-items: center; gap: 16px;
  }}
  .dot {{ width: 16px; height: 16px; border-radius: 999px; background: {pal['accent']}; flex: none; }}
  .caption-zone {{
    min-height: 290px; display: flex; flex-wrap: wrap; align-content: center;
    justify-content: center; gap: 12px 16px; padding: 26px 20px;
    background: {pal['card']}; border: 3px solid {pal['border']}; border-radius: 30px;
  }}
  .w {{
    font-size: 56px; font-weight: 800; line-height: 1.15; letter-spacing: -0.02em;
    color: {pal['muted']}; padding: 4px 10px; border-radius: 12px;
  }}
  .w.past {{ color: {pal['text']}; }}
  .w.active {{
    background: {pal['accent']}; color: #ffffff;
    transform: scale(1.06);
  }}
  .footer-cta {{
    display: flex; justify-content: space-between; align-items: center; gap: 18px;
    padding: 0 8px; font-family: ui-monospace, monospace; font-size: 22px; color: {pal['muted']};
  }}
  .cta-pill {{
    background: {pal['accent2']}; color: #ffffff; font-weight: 800;
    padding: 12px 26px; border-radius: 999px; font-size: 23px; white-space: nowrap; flex: none;
  }}
  .big-num {{
    position: absolute; top: 310px; right: 92px;
    font-size: 132px; font-weight: 900; color: {pal['accent']};
    letter-spacing: -0.04em; opacity: 0.92; display: none;
  }}
</style>
</head>
<body>
  <div class="top-prog" id="prog"></div>
  <div class="wrap">
    <div class="header">
      <div class="pill">{pillar}</div>
      <div class="beat-badge" id="beatBadge">01 / 05</div>
    </div>

    <div class="visual-slot" id="visualSlot">
      {img_block}
    </div>

    <div class="cue-bar">
      <span class="dot"></span>
      <span id="cueText">LIVE BREAKDOWN</span>
    </div>

    <div class="caption-zone" id="capZone"></div>

    <div class="footer-cta">
      <span>{src_label or 'CREATOR STUDIO OS'}</span>
      <span class="cta-pill" id="ctaPill">COMMENT "{cta_kw}"</span>
    </div>
  </div>
  <script>
    window.renderState = function(st) {{
      document.getElementById('prog').style.width = (st.progress * 100).toFixed(2) + '%';
      document.getElementById('beatBadge').textContent = st.beatLabel;
      document.getElementById('cueText').textContent = st.cueText;
      const cz = document.getElementById('capZone');
      cz.innerHTML = st.words.map((w, i) => {{
        let cls = 'w';
        if (i === st.activeIdx) cls += ' active';
        else if (i < st.activeIdx) cls += ' past';
        return '<span class="' + cls + '">' + w + '</span>';
      }}).join('');
      const slot = document.getElementById('visualSlot');
      if (st.showHeroCard && st.headline) {{
        slot.innerHTML = '<div class="hero-card"><div class="eyebrow">' + st.pillar + '</div><div class="hero-title">' + st.headline + '</div></div>';
      }} else if (st.imgB64) {{
        slot.innerHTML = '<div class="shot"><img src="data:image/png;base64,' + st.imgB64 + '" alt=""><div class="src-badge">' + st.srcLabel + '</div></div>';
      }}
    }};
  </script>
</body>
</html>"""


def render_faceless_reel(
    ep: dict[str, Any],
    voice: str = "en-IN-PrabhatNeural",
    on_progress: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """End-to-end render of a playable 1080x1920 30fps MP4 Reel with voiceover, music & word captions."""
    ep_id = ep["id"]
    out_dir = MEDIA_DIR / "reels" / ep_id
    work_dir = out_dir / "_work"
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{ep_id}_master.mp4"

    def prog(pct: int, msg: str) -> None:
        if on_progress:
            on_progress(pct, msg)

    beats = ep.get("script") or [{"t": "00:00–00:06", "line": ep.get("title", "Update"), "cue": "Headline"}]
    prog(12, f"Synthesizing Hinglish voiceover ({voice})...")
    voice_wav, beat_timings, word_timings, tts_engine = synthesize_voiceover(beats, work_dir, voice=voice)
    total_dur = max(2.0, _probe_duration(voice_wav))

    prog(28, "Generating royalty-free ambient music bed & mixing...")
    music_wav = generate_ambient_music(total_dur, work_dir / "music_bed.wav")
    mixed_wav = work_dir / "audio_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(voice_wav), "-i", str(music_wav),
            "-filter_complex",
            "[0:a]volume=1.0[v];[1:a]volume=0.22[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
            "-map", "[a]", "-ar", "48000", "-ac", "2", str(mixed_wav),
        ],
        check=True,
    )

    # Try capturing live webpage screenshot of source URL
    src_b64 = None
    src_url = (ep.get("sources") or [{}])[0].get("url", "")
    if src_url:
        prog(40, f"Capturing live proof screenshot from {src_url[:48]}...")
        shot_png = work_dir / "source_shot.png"
        if capture_source_png(src_url, shot_png):
            src_b64 = base64.b64encode(shot_png.read_bytes()).decode("ascii")

    # Render frames at 10fps unique (silky for card/word-highlight motion) -> 30fps CFR H.264 output
    render_fps = 10
    n_frames = max(1, int(math.ceil(total_dur * render_fps)))
    theme = ep.get("reference") or "02_cream_split_broll"
    stage_html = _reel_stage_html(ep, theme, src_b64)
    src_label = ""
    if ep.get("sources"):
        s0 = ep["sources"][0]
        src_label = f"Source: {s0.get('publisher', '')} ({s0.get('date', '')})"

    prog(48, f"Rendering {n_frames} motion-graphics frames -> 1080x1920 30fps MP4...")
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(render_fps), "-i", "-",
            "-i", str(mixed_wav),
            "-vf", "fps=30,format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart", str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            b = p.chromium.launch(**_launch_chrome_kwargs())
            pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            pg.set_content(stage_html, wait_until="load")

            last_pct = 48
            for fi in range(n_frames):
                t = fi / render_fps
                # Find active beat
                cur_beat = beat_timings[-1]
                for bt in beat_timings:
                    if bt["start"] <= t < bt["end"]:
                        cur_beat = bt
                        break
                b_idx = cur_beat["index"]
                b_words = [w for w in word_timings if w["beat"] == b_idx]
                active_i = -1
                for wi, bw in enumerate(b_words):
                    if bw["start"] <= t <= bw["end"] + 0.08:
                        active_i = wi
                        break
                    if t > bw["end"]:
                        active_i = wi

                # Chunk long beats into clean ~7-word subtitle windows so text stays bold & readable
                chunk_size = 7
                if active_i < 0:
                    w_start = 0
                else:
                    w_start = (active_i // chunk_size) * chunk_size
                vis_words = [html.escape(w["word"]) for w in b_words[w_start : w_start + chunk_size]]
                rel_active = active_i - w_start if active_i >= 0 else -1

                show_hero = (b_idx == 0 or b_idx >= len(beat_timings) - 1 or not src_b64)
                st_payload = {
                    "progress": t / total_dur,
                    "beatLabel": f"{b_idx + 1:02d} / {len(beat_timings):02d}",
                    "cueText": (cur_beat.get("cue") or "")[:64],
                    "words": vis_words,
                    "activeIdx": rel_active,
                    "showHeroCard": show_hero,
                    "headline": ep.get("title") if b_idx == 0 else cur_beat.get("line", ""),
                    "pillar": (ep.get("pillar") or "TECH UPDATE").upper(),
                    "imgB64": src_b64 or "",
                    "srcLabel": src_label,
                }
                pg.evaluate("st => window.renderState(st)", st_payload)
                jpg = pg.screenshot(type="jpeg", quality=84)
                assert ff.stdin is not None
                ff.stdin.write(jpg)

                pct = 48 + int((fi / n_frames) * 42)
                if pct >= last_pct + 10:
                    last_pct = pct
                    prog(pct, f"Rendering frame {fi + 1}/{n_frames}...")

            b.close()
    finally:
        if ff.stdin:
            ff.stdin.close()
        rc = ff.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg exited with status {rc}")

    # Save real word-level SRT alongside MP4
    srt_path = out_dir / f"{ep_id}.srt"
    _write_srt(beat_timings, srt_path)

    return {
        "video_path": str(out_mp4),
        "media_url": f"/media/reels/{ep_id}/{out_mp4.name}",
        "srt_url": f"/media/reels/{ep_id}/{srt_path.name}",
        "duration_sec": round(_probe_duration(out_mp4), 2),
        "size_kb": round(out_mp4.stat().st_size / 1024, 1),
        "tts_engine": tts_engine,
        "source_screenshot_captured": bool(src_b64),
    }


def _fmt_srt_ts(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _write_srt(beat_timings: list[dict[str, Any]], out_srt: Path) -> None:
    lines = []
    for i, bt in enumerate(beat_timings, 1):
        lines.append(f"{i}\n{_fmt_srt_ts(bt['start'])} --> {_fmt_srt_ts(bt['end'])}\n{bt['line']}\n")
    out_srt.write_text("\n".join(lines), encoding="utf-8")


def auto_edit_talking_head(
    input_path: Path,
    ep_id: str,
    title_overlay: str = "",
    noise_db: int = -35,
    min_silence_dur: float = 0.35,
) -> dict[str, Any]:
    """Real talking-head auto-editor: silence cut + 9:16 30fps conform + -14 LUFS loudness."""
    out_dir = MEDIA_DIR / "auto_edits" / ep_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{ep_id}_auto_edited.mp4"
    orig_dur = _probe_duration(input_path)

    vf_parts = [
        "fps=30",
        "scale=1080:1920:force_original_aspect_ratio=increase",
        "crop=1080:1920",
    ]
    if title_overlay.strip():
        safe = title_overlay.strip().replace("'", "").replace(":", " - ")[:46]
        font_file = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if Path(font_file).exists():
            vf_parts.append(
                f"drawbox=x=60:y=110:w=960:h=96:color=black@0.65:t=fill,"
                f"drawtext=fontfile={font_file}:text='{safe}':fontcolor=white:fontsize=38:"
                f"x=(w-text_w)/2:y=140"
            )
    vf_parts.append("format=yuv420p")

    # Detect if input actually has an audio stream before applying silenceremove
    has_audio = bool(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(input_path)],
            text=True,
        ).strip()
    )
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(input_path), "-vf", ",".join(vf_parts)]
    if has_audio:
        cmd += [
            "-af",
            f"silenceremove=start_periods=1:start_threshold={noise_db}dB:"
            f"stop_periods=-1:stop_duration={min_silence_dur}:stop_threshold={noise_db}dB,"
            f"loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        ]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "21", "-movflags", "+faststart", str(out_mp4)]
    subprocess.run(cmd, check=True)
    new_dur = _probe_duration(out_mp4)
    return {
        "video_path": str(out_mp4),
        "media_url": f"/media/auto_edits/{ep_id}/{out_mp4.name}",
        "original_duration_sec": round(orig_dur, 2),
        "final_duration_sec": round(new_dur, 2),
        "removed_sec": round(max(0.0, orig_dur - new_dur), 2),
        "size_kb": round(out_mp4.stat().st_size / 1024, 1),
    }


def download_url_video(url: str, out_dir: Path) -> Path:
    import yt_dlp

    out_dir.mkdir(parents=True, exist_ok=True)
    out_tpl = str(out_dir / "source.%(ext)s")
    opts = {
        "outtmpl": out_tpl,
        "format": "best[height<=720][ext=mp4]/best[height<=720]/best",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        fp = Path(ydl.prepare_filename(info))
    return fp


def clip_long_video(
    source_path: Path,
    job_id: str,
    transcript_text: str | None = None,
    max_clips: int = 2,
) -> list[dict[str, Any]]:
    """Cut REAL vertical 9:16 MP4 clips from a long video using transcript scoring or smart windows."""
    out_dir = MEDIA_DIR / "clips" / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    total_dur = _probe_duration(source_path)

    selected: list[dict[str, Any]] = []
    if transcript_text and transcript_text.strip():
        t_file = out_dir / "input.srt"
        if transcript_text.strip().startswith(("{", "[")):
            t_file = out_dir / "input.json"
        t_file.write_text(transcript_text, encoding="utf-8")
        from transcript_io import load_cues

        cues = load_cues(t_file)
        if cues:
            selected = clipper_script.find_clips(cues, min_dur=min(15.0, max(5.0, total_dur * 0.4)), max_dur=58.0, top_n=max_clips)

    if not selected:
        # Clean automatic segmentation fallback when no transcript supplied
        seg_len = min(35.0, max(5.0, total_dur))
        start = 0.0
        idx = 0
        while start + 4.0 < total_dur and idx < max_clips:
            end = min(total_dur, start + seg_len)
            selected.append({
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": round(end - start, 2),
                "range_label": f"{clipper_script.fmt_ts(start)}–{clipper_script.fmt_ts(end)}",
                "score": 70.0,
                "reasons": ["auto-windowed segment (no transcript supplied)"],
                "hook_preview": f"Segment {idx + 1} from {source_path.name}",
            })
            start += seg_len
            idx += 1

    has_audio = bool(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(source_path)],
            text=True,
        ).strip()
    )

    rendered = []
    font_file = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    for idx, c in enumerate(selected, 1):
        out_mp4 = out_dir / f"clip_{idx:02d}.mp4"
        caption_txt = re.sub(r"[^A-Za-z0-9 ₹%.,!?-]", " ", (c.get("hook_preview") or "")[:44]).strip()
        vf = "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
        if caption_txt and Path(font_file).exists():
            vf += (
                f",drawbox=x=60:y=1420:w=960:h=150:color=black@0.7:t=fill"
                f",drawtext=fontfile={font_file}:text='{caption_txt}':fontcolor=white:fontsize=34:"
                f"x=(w-text_w)/2:y=1476"
            )
        vf += ",format=yuv420p"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{c['start']:.2f}", "-t", f"{c['duration']:.2f}",
            "-i", str(source_path), "-vf", vf,
        ]
        if has_audio:
            cmd += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        else:
            cmd += ["-an"]
        cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "22", "-movflags", "+faststart", str(out_mp4)]
        subprocess.run(cmd, check=True)
        rendered.append({
            "id": f"{job_id}_c{idx}",
            "source": source_path.name,
            "status": "READY",
            **{k: v for k, v in c.items() if k != "transcript"},
            "media_url": f"/media/clips/{job_id}/{out_mp4.name}",
            "size_kb": round(out_mp4.stat().st_size / 1024, 1),
        })
    return rendered


def render_carousel_to_media(deck: dict[str, Any], theme_override: str | None = None) -> dict[str, Any]:
    """Render 1080x1350 PNG slides + caption/credits ZIP straight into /media/carousels/<id>/."""
    cid = deck["id"]
    theme = theme_override or deck.get("theme", "cream_editorial")
    out_dir = MEDIA_DIR / "carousels" / cid
    out_dir.mkdir(parents=True, exist_ok=True)
    slides = deck.get("slides", [])
    png_paths: list[Path] = []
    png_urls: list[str] = []

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(**_launch_chrome_kwargs())
        pg = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        for sl in slides:
            doc = carousel_script.build_slide_html(deck, sl, theme, len(slides))
            pg.set_content(doc, wait_until="load")
            png_path = out_dir / f"slide_{int(sl['index']):02d}.png"
            pg.screenshot(path=str(png_path), type="png")
            png_paths.append(png_path)
            png_urls.append(f"/media/carousels/{cid}/{png_path.name}")
        b.close()

    cap_path = out_dir / "caption.txt"
    cap_path.write_text((deck.get("caption", "") + "\n\n" + " ".join(deck.get("hashtags", []))).strip() + "\n", encoding="utf-8")
    cred_path = out_dir / "credits.txt"
    cred_path.write_text((deck.get("source_credit", "") or "Original content") + "\n", encoding="utf-8")

    zip_path = out_dir / f"{cid}_{theme}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in [*png_paths, cap_path, cred_path]:
            zf.write(f, arcname=f.name)

    return {
        "carousel_id": cid,
        "theme": theme,
        "slide_urls": png_urls,
        "zip_url": f"/media/carousels/{cid}/{zip_path.name}",
        "size_kb": round(zip_path.stat().st_size / 1024, 1),
    }
