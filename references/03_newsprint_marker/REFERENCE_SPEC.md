# `03_newsprint_marker` — Newsprint Marker Broadsheet (DEFAULT)

- **Status:** `ACTIVE / DEFAULT` (selected by creator on `2026-12-30`)
- **Origin:** Original signature brand style designed in `signature_lab` (`render_03_newsprint.py`) and proven on `ep_2026_newsprint_meme.mp4` (`19.03s`, `1080×1920`, `30fps`, `−14 LUFS`, `12.52 MB`).
- **Format:** Daylight editorial newspaper/broadsheet (`#F5F1E8`) designed to stand out immediately against dark-mode tech/AI feeds.

## Verified Palette (WCAG 2.2 AA/AAA)
| Role | Hex | Contrast | Usage |
|---|---|---|---|
| Ground (65%) | `#F5F1E8` | — | Archival warm paper + hairline rules (`#D8D2C5` every `54px`) |
| Primary Ink (25%) | `#141413` | `16.35:1` on paper | Headlines, borders, hard-offset shadows, caption text |
| Muted Copy | `#524E46` | `7.34:1` on paper | Masthead issue dates, deck subheads |
| Highlighter (10%) | `#FFBE0B` | `11.08:1` w/ `#141413` ink | Left-to-right active-word caption swipe, kicker chips, ledger highlights |
| Source / CTA Accent | `#1D4ED8` | `5.95:1` on paper | `SOURCE:` stamps, `FOLLOW` pill, live proof badges |
| Stamp Accent | `#B53318` | `5.40:1` on paper | Tilted rubber-stamp interrupts (`PREDICTED!`, `STOPPED!`) |

## Typography (Local `@fontsource` — Zero CDN)
- **Headlines:** `Playfair Display` (`700`, `900`)
- **Body & Captions:** `Inter` (`600`, `700`, `800`)
- **Issue Tags / Stamps / Badges:** `JetBrains Mono` (`600`, `700`)

## Signature Visual Mechanics
1. **Persistent Masthead:** `THE CREATOR DESK` (serif) + dynamic beat tag (`COLD OPEN · ARCHIVE`, `DEC 30, 2026`, `2026 REWIND`, `2026 → 2027`) with crisp double ink rule (`y = 50..106`).
2. **Cold-Open Original Clip Hook (`0.0–2.2s`):** When referencing a viral meme or reel, open with the **actual original clip & audio** inside a tilted editorial clipping (`-1.6°`, `5px` ink border, hard offset shadow) with `SOURCE:` + `ORIGINAL AUDIO` tags.
3. **Split Broadsheet Layout (`2.2s+`):**
   - Top figure box (`y = 196..672`): live webpage captures (`fetch_broll.py capture-page`), meme callback loops, flip calendar cards (`JAN 01 → DEC 30`), 4-card rewind filmstrip, or crimson rubber-stamp freezes.
   - Caption seam (`y = 790`): `#F5F1E8` bar with `3px` top/bottom ink rules and **left-to-right `#FFBE0B` highlighter swipe** behind the active spoken word (never covers face or IG bottom UI).
   - Bottom speaker card (`y = 944..1860`, `960×916`): **YuNet smoothed eye-line tracking** (cancels real `80–238px` head drift) with subtle daylight portrait grade and `12px` rounded ink border.
4. **4-Quadrant Collage Finale:** Top-left corner labels (`#141413` bg / `#FFBE0B` text) inside each quadrant so headline text on bottom rows is never clipped, plus centered `#FFBE0B` brutalist-shadow verdict banner.

## Hidden-Cut & Audio Engine
- **Alternating punch-zooms:** `1.06× ↔ 1.18×` across cut points while locking the speaker's eyes on the same vertical guide (`ty = 0.36`).
- **Pre-cut J-cut whooshes:** subtle `160ms` low-pass whooshes triggered **`120ms` before** visual cuts so transitions bridge subconsciously.
- **Audio hygiene:** `highpass=f=85,afftdn=nf=-24` room-hum cleanup, voice normalized to `−16 LUFS`, final master `−14 LUFS`, `48kHz` AAC `192k`, `+faststart`.

## Safe Zones
- Split-seam captions anchored around `y = 790` (above speaker frame).
- Full-bleed captions stay above `y = 1660` (clears IG Reels controls).
- Stamp/source tags inside `x = 52..1028`.
