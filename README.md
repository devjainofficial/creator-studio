# Creator Studio OS (`devjainofficial/creator-studio`)

A zero-slop, Katran-inspired personal **AI Content OS** built on **Google Antigravity + Google Drive (media) + GitHub Pages (live 9-module dashboard & mobile teleprompter) + Local Python 6-Agent Engine + Official IG/YT APIs** — with zero extra SaaS fees (₹0 stack).

Live dashboard (static preview): **https://devjainofficial.github.io/creator-studio/**

## Run the Full-Stack Live Engine (Real MP4s, Voiceover, SQLite, Scheduler & IG Webhook)
```bash
pip install -r requirements.txt
# (Plus ffmpeg + Playwright Chromium via `bash setup.sh` or Docker)
bash run_studio.sh
# -> Open http://127.0.0.1:8000 (auto-switches UI to LIVE SERVER · SQLITE mode!)
```
- **Real Autonomous Batch (`⚡ Run Full Batch` / `POST /api/batch/run`):** Kestrel crawls live Hacker News + RSS AI feeds → Quill scripts Hinglish beats (zero-key factual engine, auto-upgrades to `gemini-helium` via `google-genai` when `GEMINI_API_KEY` is set) → Snip renders real `1080×1920` `30fps` `-14 LUFS` MP4 (`edge-tts` / `gTTS en-co.in` voiceover + royalty-free ambient music + word-highlighted captions + live article screenshot) → Chief runs `ffprobe`/`ebur128` QA + 6-panel contact sheet → Draft lands playable in **Needs You**.
- **Real Uploads & Clipping:** Upload raw talking-head MP4s (`/api/auto-edit/upload`) or long video URLs/files (`/api/clips/url`, `/api/clips/upload`) for silence cuts, `-14 LUFS` mastering & 9:16 vertical clips.
- **Real Meta Webhook (`/webhooks/instagram`):** Supports `GET` challenge verification (`META_VERIFY_TOKEN`) and `POST` HMAC-SHA256 (`META_APP_SECRET`) live keyword replies + DM logs in SQLite.
- **Cloud Run-Ready:** Includes [`Dockerfile`](Dockerfile) (`uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-8000}`).


## 6 Specialist Agents Working From One Shared Brain (`data/brain.json`)
| Agent | Module | What It Owns |
|---|---|---|
| **Kestrel** | `scripts/swipe.py` | Last-30-day niche radar, channel-median outlier scoring (`2×+`), source URL capture |
| **Quill** | `scripts/title.py` + `scripts/carousel.py` | Zero-slop Hinglish scripts, 3 hooks, 6-slide `4:5` carousels + PNG/ZIP packager |
| **Snip** | `scripts/auto_edit.py` + `scripts/clipper.py` + `scripts/fetch_broll.py` | Talking-head raw-take auto-edit, faceless live-news B-roll reels, podcast vertical clipping |
| **Chief** | `scripts/chief_qa.py` | Automated 8-rule QA gate (0s hook, banned AI-slop words, mute readability, source credits, hashtags, YT title length, valid reference) |
| **Pilot** | `scripts/pilot.py` | Draft approvals, rejection logging to Brain, **10-in-a-row IG Autopilot safety gate** (YouTube always manual) |
| **Ping** | `scripts/ping_dm.py` | Keyword Auto-DM & anti-spam rotated comment replies (Meta Graph API v21 dry-run ready) |

Unified hub CLI: `python3 scripts/studio.py {status|board|qa|sync|ask "..."}`

