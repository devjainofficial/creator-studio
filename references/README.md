# Master Style Reference Library (`raw-video-animator`)

This folder is the **single source of truth** for approved video editing styles. All earlier experimental styles (`behind_head_fx`, `hyperframes_clean`, `vox_collage_aroll`, `cinematic_doc_hud`, and the 12 benchmark demos) have been removed.

## Active Approved References
| ID | Style | Source | Status |
|---|---|---|---|
| `01_dark_terminal_bento` | **Dark Terminal Bento / Orbital Hook** (2-act: orbital hook → obsidian dot-dust bento + glowing coral-red `3:4` PiP) | `@techie007.dev` — `https://www.instagram.com/reel/Dhe12G7hv_s/` | **DEFAULT / ACTIVE** |

## Folder Convention (for every new reference)
```text
references/
├── registry.json                      # Index of all approved references + active default
├── README.md                          # This guide
└── NN_<style_slug>/
    ├── REFERENCE_SPEC.md              # Extracted blueprint (structure, PiP, fonts, hex colors, cards, pacing, SFX)
    ├── reference_template.py          # Working Playwright + OpenCV + ffmpeg streaming renderer
    ├── sample_output.mp4              # Verified 1080x1920 30fps master
    └── contact_sheet.jpg              # 6-panel visual QA sheet
```

## How to Add a New Reference
1. Share any Instagram Reel / YouTube Short / TikTok URL (or video file) in chat and say **"add this reference"** (or **"use this style"**).
2. The agent inspects the video visually across multiple timestamps (via the browser subagent for web links, or frame extraction for uploaded files).
3. The agent extracts a complete `REFERENCE_SPEC.md`, builds a reusable `reference_template.py`, renders and visually QAs `sample_output.mp4` + `contact_sheet.jpg` inside `references/NN_<style_slug>/`.
4. The agent registers it in `registry.json` (optionally setting `default_reference` if requested) and mirrors the whole folder to Google Drive **`05_STYLE_REFERENCES`** via:
   ```bash
   python3 /home/antigravity/raw-video-studio/drive_sync.py sync-refs
   ```
