# Style Lab, Retention Color & Hidden-Cut Notes

Shared knowledge base for every chat working inside **`Creator Studio`** (`devjainofficial/creator-studio`). Captures what was tested, rejected, and locked in across Dec 28–30, 2026.

## 1. The 3 Original Signature Brand Directions Tested
All three were rendered side-by-side on the same real take (`clean_cut_1200.mp4`, `23.5s`) before selecting **`03_newsprint_marker`** as the new default:

| Style | Status | Palette (WCAG Verified) | Signature Mechanics | Best For |
|---|---|---|---|---|
| **`03_newsprint_marker`** | **DEFAULT** | `#F5F1E8` Paper · `#141413` Ink (`16.35:1`) · `#FFBE0B` Marker (`11.08:1` w/ Ink) · `#1D4ED8` Cobalt (`5.95:1`) · `#B53318` Stamp (`5.40:1`) | Daylight broadsheet, Playfair Display serif, L→R highlighter-marker swipe captions, tilted Polaroid clippings, crimson rubber stamps, tear-out ledger card | All-round default, cultural/news hooks, standing out in dark feeds |
| `Midnight Amber Dossier` *(lab prototype)* | Optional | `#0B1221` Navy · `#F4F5F7` Text (`17.15:1`) · `#FFB703` Amber (`10.71:1`) · `#22D3EE` Cyan (`10.35:1`) | 5-beat top story scrubber, SVG arrows, solid amber active-word pill (`11.08:1`) | Heavy dark-mode tech explainers / deep dossiers |
| `Signal Noir Editorial` *(lab prototype)* | Optional | `#0A0C10` Obsidian · `#FFFFFF` (`19.57:1`) · `#FF5C4D` Coral (`6.42:1`, pain) · `#38BDF8` Cyan (`9.14:1`, fix) | Viewfinder HUD, 2-frame whip flashes, waveform ribbon, underline progress captions, strikethrough counter slam | Fast contrarian audits / before-vs-after comparisons |

Legacy cloned styles kept active as alternates:
- `01_dark_terminal_bento` (`@techie007.dev` style — orbital depth hook + dark bento PiP)
- `02_cream_split_broll` (`@codewithnishant` style — 50/50 split cream + live repo scrolling)

---

## 2. Hard-Earned Editing Rules (Apply Automatically)

