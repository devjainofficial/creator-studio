# Creator Studio — End-to-End Hinglish Short-Form Pipeline

Live Studio Tracker (GitHub Pages): **https://devjainofficial.github.io/creator-studio/**

A zero-slop, modular creator pipeline designed for **Google Antigravity + Google Drive (media & private state) + GitHub Pages (live tracker & mobile teleprompter) + Official IG/YT Publishing APIs**.

## 7-Stage Pipeline
1. **Topic Radar** — Last-30-days tech/AI trend scan (Reddit, X, YT, HN) + deduplication against `data/pipeline.json`.
2. **Viral Hinglish Script (Zero AI Slop)** — 2-layer hook (`0–2s` stop-scroll + `2–5s` retention lock), crunchy open loops every `4–7s`, dual-column spoken + visual cue table, filtered through `prompts/voice_profile.md` & `prompts/script_rubric.md`.
3. **Mobile Teleprompter** — Tap any `SCRIPTED` card on the live Pages dashboard → full-screen large-font teleprompter → record one messy raw take on your phone → drop into Google Drive `01_RAW_INBOX`.
4. **Reference-Matched Auto-Edit** — Audio-first RMS/Whisper cut (removes dead air + false starts), picks best reference from `references/registry.json` (`01_dark_terminal_bento` default), streams `1080×1920` `30fps` `48kHz AAC` (`-14 LUFS`) with IG/YT safe-zone discipline.
5. **Cover & Packaging** — Exports `1080×1920` cover frame (checked for `4:5` Instagram grid crop), IG viral caption (saves/DM trigger), YT Shorts SEO title/description/tags & pinned debate comment.
6. **QC & Publish (Option A + Option B)**
   - **Option A (Instant, ₹0):** 1-tap Copy IG/YT packaging directly from the live dashboard + Drive `02_EDITED_EXPORTS` MP4.
   - **Option B (Direct APIs):** `scripts/publish_youtube.py` (YouTube Data API v3 resumable upload, defaults to `private`) + `scripts/publish_instagram.py` (Meta Instagram Graph API 2-step Reels publisher).
7. **48h Analytics Feedback Loop** — Log `3s hold %`, `avg % viewed`, `saves`, and `shares` into `data/analytics_log.json` to steer next week's hooks & topics.

## YouTube Strategy & Diagnostics CLI Tools (MIT, Zero API Cost)
Ported and Hinglish-adapted from `Jakeschincariol/youtube-agent-skill` (see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)):
- **`scripts/swipe.py`** — Ranks competitor videos by multiple over each channel's own median (`--min 2.0`), reading normalized JSON arrays or raw `yt-dlp --flat-playlist -J` dumps and classifying titles against `prompts/hooks.json`.
- **`scripts/title.py`** — Lints title + thumbnail overlay as one pairing (desktop 60 / mobile 40 char truncation, duplicate words, vague EN/Hinglish hype terms, `₹`/`$`/`Cr`/`L` numbers).
- **`scripts/retention.py`** — Parses YouTube Studio `retention.csv` (+ optional `--transcript` / `--duration`) into Hook Leak, Cliffs (exact timestamps + spoken lines), and Slide rate.
- **`scripts/chapters.py`** — Drafts timestamped chapters from `.srt`/`.vtt`/Whisper `.json` with Hinglish stopwords and enforces YouTube's rules (`0:00` start, `3+` entries, `>=10s` each).

## Repository Safety Note
This repo is **public** to serve GitHub Pages for free. **Never commit:**
- Raw or private videos (`*.mp4`, `*.mov`) — store privately in Google Drive (`Antigravity Video Studio`)
- API secrets, OAuth tokens, `.env`, or `client_secret*.json`

## Quick Bootstrap (Fresh Linux VM / Antigravity Chat)
```bash
git clone https://github.com/devjainofficial/creator-studio.git
cd creator-studio
bash setup.sh
```

## Option B Publishing Credentials (Never paste in chat!)
Copy `templates/.env.example` → `.env` locally (or store via Antigravity credential cards / GitHub Secrets):
- **YouTube Shorts (`publish_youtube.py`):** `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` (from Google Cloud Console → YouTube Data API v3). Defaults to `privacyStatus=private` for safe review before going public.
- **Instagram Reels (`publish_instagram.py`):** `IG_USER_ID`, `IG_ACCESS_TOKEN` (Instagram **Creator/Business** account linked to a Facebook Page via Meta Developer App, `instagram_content_publish` permission) + a **public HTTPS video URL** (`--video-url`, e.g., Cloudflare R2 / GCS signed URL).
