# Reference Spec: `01_dark_terminal_bento` (Dark Terminal Bento / Orbital Hook)

- **Source Reel:** `https://www.instagram.com/reel/Dhe12G7hv_s/`
- **Creator:** `@techie007.dev`
- **Extracted:** `2026-12-28`
- **Output Format:** `1080×1920` (`9:16`), `30fps` CFR, H.264 `yuv420p`, `48kHz` stereo AAC `-14 LUFS`, `$0` local render

---

## 1. Two-Act Structure
| Act | Timing Guideline | Layout | Purpose |
|---|---|---|---|
| **Act 1 — Hook** | `0.0s – ~4.4s` (first spoken hook sentence) | Full-bleed `9:16` talking head, centered | Grab attention with depth graphics & bold static 2-line question/claim |
| **Act 2 — Dashboard** | `~4.4s – end` (hard cut, low-end boom SFX) | Deep obsidian `#050507` dot-dust canvas + persistent **top-right `3:4` rounded PiP** + left dynamic header + bottom `~70%` bento cards | Explain every beat clearly using terminal UI cards & custom animated diagrams (zero karaoke captions!) |

---

## 2. Color Palette
| Token | Hex | Usage |
|---|---|---|
| Obsidian Canvas | `#050507` | Act 2 full background with faint animated starfield/dot dust |
| Card Fill | `#0b0b10` (`rgba(11,11,16,0.92)`) | Standard text/UI cards (**use `rgba(11,11,16,0.12)` on cards hosting a `<canvas id="viz">` animation underneath!**) |
| Primary Text | `#FFFFFF` | Display headlines, bold titles, hook caption |
| Coral-Red Accent | `#E05252` | PiP border glow, error/cut rows, orbital ring, barrier, `01` card |
| Warm Amber Accent | `#D99B4E` / `#E69A42` | Stacked hook line 2, raw waveform card, `02` card |
| Mint-Emerald Accent | `#3DD68C` | Keep/passed rows, `NOW` card, CTA banner, clean dots |
| Cyan-Teal Accent | `#4DB8FF` | Pipeline/tracking eyebrow, face-track node, `03` card |
| Muted Mono | `#8E93A6` | Secondary metadata, timestamps, legends |

---

## 3. Exact Geometry & Framing (`1080×1920`)
- **Act 1 Talking Head:** Full-bleed `9:16` crop centered on YuNet face `cx` (`crop=675:1200 → 1080:1920` for square raw, or cover-fit for `9:16`/`16:9` raw).
- **Act 2 PiP Box:** Top-right portrait `3:4` rounded rectangle:
  - Position: `x=736, y=78`, Size: `290×386px` (`~26.9%` width), Corner radius: `24px`
  - Border: `2.5–3px` solid `#E05252` with subtle outer glow `0 0 28px rgba(224,82,82,0.36)`
- **Top-Left Header (`x=58, y=116, w=640`):**
  - Eyebrow: `JetBrains Mono` `21px` uppercase, `letter-spacing: 3.2px`, chapter accent color
  - Main Title: `Inter` `900` `94px`, tight tracking `-3.5px`, crisp `#FFFFFF`
  - Dynamic Subtitle: `JetBrains Mono` `24px`, swaps every `1.5–2.5s` inside the same chapter!
- **Divider Rule:** `y=498`, `1px` subtle gradient hairline
- **Bottom Bento Canvas:** `x=58..1026`, `y=538..1856`

---

## 4. Typography & Caption Rules
- **NO continuous word-by-word / karaoke subtitles.**
- **Act 1 Hook Caption (`0.0–2.5s`):** Lower-third centered (`top: 1380px`), 2 short lines, `Inter 900`, `82px`, `#FFFFFF`, crisp `10px #050507` stroke + shadow, NO background box.
- **Act 1 Behind-Head Title (`2.3–4.3s`):** Stacked 2 lines centered behind hair (`top = face.y - face.h * 0.44`), Line 1 white `108px`, Line 2 amber `#E69A42` `100px`, exits upward with blur fade into the hard cut.
- **Inline Highlights:** Solid translucent rectangular highlight bar (`.hilite-red` / `.hilite-amber`) behind key phrase inside quote cards.
- **Rupee / Special Symbols:** Verified system fallback renders `₹` cleanly alongside `Inter` and `JetBrains Mono`.

---

## 5. Signature Motion Graphics Library (Act 2)
1. **Act 1 Orbital Rings:** 3 concentric tilted dotted ellipses (coral-red, white, amber) rotating behind the speaker's hair via GrabCut `GC_INIT_WITH_MASK` (seeded with YuNet face oval + dark hair zone + definite background walls).
2. **Stalled Old Workflow Card:** Dark quote card + stalled red progress bar + `BEFORE` / `NOW` dashed metric split.
3. **Double-Helix Dot Waveform + `SEG_01..06` Audit Log:** Oscillating cyan/amber/red sine dot waves with moving scan cursor + monospace rows that flip dynamically to dashed crimson `CUT ✗` or dashed mint `KEEP ✓`.
4. **Glowing Particle Sphere + 4 Satellite Nodes:** Rotating Fibonacci-dot coral/white sphere + orbital rings + 4 dashed connectors popping in synced to spoken words.
5. **Dot-Collision Filter Barrier:** 3 streaming dot rows (`#D99B4E`/`#ff4d4d` blocked against glowing vertical `#E05252` line vs `#3DD68C` passing clean).
6. **Numbered `01 / 02 / 03` Stack + Bottom Dashed CTA Banner:** Each card pops on the exact spoken beat (`backOut`), finishing with a centered dashed emerald banner.

---

## 6. Pacing, Transitions & Audio Mix
- **Chapter cadence:** `4–8s` per chapter, micro-animation / subtitle swap every `1.5–2.5s`.
- **Transitions:** Upward blur fade out of Act 1 title → crisp hard cut to Act 2 → clean crossfade/slide (`20px`, `0.22s`) between chapters while PiP stays locked. No whip pans or shakes.
- **Audio:** Clean voice normalized `-16 LUFS` before mix → subtle obsidian low synth bed (`55 Hz` + `82.4 Hz`, low amplitude) → synthesized whoosh on chapter switches, soft boom on Act 1→2 cut, tiny pops on row/node reveals, chime on CTA → final `-14 LUFS`, `48kHz` stereo AAC `192 kbps`.
- **Local Fonts:** Loaded offline from `/home/antigravity/video-skills-bench/vendor/node_modules/@fontsource/{inter,jetbrains-mono}`.

---

## 7. Known Implementation Gotcha (Already Fixed in `reference_template.py`)
- Cards hosting an underlying `<canvas id="viz">` animation MUST use transparent/low-alpha fill (`background: rgba(11,11,16,0.12)`) rather than `0.92`, because `.chapter` sits at `z-index: 3` above `#viz` (`z-index: 2`) so dashed lines tuck cleanly behind text/node pills.
- Stream Playwright screenshots frame-by-frame to `ffmpeg stdin` (Act 1 PNG alpha + Act 2 opaque JPEG quality 92) to keep peak RAM `< 500 MB` and stay well under command timeouts (~2.6 min for a 23.5s reel).