### A. Original-Reference-First (No Lazy Stock Fallbacks)
- Whenever the speaker references a specific viral reel, meme, quote, product launch, or event (e.g., *"ye wali reel"*, *"'26 mein toh duniya khatam hai!"*), **search and fetch the actual original clip (with clean audio for a cold-open hook!) or real live webpage capture first.**
- Never substitute generic Pexels stock hands/laughing footage when a real cultural/news reference exists.
- Always run a visual QA contact sheet (`fetch_broll.py contact-sheet` or custom strip) and inspect via `view_file` before rendering — reject broken images, stray unrelated titles, or cropped frames (e.g., `blog.google` had a broken hero icon and was replaced with Mashable India's Dec 30, 2026 article).
- Stamp a clean `SOURCE: <publisher / meme>` badge on external media.

### B. Verify Hinglish Audio Directly (Don't Trust Whisper Blindly)
- `faster-whisper` frequently mishears code-switched Hinglish (`"tech"` → `"tag"`, `"'26 mein"` → `"26 months"`).
- Always listen directly to `raw_16k.wav` / trimmed hook `.wav` to verify exact words and clean cut seams before locking captions or researching B-roll.

### C. High-Retention Color & Caption Psychology
- **Contrast floor:** WCAG 2.2 AA (`≥4.5:1` normal text, `≥3:1` large text/graphic marks). Always back text over moving video with an opaque/high-opacity scrim or paper plate.
- **60–30–10 asymmetry:** 60–70% neutral ground, 20–30% structural UI/ink, ~10% **single consistent signature accent** for instant 0.2s brand recall.
- **Traps to avoid:** neon green/lime overload (>10–20% fatigues eyes and clashes with skin tones); yellow text on light backgrounds (always invert: dark `#141413` ink *on* `#FFBE0B` highlighter!); pure vibrating red text on dark video.
- **Caption rhythm:** `≤32` chars/line, max `2` lines, mixed sentence case for fast word-shape scanning.

### D. Hidden-Teleprompter Playbook (Recording + Post)
**Shooting (zero-cost setup):**
- Place narrow teleprompter strip **`≤1–2 inches` below the camera lens** (horizontal eye sweep exposes reading far faster than a tiny vertical drop).
- Keep lines **`5–8 words` wide**, sit at least **arm's length** back with lens at eye level.
- Write short spoken chunks + glance away naturally every 5–7s on pauses (dead-frozen staring feels uncanny).

**Post-production (automated):**
- **YuNet smoothed eye-line tracking:** interpolates per-frame `(eye_x, eye_y)` to cancel real horizontal head drift (measured `80px` in take 1, `238px` in take 2!).
- **Alternating micro punch-zooms:** alternate `1.06× ↔ 1.18×` across cuts so cuts look intentional.
- **`120–140ms` pre-cut audio whooshes (J-cut bridge):** audio cue lands just before the picture cut so the brain bridges the edit seamlessly.
- **Visual cover over eye resets:** place meme freezes, flip calendars, stamps, or live proof cards over blinks/breaths.

---

## 3. Creator Input Convention (Zero-Friction Collaboration)
- **Automated without asking:** audio denoising, dead-air/retake cutting, direct Hinglish verification, original-reference-first search, YuNet eye-line tracking, WCAG contrast, safe zones, contact-sheet QA, Drive upload.
- **When a 1-line note from the creator helps:**
  1. Exact meme/clip/joke pictured (or link/clip upload if Instagram blocks headless fetch).
  2. Style override (otherwise defaults to `03_newsprint_marker`).
  3. Creative taste tweak on a draft (save repeated corrections into `raw-video-animator` / `brain.json`).

---

## 4. Anti-Slop Script Structure Reference (Striver `xr8VEV_Sk1E`, Dec 27, 2026)
Observed from YouTube's 53s transcript (`~148 words`, `~165–170 WPM`, zero jargon, beat shift every 4–9s):
1. `0:00–0:04` **Bold claim hook** (*"…and he guarantees it."*)
2. `0:04–0:10` **Plain-English authority anchor**
3. `0:10–0:20` **Concrete timeline + skeptic hedge** (*"Even if he is off by half…"*)
4. `0:20–0:28` **Question pivot + human math** (*"So why is he so sure?"* → relatable roles/cost)
5. `0:28–0:39` **Re-hook** (*"But here's the part most people miss."*)
6. `0:39–0:47` **Honest caveat / counterbalance**
7. `0:47–0:53` **History callback + open comment question**

*(Contrast with rejected `ep002` draft: avoid corporate jargon like `engineering pods`, `of NMV`, `internal productivity score`, stat dumps, and AI-slop clichés.)*

---

## 5. Mode B Reference Extraction & Verification Loop (`reanimate` MIT Toolkit)
Adapted from [`kunguma-vishnu/reanimate`](https://github.com/kunguma-vishnu/reanimate) (`probe.py`, `compare.py`) and [`NiazMorshed2007/reanimate`](https://github.com/NiazMorshed2007/reanimate) (`easing.ts`) under MIT License:
1. **`scripts/ref_probe.py`:** Dissects any reference `.mp4`/`.gif`/screen-recording (supports `--start`, `--end`, `--crop` to strip phone/IG chrome) into `meta.json`, `motion.json`, `motion.png`, `heatmap.png`, `sheet.jpg`, `palette.png` (with WCAG contrast vs white/black), `frames/`, and `analysis.md`.
2. **`scripts/ref_easing.py`:** Fits 25 named CSS/Material/GSAP cubic-bezier curves + spring overshoot across `track.json`, `gl-track.json`, JSON `--series`, or direct `--video --roi x:y:w:h` pixel tracking (`--metric delta|cx|cy|luma|area`).
3. **`scripts/ref_compare.py`:** Measures `MAD` + `SSIM` per frame between the reference and our Playwright/ffmpeg rebuild (`report.json`, `curve.png`, `sheet.jpg` reference|render|heatmap triptychs, `worst/`). Iterate until timing and layout lock cleanly (`sanity check: same-video SSIM = 1.0, MAD = 0.0`).

