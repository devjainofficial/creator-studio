# Master Style Reference Library (`raw-video-animator`)

This folder is the **single source of truth** for approved video editing styles and editing research.
Start with [`STYLE_LAB_NOTES.md`](STYLE_LAB_NOTES.md) for retention color psychology, the **Original-Reference-First** rule, Hinglish audio verification, and the hidden-teleprompter cut playbook.

## Active Approved References
| ID | Style | Source | Status |
|---|---|---|---|
| `03_newsprint_marker` | **Newsprint Marker Broadsheet** (`#F5F1E8` warm paper, Playfair Display serif, `#FFBE0B` left-to-right marker swipe captions, crimson rubber stamps, cold-open original clip hook, YuNet eye-line lock) | Original — Creator Studio | **DEFAULT / ACTIVE** |
| `06_kinetic_3d_editorial` | **Kinetic 3D Editorial & Spiral Type** (Conviction Breathing: raw clip hooks ↔ Three.js WebGL2 ACES Filmic 3D takeovers, bespoke generated sculpture for concepts, 3D real-news proof carousels, 6 SVG spiral/wave/arc/cluster caption shapes, 6 verified 60-30-10 OLED-safe palettes via `palettes.json`) | Original — Creator Studio (`kinetic-3d-director`) | **ACTIVE** |
| `05_daylight_cove` | **Sunlit Daylight Cove Studio** (Warm limestone cyclorama `#F6F3EC→#E2D9C6` w/ fine plaster grain, soft window gobos, asymmetric Ping-Pong speaker staging w/ reactive directional cast wall shadows, matte-ink `#141413` proof slabs, `#FFBE0B` amber accents, golden-hour finale) | Original — Creator Studio (`9.0s` cove style) | **ACTIVE** |
| `04_studio_cutout_motion` | **Living Studio Cutout & Glass Proofs** (AI `silueta.onnx` cutout w/ dynamic shoulder rim lighting + cast cyclorama wall shadow across 5 volumetric rooms: Slate Gobos, Amber Cinema, Daylight Cyclorama, Cyber Grid, Gold Finale + frosted glass proof slabs & `y=1604` adaptive captions) | Original — Creator Studio (principles inspired by `PYNK`) | **ACTIVE** |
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

