# `04_studio_cutout_motion` — Living Studio Cutout & Glass Proof Motion

- **Status:** `ACTIVE` (Original Creator Studio architecture — replaces PYNK clone v1 on `2026-12-31`)
- **Inspirational Principles:** Portrait cutout depth & restraint studied from [`ref_source.mp4`](https://drive.google.com/file/d/1HepwornRe3OEKBoK39yBwyjv0PayPENw/view) (`PYNK`), re-engineered into **original topic-native living studio worlds**, **volumetric light gobos**, **speaker-inside-cyclorama contrast resets**, and **tilted 3D frosted glass proof slabs** (zero cloned AI folders or third-party CTA badges).

## 1. Living Studio Worlds Palette (Topic & Beat Reactive)
| Beat / World | Wall Backdrop | Key Halo & Gobos | Speaker Rim Light | Accent / Highlight |
|---|---|---|---|---|
| **A. Slate Loft** (`0.0–3.7s`) | `#0B0E14` Obsidian Slate | `#1C2A44` diagonal window light shafts | `#7DD3FC` Ice Cyan | `#38BDF8` Electric Sky |
| **B. Amber Cinema** (`3.7–8.15s`) | `#120B09` Warm Espresso | `#522719` radial glow + copper arch lines | `#F59E0B` Golden Amber | `#FB923C` Warm Tangerine |
| **C. Daylight Cyclorama** (`8.15–10.05s`) | `#F6F3EC` Warm Stone Cove | Soft wall floor-curve + speaker studio cast shadow | Natural Daylight (`0px` neon rim) | `#141413` Matte Ink & `#FFBE0B` Amber |
| **D. Cyber Grid Stage** (`10.05–15.15s`) | `#070B18` Midnight Indigo | `#162447` perspective horizon grid + light pillars | `#38BDF8` Electric Cyan | `#38BDF8` / `#FBBF24` Dual Beacon |
| **E. Emerald Horizon** (`15.15–16.83s`) | `#061412` Deep Teal-Void | `#134E4A` emerald spotlight + gold rim flare | `#FFBE0B` Gold Rim | `#FFBE0B` Amber-Gold |

## 2. Typography (Local `@fontsource` — Zero CDN)
- **Editorial Slabs & Contrast Break Headers:** `Playfair Display` (`700` bold / italic)
- **UI Headers, Data Stats & Slab Titles:** `Inter` (`600`, `700`, `800`)
- **Frosted Pill Captions, Chapter Chips & Proof Receipts:** `JetBrains Mono` (`500`, `700`)

## 3. Original Motion Visual Grammar (4-Layer True Z-Depth)
1. **Layer `z=1` (Living Studio Backdrop):** Architectural depth walls, soft diagonal window *gobos* (light rays), subtle perspective grids in cyber beats, bright seamless cyclorama floor-cove gradient in pattern-break beats, plus ambient bokeh motes — with smooth color lighting transitions across beats.
2. **Layer `z=2` (Parallax Glass Proof Slabs):** Tilted translucent glass cards, live 365-day beam timelines, giant behind-head watermark typography, and real captured B-roll loops — arriving with Reanimate-measured springs (`back.out(1.7)` `cubic-bezier(0.34,1.56,0.64,1)` & `expo.out` `cubic-bezier(0.19,1,0.22,1)`).
3. **Layer `z=3` (Light-Matched Dynamic Portrait Cutout):**
   - `silueta.onnx` (`320×320` strided keyframes) → `600×600` Guided Filter edge lock (`r=4, eps=1.2e-3`) + `0.72` temporal EMA.
   - Inner foreground dilation (`11×11`) strips original room fringe (`0.03 < alpha < 0.88`).
   - **Beat-synced relighting:** Cool slate, warm tungsten, crisp daylight (w/ real soft Gaussian studio backdrop shadow cast onto `#F6F3EC` cove!), cyan rim, and gold finale rim.
   - **Asymmetric Framing Shifts:** Shifts smoothly off-center (`+155px` right) during Daylight Cyclorama (`8.15–10.05s`) so speaker stands beside full-height obsidian proof cards instead of vanishing off-screen!
4. **Layer `z=4` (Foreground Accents & Safe Chest Captions):** Minimal translucent frosted glass pill (`y=1604`, adaptive light/dark contrast `> 10:1` WCAG) + crisp directional pointers and glowing verdict beacon (`NOTHING STOPS → 2027`).

## 4. Audio & Safe Zones
- **Audio Hygiene:** `highpass=f=85,afftdn=nf=-24` denoised speech normalized to `−16 LUFS`, layered with `120ms` pre-cut J-cut whooshes, spring-synced pop ticks, cyclorama shutter snap, and `−14 LUFS` master output (`48kHz` AAC `192k`, `+faststart`).
- **Safe Zones (`1080×1920`):** Behind-head glass showcase kept inside `x = 52..1028, y = 140..960` (or left column `x = 52..540` during off-center cyclorama beat); caption pill anchored around `y = 1604` (clear of chin and IG/YT bottom controls).
