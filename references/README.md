# Master Style Reference Library (`raw-video-animator`)

This folder is the **single source of truth** for approved video editing styles and editing research.
Start with [`STYLE_LAB_NOTES.md`](STYLE_LAB_NOTES.md) for retention color psychology, the **Original-Reference-First** rule, Hinglish audio verification, and the hidden-teleprompter cut playbook.

## Active Approved References
| ID | Style | Source | Status |
|---|---|---|---|
| `03_newsprint_marker` | **Newsprint Marker Broadsheet** (`#F5F1E8` warm paper, Playfair Display serif, `#FFBE0B` left-to-right marker swipe captions, crimson rubber stamps, cold-open original clip hook, YuNet eye-line lock) | Original — Creator Studio | **DEFAULT / ACTIVE** |
| `04_studio_cutout_motion` | **Studio Cutout & Dark Glass Motion** (AI `silueta.onnx` portrait background removal + Guided Filter onto `#0E0A0B→#58362D` radial studio glow, behind-crown macOS dark glass UI, 3D terracotta folder fan, orbit rings, light `#F4F4F4` editorial breaks, `PYNK`-style CTA pill) | `PYNK (stepanvfx)` — `https://drive.google.com/file/d/1HepwornRe3OEKBoK39yBwyjv0PayPENw/view` | **ACTIVE** |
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

## Mode B: Reverse-Engineer a New Reference Clip (`reanimate` MIT Toolkit)
Whenever extracting a new style reference from a clip or screen recording:
```bash
# 1. Probe cuts, motion segments, spatial heatmap, palette + WCAG contrast & frames
python3 scripts/ref_probe.py ref/source.mp4 /tmp/ref_probe --dump-fps 4 [--start 1.0 --end 8.0 --crop 0:180:1080:1620]

# 2. Fit easing, delay & overshoot on any moving region or track.json
python3 scripts/ref_easing.py --video ref/source.mp4 --start 0.2 --end 1.2 --roi 60:200:960:520 --metric delta

# 3. Compare our rebuilt sample_output.mp4 against the reference frame-by-frame (MAD + SSIM)
python3 scripts/ref_compare.py ref/source.mp4 references/NN_<slug>/sample_output.mp4 /tmp/ref_cmp --fps 10 [--blur-mad 2.0]
```

## Sync to Google Drive
```bash
python3 /home/antigravity/raw-video-studio/drive_sync.py sync-refs
```

