# Master Style Reference Library (`raw-video-animator`)

This folder is the **single source of truth** for approved video editing styles and editing research.
Start with [`STYLE_LAB_NOTES.md`](STYLE_LAB_NOTES.md) for retention color psychology, the **Original-Reference-First** rule, Hinglish audio verification, and the hidden-teleprompter cut playbook.

## Active Approved References
| ID | Style | Source | Status |
|---|---|---|---|
| `03_newsprint_marker` | **Newsprint Marker Broadsheet** (`#F5F1E8` warm paper, Playfair Display serif, `#FFBE0B` left-to-right marker swipe captions, crimson rubber stamps, cold-open original clip hook, YuNet eye-line lock) | Original — Creator Studio | **DEFAULT / ACTIVE** |
| `01_dark_terminal_bento` | **Dark Terminal Bento / Orbital Hook** (2-act: orbital hook → obsidian dot-dust bento + glowing coral-red `3:4` PiP) | `@techie007.dev` — `https://www.instagram.com/reel/Dhe12G7hv_s/` | **ACTIVE** |
| `02_cream_split_broll` | **Cream Split-Screen + Real Internet B-Roll** (4 modes: 50/50 split, `#F2F0E6` cream counter/cards, full-screen B-roll, 16:9-in-9:16 blurred fill + UI mockups + real Pexels video) | `@codewithnishant` — `https://www.instagram.com/reel/DhUeccVgTyZ/` | **ACTIVE** |

## Folder Convention
```text
references/
├── registry.json
├── README.md
├── STYLE_LAB_NOTES.md
└── NN_<style_slug>/
    ├── REFERENCE_SPEC.md
    ├── reference_template.py
    ├── broll_sources.json   # optional (for styles using real internet B-roll)
    ├── sample_output.mp4    # local + Google Drive only (gitignored)
    └── contact_sheet.jpg
```

## Sync to Google Drive
```bash
python3 /home/antigravity/raw-video-studio/drive_sync.py sync-refs
```
