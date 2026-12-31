# `04_studio_cutout_motion` — Studio Cutout & Dark Glass Motion

- **Status:** `ACTIVE` (analysed & built on `2026-12-31` via Reanimate Mode B)
- **Origin:** Inspired by creator `PYNK` (`stepanvfx`) — [`Comment “PYNK”...`](https://drive.google.com/file/d/1HepwornRe3OEKBoK39yBwyjv0PayPENw/view) (`73.57s`, `720×1280` → mastered `1080×1920`, `30fps`, `−14 LUFS`).
- **Core Thesis:** Strip the speaker's distracting raw bedroom/office wall using **temporal neural portrait matting (`silueta.onnx`) + Guided Filter edge lock + spill decontamination**, place them inside a **warm terracotta-to-obsidian radial studio stage**, and weave floating **macOS dark-glass motion graphics**, **3D fanning folders**, **orbit node rings**, and **full-frame light editorial breaks** *around and behind* their silhouette.

## Verified Palette (WCAG 2.2 AA/AAA)
| Role | Hex | Contrast | Usage |
|---|---|---|---|
| Studio Void Perimeter | `#0E0A0B` | `19.68:1` w/ white | Full-frame radial edge falloff & subtle drifting ambient dust bokeh |
| Studio Espresso Floor | `#130D0C` | `19.26:1` w/ white | Bottom vignette gradient smoothly feathering torso base into dark |
| Warm Terracotta Glow | `#58362D` | Radial key halo | Key spotlight centered behind speaker shoulders & hero UI cards |
| Dark Glass Panel | `#222020` | `16.4:1` w/ `#F6F4F2` | macOS browser/prompt/code/storyboard cards (`1px rgba(255,255,255,0.10)` stroke) |
| Terracotta / Coral Accent | `#D87B55` | `5.8:1` on `#130D0C` | 3D folder, starburst icon, numbered pills, progress fills, orbit ring |
| Interactive CTA Pink | `#F279A6` | `6.1:1` on `#1A1718` | Signature closing `💬 KEYWORD [→]` action pill & accent cursor |
| Light Break Paper | `#F4F4F4` | `18.8:1` w/ `#141413` | High-contrast pattern-interrupt full-frame motion break (`#141413` serif + violet `#7C3AED` accent) |
| Frosted Caption Slate | `rgba(118,114,114,0.68)` | `> 7.0:1` w/ `#F6F4F2` | Lower-chest pill backdrop (`backdrop-filter: blur(10px)`, `border-radius: 12px`) |

## Typography (Local `@fontsource` — Zero CDN)
- **Editorial / Chat Titles:** `Playfair Display` (`600`, `700` italic for light break hero typography)
- **UI Labels / Section Headers:** `Inter` (`600`, `700`, `800`)
- **Frosted Pill Captions / Badges / Timeline:** `JetBrains Mono` (`500`, `600`, `700`)

## Measured Reanimate Mode B Easing Rules
| Element | Property | Measured Duration | Easing (`CSS` / `GSAP`) | Notes |
|---|---|---|---|---|
| Stacked UI & Quote Cards | `translateY`, `rotate`, `scale` | `400–550ms` stagger | `cubic-bezier(0.34, 1.56, 0.64, 1)` (`back.out(1.7)`) | `7.8%` spring overshoot settles crisply above speaker |
| 3D Terracotta Folder Fan | `scale`, `rotate`, cards `translateY` | `480ms` | `cubic-bezier(0.075, 0.82, 0.165, 1)` (`circ.out`) | `9.3%` snappy card fan bloom + 4-point sparkles |
| Series Stamp (`EP. 01` / Badge) | `opacity`, `translateX` | `320ms` | `cubic-bezier(0.19, 1, 0.22, 1)` (`expo.out`) | Upper-left beat anchor (`x=68..540, y=130..310`) |
| Dark macOS Glass Window | `translateY`, `opacity` | `650–1067ms` | `cubic-bezier(0.33, 1, 0.68, 1)` (`power2.out`) | Smooth cubic arrival; animated bezier cursor drags tile into prompt bar |
| Radial Orbit Node Ring | `stroke-dashoffset`, ring `scale` | `680ms` | `cubic-bezier(0.68, -0.6, 0.32, 1.6)` (`back.inOut(1.7)`) | Frames summary chip (`Topic > File`) with coral icon badge |
| Glowing Pink CTA Pill | `scale`, `opacity`, pill `box-shadow` | `420ms` | `cubic-bezier(0.34, 1.56, 0.64, 1)` (`back.out(1.7)`) | `24.5%` punchy pop right above speaker head |

## Person Segmentation & Z-Depth Pipeline (`$0` CPU ONNX + CV2)
1. **Neural Portrait Alpha:** `silueta.onnx` (`320×320`, `onnxruntime` CPU, strided keyframes + temporal linear blend) upscaled to `600×600` (`masks_600.npy` cache supported for rapid iteration).
2. **Guided Edge Lock:** `guided(gray_frame, alpha, r=4, eps=1.2e-3)` snaps hair strands, glasses frames, and gesturing fingers cleanly to the exact 30fps luminance contour, followed by `0.72 * curr + 0.28 * prev` temporal EMA to prevent frame flicker.
3. **Color Decontamination & Studio Integration:** Dilated inner foreground color replaces bright wall fringe inside the transition band (`0.03 < alpha < 0.90`); person is subtly warmed (`~2900K`) with soft terracotta outer rim glow and a smooth bottom fade (`y = 1760..1920`) into `#0E0A0B` floor shadow.
4. **4-Layer True Z-Ordering:**
   - `z=1` Full-frame warm radial terracotta/obsidian studio backdrop + ambient rising micro-particles.
   - `z=2` Floating dark-glass motion graphics stage (`y = 150..970`) *behind* the speaker.
   - `z=3` Eye-line-locked talking-head cutout (`y ~ 860..1920`), overlapping the bottom bezel of `z=2` UI cards (`z_person > z_stage`) for genuine 3D parallax depth!
   - `z=4` Foreground cursor/badge accents + `y = 1615` frosted lowercase caption pill (`JetBrains Mono`, safe above IG/YT bottom chrome).

## Audio & Safe Zones
- **Voice Chain:** `highpass=f=85,afftdn=nf=-24`, LUFS-normalized `-16 LUFS` speech mixed with crisp `−14 LUFS` target master (`sfx_whoosh` 120ms J-cut transitions, subtle folder/card `sfx_pop`, closing chord `sfx_chime`).
- **Safe Zones (`1080×1920`):** Showcase stage inside `x = 56..1024, y = 140..960`; caption pill centered around `y = 1615` (never drops below `y = 1700`); upper stamps kept below `y = 135`.
