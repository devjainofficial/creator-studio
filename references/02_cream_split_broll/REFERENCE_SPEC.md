# Reference Spec: `02_cream_split_broll` (Cream Split-Screen + Real Internet B-Roll)

- **Source Reel:** `https://www.instagram.com/reel/DhUeccVgTyZ/`
- **Creator:** `@codewithnishant`
- **Extracted:** `2026-12-29`
- **Output Format:** `1080×1920` (`9:16`), `30fps` CFR, H.264 `yuv420p`, `48kHz` stereo AAC `-14 LUFS`, `$0` local render

---

## 1. Four Signature Layout Modes
| Mode | Geometry (`1080×1920`) | When to Use |
|---|---|---|
| **A. 50/50 Vertical Split Screen** | Top `0..960`: real B-roll / 3D render / `#F2F0E6` cream UI cards. Bottom `960..1920`: talking head centered tightly (`crop` on YuNet face). Sharp seam at `y=960`. | Hook, repo/tool reveals, AI editor prompt-bar mockup, CTA comment pill |
| **B. Full-Screen Cream Canvas (`#F2F0E6`)** | Full `1080×1920` warm cream, zero talking head | Animated stack counter + icon grid, wipe transitions (6 frames), final `FREE GUIDE` list card |
| **C. Full-Screen B-Roll / Talking Head** | Edge-to-edge `9:16` | High-energy vertical B-roll (creator filming), 3D renders, brief direct-to-camera emphasis lines |
| **D. 16:9-in-9:16 Blurred-Fill Frame** | Sharp centered `1080×608` (`y=656..1264`) landscape internet clip w/ soft drop shadow over zoomed Gaussian-blurred copy of itself | Integrating real landscape YouTube/demo/software clips with zero black bars or awkward cropping |

---

## 2. Color Palette & Visual Polish
| Token | Hex | Usage |
|---|---|---|
| Warm Cream Canvas | `#F2F0E6` | Split-screen top canvas, full-screen counter/guide canvas, 6-frame wipe flash |
| Card White | `#FFFFFF` | GitHub repo cards, pill badges, AI prompt editor, comment bar (`radius: 16–20px`, soft shadow) |
| Terracotta Accent | `#D96B43` | Emphasis caption words, `01`/`02` corner badges, counter digits, spotlight ring, `FREE GUIDE` pill, send button |
| Charcoal Dark | `#1C1C1C` | Text on cream canvas + dark CTA preview card |
| Pure White | `#FFFFFF` | Captions over video/B-roll (paired with dark stroke/shadow) |

---

## 3. Typography & Caption Rules
- **Font Stack:** `Inter` (`700/800/900`) + `JetBrains Mono` (`500/600`) for HUD labels/repo stats/metrics (offline from `@fontsource`).
- **Caption Placement:**
  - **50/50 Split:** Centered right on the horizontal seam (`y ≈ 916..960px`), 1–3 lowercase words, white w/ dark stroke (`8px`) + terracotta emphasis word!
  - **Full-Screen Video:** Lower-third (`y ≈ 1480px`), progressive reveal or terracotta emphasis word.
  - **Full-Screen Cream:** Lower-third (`y ≈ 1540px`), dark `#1C1C1C` / `#D96B43` (NO outline needed on light background!).

---

## 4. Real Internet B-Roll Rules
- Source **royalty-free / watermark-free** clips (e.g., Pexels `https://www.pexels.com/download/video/<ID>/`, Mixkit, Wikimedia Commons) and archive metadata in `broll_sources.json`.
- Trim to exact needed durations (`3–5.5s`) at `1080px`-wide `30fps` CFR `yuv420p` (`-an`) so rendering stays fast & compact (`~5–10 MB` total).
- Always visually inspect downloaded clips via contact sheet before compositing (zero watermarks, zero baked-in subtitles).

---

## 5. Signature Motion-Graphic Components
1. **Static Hook + Rapid B-Roll Cut:** `[icon] Bold 2-line Headline` (white + terracotta) + white rounded launch pill floating over B-roll clips swapping every `~2.1s`.
2. **Tilted & Flat GitHub Repo Cards:** Crisp white card with repo name, description, stats row (`stars / forks / used by`), multi-color language bar, optional `-3°` tilt OR terracotta `01` overlapping corner index badge.
3. **Full-Screen Cream Counter + Icon Grid:** Large counting terracotta numeral (`1 → 6`) above a `3×2` rounded-square tool tile grid popping in sequentially.
4. **Powers-of-10 Scale Label + Bar:** Animated white technical label + underline bar above the 16:9 blurred-fill clip (`-17.1s` → `48/48`).
5. **AI Prompt-Editor UI Mockup + Spotlight Ring:** Floating white card with tool chips (`Zoom | Track | Spotlight | Behind Head`), thumbnail, live typewriter prompt input, terracotta send button, and animated thin circular tracking ring over 3D clip.
6. **Cream Wipe Flash (`6 frames`) → CTA Comment Pill + Dark `#1C1C1C` Guide Card:** `studio|` typing inside an Instagram-style comment pill + dark rounded `FREE GUIDE` preview card sliding upward.

---

## 6. Pacing & Audio Mix
- Cut/visual change every `1.5–2.5s`, layout mode switches every `2.0–3.5s`.
- Clean hard cuts + 6-frame `#F2F0E6` cream wipe flash into CTA.
- Subtle rhythmic tech synth bed + crisp click/whoosh/typewriter pop SFX on cuts, tile pop-ins, and repo cards → `-14 LUFS`, `48kHz` stereo AAC.
