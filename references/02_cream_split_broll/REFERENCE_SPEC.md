# Reference Spec: `02_cream_split_broll` (Cream Split-Screen + Real Internet B-Roll v2)

- **Source Reel:** `https://www.instagram.com/reel/DhUeccVgTyZ/`
- **Creator:** `@codewithnishant`
- **Updated:** `2026-12-29` (v2: live-captured scrolling webpage/repo videos + rotating AI reticle + full-screen closing guide card + latest-news freshness policy)
- **Output Format:** `1080×1920` (`9:16`), `30fps` CFR, H.264 `yuv420p`, `48kHz` stereo AAC `-14 LUFS`, `$0` local render

---

## 1. Latest-News & Fresh B-Roll Sourcing Rule (MANDATORY)
Whenever a script mentions **breaking AI/tech news, launches, new repos, outages, or recent events (`last 7–30 days`)**:
1. Run `google_search` first to gather **the newest official articles, launch blogs, GitHub repos, or press demos** (record publisher name + date).
2. Capture **real, smoothly scrolling HD video clips** directly from those live pages via:
   ```bash
   python3 scripts/fetch_broll.py capture-page <URL> --out broll/live_<slug>.mp4 --w 1020 --h 574 --dur 3.0 --scroll 420
   ```
3. Pair with fresh royalty-free stock clips via `fetch_broll.py download-pexels <ID> ...` (no watermarks, no bot-check bypassing).
4. Run `fetch_broll.py contact-sheet broll/ --out /tmp/broll_qa.jpg` and inspect via `view_file` **before rendering** (reject clips with watermarks, stray unrelated YouTube titles, or baked-in captions).
5. Always display a clean tiny **`Source: <publisher / repo>`** pill/credit on screen for live news/stock inserts.

---

## 2. Four Signature Layout Modes
| Mode | Geometry (`1080×1920`) | Use Case |
|---|---|---|
| **A. 50/50 Vertical Split Screen** | Top `0..960`: real B-roll / `#F2F0E6` cream + live tilted/badged webpage cards. Bottom `960..1920`: tight talking head. Seam `y=960`. | Hook, live GitHub/news cards, AI prompt editor, IG comment CTA |
| **B. Full-Screen Cream Canvas (`#F2F0E6`)** | Full `1080×1920` warm cream | Stack counter + tool grid, 6-frame cream wipe flash, final closing `FREE GUIDE` list card |
| **C. Full-Screen B-Roll / Talking Head** | Edge-to-edge `9:16` | Native vertical filming B-roll, 3D renders, direct-to-camera punch lines |
| **D. 16:9-in-9:16 Blurred-Fill Frame** | Sharp centered `1016×572` rounded card + shadow over zoomed Gaussian-blurred copy | Landscape internet clips, demos, and coding footage w/ `0.22s` cross-dissolves |

---

## 3. Color Palette & Typography
- **Cream:** `#F2F0E6` · **Card White:** `#FFFFFF` · **Terracotta:** `#D96B43` · **Charcoal:** `#1C1C1C`
- **Fonts:** `Inter` (`600/700/800/900`) + `JetBrains Mono` (`500/600`), loaded offline from `@fontsource`.
- **Captions:** Seam-centered (`y=912`, white w/ dark stroke + terracotta keyword), lower-third full-screen (`y=1485`), or clean charcoal/terracotta on cream (`y=1560`, zero outline).

---

## 4. Key Components in `reference_template.py` (v2)
- Clean `04_timeline_wide` + `02_neon_cyber_3d` rapid hook cuts under static `Premiere & CapCut / are cooked?` + white `₹0 Auto Edit live` pill
- **Real live scrolling GitHub video cards** (`07_live_creator_studio.mp4` tilted `-2.5°` + `08_live_faster_whisper.mp4` flat w/ terracotta `01` corner index badge!)
- Full-screen cream counter (`1→6`) + `3×2` rounded tool tile grid
- `16:9-in-9:16` blurred-fill with **smooth cross-dissolve**, **live counting metrics** (`-17.1 s`, `48 / 48`), and `SOURCE` credit chip
- AI prompt-editor UI mockup with mini clip thumbnail, **rotating dashed tracking reticle**, and `TRACKED · 98%` chip over purple 3D AI cubes (`max_frames=78`)
- 6-frame `#F2F0E6` cream wipe → 50/50 split IG comment CTA (`studio|`) + dark `#1C1C1C` preview card → **Full-screen cream closing `FREE GUIDE` list (`01..06`)**