## Web Workspace Modules (`docs/` → GitHub Pages)
1. **Board** — 3-column Kanban (`Needs You` / `Making` / `Scheduled & Posted`), **Ask Studio** command bar, Mode/Stage filters, and Draft Review modal (Teleprompter + Chief QA + Approve/Reject + 1-Tap IG/YT Pack).
2. **Autopilot** — 10-approval streak meter, hard-locked Instagram Autopilot toggle (`MANUAL ONLY` for YouTube), global pause, recurring IST slots, and Approval History.
3. **Brain & Team** — Interactive 6-agent orbital diagram + editable Page Brain (`Learned`, `Rejects`, `Style`, `Hooks`, `Captions`, `Edits`, `QA Rules`).
4. **Carousels** — Live `4:5` preview (`cream_editorial` / `dark_terminal`), inline slide editor, new deck builder, and instant in-browser **1080×1350 PNG + caption.txt + credits.txt ZIP** export (`docs/zip.js`).
5. **Clipping & Edit** — 4-track auto-edit timeline planner + client-side `.srt`/`.vtt`/Whisper `.json` viral clip scorer.
6. **Performance** — Real 48h metrics logger + SVG views chart + Kestrel outlier radar + live YouTube Title/Thumb linter.
7. **Ping (DMs)** — Live comment trigger simulator, anti-spam reply variants, and dry-run Meta API payload preview.
8. **References** — Style reference library (`06_warm_film_lab` **DEFAULT**, `03_newsprint_marker`, `05_daylight_cove`, `04_studio_cutout_motion`, `01_dark_terminal_bento`, `02_cream_split_broll`) + [`STYLE_LAB_NOTES.md`](references/STYLE_LAB_NOTES.md) & [`MOTION_CODEX.md`](references/06_warm_film_lab/MOTION_CODEX.md) (10-book synthesis, 12 measured eases, 5-layer cinema sound, original-reference-first rule).
9. **Setup & Sync** — Option A (1-tap copy), Option B (IG/YT API scripts), bootstrap command, and 1-click JSON / ZIP export for local browser edits.

> **Persistence note:** GitHub Pages is static. Browser edits (approvals, Brain lessons, carousel edits, Ping triggers, 48h metrics) save instantly to `localStorage` with an **Export JSON Bundle** banner whenever you want to commit them back to `data/`.

## Quick Commands
```bash
# Bootstrap on a fresh Linux VM / laptop
git clone https://github.com/devjainofficial/creator-studio.git
cd creator-studio
bash setup.sh

# Unified 6-agent CLI
python3 scripts/studio.py status
python3 scripts/studio.py qa --write --sync
python3 scripts/studio.py ask "check autopilot status"
python3 scripts/studio.py ask "comment Bhai SETUP bhejo"

# Individual modules
python3 scripts/carousel.py render cr001 --theme cream_editorial --out exports/cr001
python3 scripts/clipper.py podcast.srt --top 3 --save-queue --sync
python3 scripts/auto_edit.py plan ep003 --mode faceless
python3 scripts/pilot.py status
python3 scripts/ping_dm.py test "Bhai MEESHO link bhejo"
```

## Existing Core Workflows (Preserved 100%)
- **Talking-Head Raw Take Flow:** Pick a `SCRIPTED` episode on the Board → open Mobile Teleprompter → shoot one messy phone take → drop into Drive `01_RAW_INBOX` → edit via `raw-video-animator` → approve & publish.
- **Mode B Reference Extractor Tools (MIT, Zero API Cost):** `scripts/ref_probe.py`, `scripts/ref_compare.py`, `scripts/ref_easing.py` — frame-by-frame probe, easing curve fitter, and MAD/SSIM comparison loop (see [`references/README.md`](references/README.md) & [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).
- **YouTube Strategy Tools (MIT, Zero API Cost):** `scripts/swipe.py`, `scripts/title.py`, `scripts/retention.py`, `scripts/chapters.py` (see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).
- **Option B Publishing APIs:** `scripts/publish_youtube.py` (defaults safely to `private`) and `scripts/publish_instagram.py` (requires IG Creator/Business + FB Page + public HTTPS `--video-url`).

## Repository Safety Note
This repo is **public** to serve GitHub Pages for free. **Never commit:**
- Raw or private videos (`*.mp4`, `*.mov`) — store privately in Google Drive (`Antigravity Video Studio`)
- API secrets, OAuth tokens, `.env`, or `client_secret*.json` (copy `templates/.env.example` → `.env` locally only).
