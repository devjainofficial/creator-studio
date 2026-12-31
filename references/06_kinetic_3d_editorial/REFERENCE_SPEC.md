# `06_kinetic_3d_editorial` — Conviction Breathing 3D & Spiral Type

- **Status:** `ACTIVE` (Built `2026-12-31` alongside the custom Antigravity skill `kinetic-3d-director`)
- **Core Thesis:** Alternate deliberately between **graded raw speaker conviction moments** and **full-screen eye-pleasing 3D animated takeovers** (WebGL2 **Three.js** physical materials + bespoke palette-matched editorial sculpture + 3D perspective real-news proof carousels), paired with **6 organic caption geometries** (diagonal ribbon, SVG `<textPath>` spiral/orbit arc, shoulder staggered cluster, S-wave poster ribbon, corner-orbiting proof stamps, circular halo arc) inside **OLED-safe 60-30-10 APCA-verified palettes**.

## Researched Design Laws
1. **Conviction Breathing Rhythm:** Raw speaker on hooks & closing punches; `2–4.5s` full-screen 3D takeovers on metaphors, memes, lists, and receipts; `silueta.onnx` rim-lit cutout bridge in between.
2. **Anti-Halation Color Harmony (`palettes.json`):** No pure `#000000` or `#FFFFFF`, single muted accent (`10%`), WCAG `≥ 4.5:1` accent contrast, APCA `|Lc| ≥ 90` primary text. Demo pairs **Mineral Slate & Ochre** (`#151921 / #202734 / #ECEAE3 / #DDA242`) with a **Sandstone & Cobalt** (`#F2EDE3 / #E4DCCC / #181B22 / #2857A4`) daylight contrast reset.
3. **Expressive Kinetic Caption Shapes:**
   - Never repeat flat bottom pill bars! Route captions through SVG `<textPath>` spirals, S-waves, circular arcs, tilted ribbons, staggered shoulder clusters, and orbiting corner stamps placed inside open negative space.
   - Readability rules: `≤ 6` words at once, clear outgoing before incoming, reveal/glide rather than limp opacity fades, `2` core fonts (`Playfair Display` + `Inter`, tiny `JetBrains Mono` purely for `SOURCE:` / beat tags).
4. **News = Real Proof, Concept = Creative Art:**
   - News/Meme beats use real captured pages (`live_tech_mashable.mp4`, `live_news_wiki_2026.mp4`, `live_cricket_2026.mp4`, `live_memes_2026.mp4`) and original viral clip (`hook_meme_clean.mp4`).
   - Reflective conceptual beats use bespoke generated editorial sculpture (`astrolabe.jpg` locked to `#151921 / #DDA242 / #6BA8C9`) + real Three.js 3D orbital rings & dust motes.

## Technical Render Stack (`$0` API Cost)
- **WebGL2 Software Renderer:** Headless Chromium w/ `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`.
- **Three.js + GSAP + `@fontsource`:** Local modules under `/home/antigravity/video-skills-bench/vendor/node_modules/`.
- **Portrait Cutout:** `silueta.onnx` + Guided Filter (`r=4`) + temporal EMA (`0.72`) + lower-torso morphological closing + spill cleanup.
- **Audio & Master:** `highpass=f=85,afftdn=nf=-24`, `120ms` pre-cut J-cut whooshes, spring-synced pop ticks, `−14 LUFS`, `1080×1920`, `30fps`, `yuv420p`, `48kHz` AAC `192k`, `+faststart`.
