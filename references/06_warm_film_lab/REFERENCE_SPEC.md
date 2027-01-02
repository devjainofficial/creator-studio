# `06_warm_film_lab` — Warm Film Lab House Style (Signature Default)

- **Status:** `DEFAULT / ACTIVE` (Promoted `2027-01-02`, replacing `06_kinetic_3d_editorial`)
- **Core Thesis:** Fuse the strongest principles from all **7 studied creator references**, **10 foundational film/design/storytelling books**, **4,288 measured pro moves (`motionmaxxing`)**, and **108 modular recipes (`video-talkcraft`)** into one unmistakable house style: **warm tungsten obsidian loft (`#0B0D10`) ↔ sunlit alabaster limewash desk (`#F1EDE4`)**, single accent **Signal Amber (`#F5B041`)** / **Terracotta (`#C2591B`)**, dual frame clock (`30fps` smooth camera + `12fps` hand-drawn marker layers), and **5-layer Ric Viers cinema sound**.
- **Reference Playbook:** See [`MOTION_CODEX.md`](MOTION_CODEX.md) for the full 10-book synthesis, verbatim 12 easing formulas, top 20 motion recipes, and Story Loop checklist.

## Verified Palette (High-Contrast Dark ↔ Daylight Reset)
| Role | Hex | Usage |
|---|---|---|
| Obsidian Charcoal Loft | `#0B0D10` | Primary speaker / clockwork world |
| Sunlit Limestone Desk | `#F1EDE4` | Daylight proof-receipt reset beat (`T5` dip transition) |
| Warm Paper Cream | `#F2EEE6` | Primary light text & inactive/active caption pill contrast |
| Deep Studio Ink | `#161513` | Headline & body ink on daylight cream (`>15:1` contrast) |
| Signal Amber (Primary Accent) | `#F5B041` | Active spoken word pill, orbital rails, hand-drawn ovals, glints |
| Terracotta Ink (Light Accent) | `#C2591B` | Active word pill, strike bars, and marker underlines on cream |

## Typography (Local `@fontsource` — Zero CDN)
- **Emotional Headlines / Punchlines:** `Playfair Display` (`700` bold italic, tight display tracking `-1.5% to -5.5% em`)
- **Body, Captions & Cards:** `Inter` (`500`, `700`, `800`)
- **Quiet Citations & Focus Mark:** `JetBrains Mono` (`700`, strictly `AF · 50MM` optical mark and below-card `SOURCE:` attributions — zero HUD chrome)

## Dual Clock & Signature Motion Mechanics
1. **Verbatim 12 Measured Eases (`motionmaxxing` corpus):** `softLand`, `snapSettle`, `popOver` (late lean peaking `1.08 @ t=0.72`), `accelExit` (`t^2.6` leaving cuts), `whip`, `softInOut`, `cruise`. Landing decelerates; leaving accelerates.
2. **Dual Clock (`30fps` + `12fps`):** Smooth `30fps` camera (`G1`) and real video paired with **`12fps` posterized SVG hand-drawn strokes** (`hand-drawn-ellipse`, `strike-and-replace`, `converging-arrows`, double-pass fountain oval) for Vox tactile warmth.
3. **Hook (`reticle-lock-on`):** 4 L-brackets snap inward (`2.15× → 0.94× → 1.0×`) with 1-frame optical flash + curved serif arc.
4. **Setup Twist (`strike-and-replace`):** `12fps` terracotta slash crosses out the myth pill right as the replacement truth pill pops.
5. **Turn (`G3 title-demote-to-label` + 12-Month Unit Strip):** Oversized `"December"` arrival (`1.42× → 1.0×`) demotes smoothly (`0.54×`) top-left while the `J–D` 12-month unit strip ripples in over meshed brass gears (`18 / 12 / 9` teeth).
6. **Journey World (`T2` Carried Orb + `1× line-carry-transition`):** Glowing orb trails along a winding rail; visited nodes gracefully dim/blur (`G3`) until all 4 relight flanked by `12fps` converging arrows; glowing carry line shoots into the act flip.
7. **Act Flip (`T5` 4-Frame Neutral Flat Dip):** Neutral warm-grey `#8A8377` dip hides the obsidian → sunlit limestone flip and `1.5×` zoom continuity.
8. **Proof Desk (`word-slot-cycle` + `rack-focus-pair`):** Vertical headline drum (`Tech. → News. → Cricket. → Memes.`) rolls on `snapSettle` (`8f`), outgoing receipt parks left with real `GaussianBlur(9,9)` depth defocus, incoming card lands `2f` ahead of speech.
9. **Seamless Replay Finale:** `2026 → 2027` vertical slot roll with dark-bookended amber glint sweep + double-pass fountain oval settling back to Frame `0` (`zoom=1.00`, `end hold = 0.00s`).

## Five-Layer Cinema Sound Architecture (`mix_cinema_audio_v3`)
- **L1 Voiceover:** High-pass `85 Hz`, warmth `220 Hz +1.4 dB`, presence `3.1 kHz +2.8 dB`, `3.2:1` compressor, de-ess `14.5 kHz`.
- **L2 Music Bed (local cache only, never commit MP3):** Mixkit `#132` (*Hazy After Hours*) aligned to its `15.96s` bass drop at `t=11.82s`, **fixed `9 dB` speech-envelope duck** (`80 ms` attack / `300 ms` release) + **`0.28s` pre-drop hush** (`11.52–11.80s`).
- **L3 Hero 3-Layer Impacts (Ric Viers — max 3/video):** Transient click (`fs788933`) + low-passed sub body (`fs-177242`) + air tail (`fs-816262`).
- **L4 Cohesive Tactile Foley:** Paper swipes, shutter clicks (`0–2f` ahead of speech), and sparse clock ticks from bundled CC0 Freesound/Kenney SFX.
- **L5 Subtle Room Floor:** Warm `-31 dB` room-tone texture unifying cuts and pauses.

## Measured QA Benchmarks (`v3` Reference Render)
- **`look.py` Gates:** `G0 PASS` · `G2 PASS` · `G3 PASS` (`0.00s` end hold) · `G5 lint.mjs 15/15 PASS`
- **Motion Progression:** `v1: 2.93` → `v2: 3.74` → **`v3: 3.88 / 255`** (zero frozen stretches `≥0.6s`)
- **Loudness:** Stereo **`-13.2 LUFS` / `4.4 LU` LRA / `-1.2 dBFS` TP** · Mono-fold **`-16.9 LUFS` / `4.6 LU` LRA / `-2.2 dBFS` peak**
- **Media Safety Note:** Reference video renders (`*.mp4`), cached Mixkit MP3s (`*.mp3`), and WAV intermediates stay local/Google Drive only — never committed to this public repository.

## Raw Capture Tip
Leave **~15% headroom above your hair/crown** when filming talking-head takes so cutout feathers stay clean at `y=0`.
