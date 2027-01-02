# Master Motion Design Codex — Warm Film Lab Edition

> **Purpose:** One reusable brain connecting **10 foundational craft books**, **iconic film/YouTube/studio case studies**, **all 7 Reels you shared**, **frame-sampled pro easing math** (`motionmaxxing`, 4,288 measured moves across 50+ moments), and **108 modular motion recipes** (`video-talkcraft` + `herk-edit-kit`). Every rule maps straight to `1080×1920 @ 30fps` GSAP/SVG/CSS/FFmpeg production code.

---

## 1. The 10 Foundational Books → Concrete Video Rules

| # | Book (Author) | Core Idea | Direct Rule for Your Reels (`30fps`) |
|---|---|---|---|
| 1 | ***In the Blink of an Eye*** (Walter Murch, 1995) | **Rule of Six:** Emotion **51%** · Story **23%** · Rhythm **10%** · Eye Trace **7%** · 2D Plane **5%** · 3D Space **4%**. Cuts work like human blinks marking thought boundaries. | Never delay an emotional punchline to keep spatial continuity. Match the **eye-trace spot** of the last bright element in Shot A to the first bright element in Shot B. Don't over-cut just because editing is cheap — preserve the breath before a reveal. |
| 2 | ***The Illusion of Life*** (Thomas & Johnston) | **12 Principles of Animation** (Anticipation, Follow-Through/Overlapping Action, Arcs, Timing & Spacing, Staging, Slow In/Out, Appeal, Exaggeration). | Before a major slide/pop, add a `3f` wind-up drift in the opposite direction or `0.10s` hush (`5%` of pro moves). Separate primary and secondary layers with `1–3f` uneven overlap so tails trail naturally. |
| 3 | ***The Animator's Survival Kit*** (Richard Williams) | Keys → Extremes → Breakdowns → In-betweens. **Spacing** (not just duration) communicates physical weight. | Animate key storytelling poses first, hold `1–2f` on key hand-drawn accents (`12fps` on twos), and use ease curves with distinct acceleration rather than one lazy `power2.out`. |
| 4 | ***Animated Storytelling*** (Liz Blazer) | **Color script** & **pre-color script** (horizontal sequence of color bars matching story beats); spatial/temporal/directional continuity; **animatic before polish**; *limit palette + one surprise accent*. | Before coding a single frame, write a **1-row Color Script** (e.g., `Obsidian Loft → Warm Amber Macro → Alabaster Cream #F1EDE4 Reset → Obsidian Loop`). Let the world *support*, never upstage, the speaker or proof. |
| 5 | ***Design for Motion*** (Austin Shaw) | Concept & styleframes precede animation; graph-editor control separates human craft from software presets. | Lock 4 key static styleframes (Hook, Turn, Proof, Loop) before writing animation timelines; sculpt speed-graph curves per property (position vs scale vs blur). |
| 6 | ***Thinking with Type*** (Ellen Lupton) | **Letter → Text → Grid.** Scale, contrast, alignment, and white space establish instant reading hierarchy. | Cap at **2 families** (`Playfair Display` italic emotional voice + `Inter` structural voice; `JetBrains Mono` strictly for quiet citations/reticles). Negative display tracking `-1.5% to -5.5% em`. |
| 7 | ***Grid Systems in Graphic Design*** (Josef Müller-Brockmann) | Modular grids + extreme scale contrast turn cluttered frames into unmistakable poster layouts. | Keep **one fixed anchor edge** per beat, reserve IG/YT UI safe zones, and give **scale contrast** (e.g., `16% H` hero numeral beside `7.5% H` body label) rather than slapping rounded cards around everything. |
| 8 | ***The Sound Effects Bible*** (Ric Viers, 2008) | **5 SFX categories:** Hard effects, Foley, Backgrounds/ambiences, Electronic, Sound design. **Layering adds a third dimension**; *wrong room/perspective breaks realism* (it doesn't have to be the literal object sound — just evoke it). | Replace naked single clicks with **layered recipes** (e.g., transient click + low body thud + short airy tail) and match room tone/reverb perspective to the plate (tight room on face, deeper tail on macro clock). |
| 9 | ***Storyworthy*** (Matthew Dicks) | Every story turns on a **5-second moment** of realization or transformation; **start with action**, **misdirect**, and **pause before the reveal**. | Cut greetings and slow intros. Drop directly into the turning point, build a deliberate expectation ("Head Fake"), pause `0.2–0.4s` (music hush), then reveal the 5-second shift. |
| 10 | ***Made to Stick*** (Chip & Dan Heath, 2007) | **SUCCESs:** **S**imple · **U**nexpected · **C**oncrete · **C**redible · **E**motional · **S**tories. | One core promise per Reel. Swap vague adjectives (*"crazy tech"*) for concrete, countable proof (*"100 dots, only 1 lights up"*, real dated headline screenshot). |

```mermaid
flowchart LR
  E["Emotion (51%)"] --> S["Story (23%)"]
  S --> R["Rhythm (10%)"]
  R --> T["Eye Trace (7%)"]
  T --> P["2D Plane (5%)"]
  P --> D["3D Space (4%)"]
```
*Walter Murch's Rule of Six — when rules collide, always sacrifice lower-priority continuity to protect Emotion and Story.*

---

## 2. Iconic Studios, Creators & Films Deconstructed

| Reference | Signature Technique | Steal This Principle (Never Copy Assets) |
|---|---|---|
| **Saul Bass** (*The Man with the Golden Arm*, *Psycho*, *Vertigo*) | **"Symbolize and summarize"** — reduce an entire film's tension into one stark graphic motif (jagged cutout arm, geometric bars) + active negative space where every frame stands alone as a poster. | Pick **one recurring visual metaphor** per video (for time/year-end: the brass escapement / calendar arc; for attention: a single lit card in a dark deck). Pause any hero frame — it must work as a poster. |
| **Kyle Cooper** (*Se7en*, 1995) | Tactile analog imperfection (scratched film, handwritten typography, aggressive cutting, Trent Reznor industrial bed) turns credits into psychological characterization. | Match **surface texture to story tone**: paper fibers, analog grain, and optical gate weave unite mismatched real phone clips + stock/AI plates into one tactile world. |
| **Apple *"Don't Blink"*** (Gretel, 2016 — 107s) | (1) **"Animating at the speed of perception"** (ultra-short copy cuts); (2) **"Animating the signified"** (words behave like their meaning); (3) **Time as a character** (deliberate pauses supply punchlines after relentless speed); (4) **XY restraint → single Z-space break** (2D flat almost all film so one Z-axis dive lands with surprise). | Don't slide text like "jelly beans on ice." Act out **1–2 key words per film** (e.g., `"split"` gets sliced; `"leverage"` widens tracking; `"heavier"` sags). Hold the whole Reel calm in 2D so **one** Z-space camera dive hits hard. |
| **Johnny Harris / Vox** | GeoLayers / Mapbox camera animated across **5 axes** (`latitude, longitude, zoom, bearing, pitch`), **masked pattern reveals** on borders/routes, slow continuous camera motion, **15 fps posterize-time / stepped textures**, and *mute-test legibility* (if you can follow it silently, it works). | Drive explanatory visual plates with **track-matte shape reveals** synced to narration + **one continuous slow camera move**; apply **subtle `12–15 fps` posterized frame hold** *only* on hand-drawn/paper overlay layers so they feel tactile against smooth 30fps video. |
| **Paddy Galloway** (3.3B Shorts views study) | **VVSA (Viewed vs. Swiped Away) of 70–90%** drives broad Shorts distribution; **under 60% VVSA collapses rapidly**. Immediate hook in the first `2s` retains **`+19%`** more viewers (2025 Zebracat data cited in industry breakdowns). | Kill greetings (*"Hey guys"*), slow fades, and buried leads. Frame `0` must be **already in motion** with an unmistakable visual question or bold contrast in `< 2.0s`. |
| **All 7 User-Shared Reels** (Downloaded & Audited) | `DgAGPGmkqoH` warm tungsten grade + AF reticle · `Dhh9a6PJKiM` cohesive bronze clockwork behind cutout · `Dgh0T2_KxNa` (`-14.1 LUFS`, `~24.2` soft hits/10s, 1 continuous shot, 98% obsidian + 2% single accent, single-word white pill caption, 4-step Dopamine Loop) · `DhUeccVgTyZ` cream `#F1EDE4` reset · `DhfsPB1tx6m` photoreal documentary scenes + italic serif · `Dhe12G7hv_s` raw conviction + unmodified receipts · `DhXcGoCBp4w` single lit focal point per beat. | Your house style **Warm Film Lab** already fuses these 7 principles (obsidian `#0B0D10` ↔ alabaster cream `#F1EDE4`, single accent **Signal Amber `#F5B041`** / **Terracotta `#C2591B`**, `Playfair Display` italic + `Inter` + quiet `JetBrains Mono`). |

---

## 3. Measured Frame-Math & Easing Library (`motionmaxxing` Corpus)

> Grounded directly in frame-sampled measurements of **4,288 distinct moves across 50 human-made pro moments** (`motion.md`, `motion.js`, `type.md`, `transitions.md`). *All frame numbers below are `@30fps` (`1f = 0.033s`, `6f = 0.20s`, `10f = 0.33s`, `12f = 0.40s`).*

### 3.1 The 12 Measured Pro Eases (Verbatim Math)

| Runtime Name | Shape (`% done @ 10/25/50/75%`) | Median Frames `@30` | Share of Corpus | Exact Formula (`t ∈ [0,1]`) | Use For |
|---|---|---|---|---|---|
| `cruise` | `10 / 25 / 50 / 75` | `9f` (`6–16`) | **18%** | `t` (linear) | Drifts, camera creeps, fades, counters |
| `glide` | `16 / 39 / 69 / 91` | `10f` (`7–18`) | **14%** | `1 - (1-t)^1.7` | All-purpose medium x/y/scale/blur |
| `softInOut` | `4 / 17 / 50 / 83` | `9f` (`6–16`) | **14%** | `t^1.42 / (t^1.42 + (1-t)^1.42)` | Opacity, blur, ground ramps, handle-driven counters |
| `softLand` | `30 / 59 / 85 / 95` | `12f` (`6–21`) | **9%** | `(1 - e^-3.41t) / (1 - e^-3.41)` | **Workhorse entry:** text rises, panels, cards (`85%` entries) |
| `gentleIn` | `1 / 6 / 24 / 55` | `9f` (`6–17`) | **9%** | `t^2.07` | Soft fade/blur exits, slow push into cut |
| `snapSettle` | `54 / 84 / 96 / 98` | `11f` (`6–29`) | **6%** | `(0.942(1-e^-t/0.118) + 0.058t) / N` | **Hero entries & CTAs** (`23%` of CTA moves!) |
| `whip` | `23 / 52 / 83 / 97` | `7–8f` (`8–21`) | **6%** | `1 - (1-t)^2.52` | Entry half of whip pan (peak speed `t≈0.25`) |
| `accelExit` | `0 / 3 / 16 / 47` | `13f` (`9–19`) | **5%** | `t^2.6` | **Leaving curve:** scale exits (`44%`), whips out |
| `crashOut` | `0 / 0 / 6 / 32` | `17f` (`11–31`) | **4%** | `t^3.97` | Hard camera pull-offs ending at cut |
| `popOver` | `10 / 46 / 96 / 108` | `15f` (`11–27`) | **2%** | damped spring `(c=2.67, ω=4.36)` | **88% of pro overshoots!** Late lean peaking **`1.08 @ t=0.72`** |
| `crashIn` | `91 / 118 / 110 / 103` | `10f` (`9–27`) | **1%** | `snapOver(2.0, 0.19, 0.218)` | Rare slams peaking `1.18 @ t=0.27` |
| `bounceHard` | `13 / 62 / 138 / 139` | `22f` (`11–28`) | `<1%` | damped spring `(c=1.34, ω=5.07)` | Maximum once-per-film reward (`1.48 @ t=0.62`) |

### 3.2 Hard Statistical Laws (Kill the "AI Template" Look)
1. **Landing decelerates (`58%` ease-out); leaving accelerates (`37%` ease-in; `49%` of scale exits, `63%` of blur exits).** Never ease-out exits across a cut — throw them out ending at peak speed.
2. **Median move durations `@30fps`:** Translate X/Y **`12f`** (`0.40s`) · Scale **`10f`** (`0.33s`) · Rotation **`11f`** (`0.37s`) · Blur **`7f`** (`0.23s`, median `5px`) · Opacity **`6f`** (`0.20s`, helper only — **3,392 transform entries vs 584 opacity fades!**).
3. **CTA speed halves:** CTA supporting moves run **`6f`** (`39%` snap curves, overshoot almost `0`, stagger widens to **`8f`**).
4. **Stagger is fast and uneven:** **`56%`** of sibling gaps are **`1f`**, median **`3f`**, overlap **`0.5×` move duration**. Metronomic uniform `0.1s` delays scream template; use uneven human gaps (e.g., `3, 2, 2, 2, 2f`).
5. **Overshoot budget:** Only **`8.8%`** of pro moves overshoot (`>3%`), and **`88%` of those peak late (`t=0.65–0.72`)**. Spend **one** visible physical spring reward per film.
6. **Arrival starts oversized (`1.4–5×`) and settles DOWN** (spend big scale once per film; end smaller). Avoid growing logos/hero marks from `scale: 0`.
7. **Whole-film motion band (`look.py`):** Human-made whole films average **`motion_mean_luma_diff = 6.8` (IQR `4.4 – 9.8`)**. Calm holds stay alive with `1–3 px/f` drift or `0.5–1%` creep (*no dead frame*), while **designed breaths (`0.6–1.5s`)** before payoffs create contrast.
8. **Three blur grammars — pick ONE per film:** (a) Directional per-element smear (`feGaussianBlur stdDeviation="20 0" → "4 0" → "0 0"` over `3f` + optional RGB split on word 1), (b) Crisp steps (zero smear even at `165 px/f`), or (c) Render-time 180° shutter blur (`8` subframes). Never mix smear + shutter blur + on-twos.
9. **Frame clocks:** Either smooth `30/60fps`, **on twos** (`Math.floor(frame/2)*2`), OR **`12fps` hand-drawn accent layer inside a smooth `30fps` world** (Vox tactile magic!).
10. **Text timing & voice lead (`sound-sync.md`):** Land key words **`0–2f` ahead** of spoken audio (`5f / 0.16s` ahead for wipes & brand reveals). Start transitions `3–6f` before the spoken line ends so the voice carries across the seam. **Word-reveal carrier decay** (`MOTION_PHILOSOPHY.md`): first word slides `360px`, tails decay `360 → 120 → 60 → 25 → 12px`.

### 3.3 High-Leverage Transition Menu (Zero Scene Crossfades)
| Situation | Best Transition (`transitions.md`) | Frame Math (`@30fps`) |
|---|---|---|
| Same world, new beat | **T1 Hard Cut on Motion + T2 Carried Object** | A exits accelerating (last `3–8f`), cut at peak velocity, B frame `0` already mid-move with matching carried object (`≤0.02` pos delta). |
| Dark ↔ Light ground flip | **T5 4-Frame Flat Grey Dip** or **T3 Effect Becomes Ground** | `30% → 65% → flat #7D7D7D (1f) → veiled dark → clear`, carrying motion + `1.5×` magnification across. Or let a bead/card grow `17×` to become the new ground. |
| Same subject, new distance | **T14 Scale Cut** or **T12 Snap Pull-Back** | One-frame snap `0.56–0.77×` + `softLand` `9–18f` tail, OR `2.46×` jump in 1f while peripherals drop to `0.65–1px` blur. |
| Content-heavy A → B | **T7 Feathered Wipe in B's Ground** | `0.31–0.42` feather, `0.56s`, **starts `0.16s` before A's voice ends** and finishes inside B's first `3f`. |
| Headline / Claim swap | **T8 Two Soft Masks** or **T19 Hard Replace** | Erase front leads reveal front by **`~0.10s`** (`3f` empty breath), or clip-wipe mid-glyph in `5f` accelerating. |
| Deep brand dive | **T11 Constant-Octave Dive Zoom** | Interpolate `log(scale)` (`1 → 21.9×` in `16f / 0.53s`), translate toward a *detail* (not frame center), 3 blank frames, next container zooms out `0.62s`. |
| Big story twist (MAX 1/film) | **Black Slam (`video-talkcraft`)** | Freeze camera 1 beat → impact hit → 1f hard out → incoming frame already mid-motion with 3-step decaying shake. |

---

## 4. Top 20 Motion Graphics Ideas to Steal (`video-talkcraft` 108-Card Library)

> Distilled from `taxonomy.md` & `cinematography.md` — **grouped by storytelling job**, none yet fully used in `Warm Film Lab v2`:

### Hooks & Kinetic Typography
1. **`word-slot-cycle`:** Anchor sentence stem left; dark rounded pill flips vertically every `0.7s` (`8f` move + `13f` hold) with `13%` ghost rows peeking top/bottom — killer for lists (*"AI replaced A / B / C / D"*).
2. **`lead-word-zoom-assemble`:** Word 1 owns center at `2.3×` (+6% push), then shrinks back (`12f`) while sliding left (`24f`) as trailing words slot in (`2f` fade).
3. **`title-demote-to-label` (G3 State Machine):** Headline resolves centered, holds `≥18f`, then smoothly shrinks to `0.4×` into the top-left corner while content builds underneath at frame `12` of the move — **zero dead gap**.
4. **`error-retype`:** Type wrong conventional wisdom, pause (`2` cursor blinks), fast-delete, retype the real contrarian take (*speed contrast = comedy/authority*).
5. **`behind-text-title`:** Oversized serif punchline rises *behind* your lower-half cutout; hold drifts the two layers in subtle counter-parallax for instant editorial 3D depth.

### Emphasis, Proof & Annotation
6. **`hand-drawn-ellipse`:** Counter-clockwise imperfect marker oval draws around one phrase on `12fps` posterized timing; **word punches 1 beat *after* the circle closes**.
7. **`converging-arrows`:** Two hand-drawn diagonal arrows race toward a key number (leaving breathing gap, never touching ink), then the number shifts to Signal Amber `#F5B041`.
8. **`strike-and-replace`:** Terracotta ink bar slashes through the old myth/stat while the corrected truth pushes up from the exact same baseline.
9. **`reticle-lock-on`:** Four L-brackets launch from off-screen edges, overshoot to `2.2× → 0.94× → 1.0×` onto a real article line/stat, flash briefly, and lock dead.
10. **`crash-zoom-punch`:** Hold full article screenshot `1s`, then `6f` ease-in slam straight to `2.3×` on the cited sentence with `5f` `-4.5%` recoil settle.

### Data & Visual Metaphors (`idea.md`)
11. **`unit-grid-proportion`:** `10×10 = 100` dots ripple in from center (`opacity + 0.8→1.0`, zero flying chaos); exact % fill terracotta/amber in reading order synced to counter (`"37 of 100 quit here"` > raw `"37%"` text!).
12. **`line-chart-story-draw`:** Trendline draws segment by segment across spoken inflection points, branching a **dashed counterfactual line** at the twist.
13. **`source-converge`:** 4 news source pills glide along bezier arcs into one synthesis pill (shrinking in final `25%`), pulse `+12%`, then center the takeaway.
14. **`chip-grid-single-select`:** Show 5 options → press flash `1f` → winning chip inverts dark (`5f` linear) while losers dim to `18%` locked in place → winning chip rises to explain *why*.

### Evidence Staging, Transitions & Camera
15. **`evidence-scroll-tour`:** Tall real webpage capture scrolls continuously; slows smoothly over the key paragraph with pre-baked highlight (`scroll speed = narrative pace`).
16. **`doc-park-left-pill-deal`:** Real report fills frame to prove authenticity, then parks left (`translateX -55%, scale 0.92`, showing `~35%` edge as persistent receipt) while 3 crisp takeaway pills deal right.
17. **`rack-focus-pair`:** Two layered evidence cards — front sharp, rear `blur(8px) brightness(0.6)` — rack focus shifts `0.7s` back-and-forth without deleting either card.
18. **`split-compare-slider`:** Before/After clip-path divider sweeps to `50%`, nudges, pulls to `8%`, returns — killer for *"Raw take vs Final edit"* or *"Old AI vs New AI"*.
19. **`stack-fan-out`:** Deck of 5 receipt photos opens into a `±24°` hand fan (`0.7s`) then flattens into an aligned row (`0.6s`).
20. **`line-carry-transition` (1× Signature/Film):** An underline drawn beneath Beat A's headline shoots off-frame right while the camera tracks its pen tip (`x≈640` pinned); at Beat B it turns 90° corners to **draw the frame enclosing Beat B's proof**.

---

## 5. Five-Layer Cinema Sound Architecture (Ric Viers + `sound-sync.md`)

> **Rule of restraint:** Pick **3–5 SFX families per film** and reuse them like typography — 15 random stock clips sound like a demo pack. **Pre-drop hush is louder than boosting volume.**

| Layer | Role | Treatment / Recipe | Target Level |
|---|---|---|---|
| **1. Voiceover (Hero)** | Carries story & drives cut frames | High-pass `80 Hz`, gentle de-ess, light warmth/presence EQ (`~3 kHz`), soft compression (`3:1`) so phone speakers cut cleanly | **Loudest sustained layer** (`-16 to -12 dBFS` peaks) |
| **2. Score / Groove** | Emotional momentum & BPM cut grid (`120 BPM = 15f@30`) | **Must span full cut** (zero silent tail); **fixed `9 dB` speech-envelope duck** (`80 ms` attack, `300 ms` release); **clear `-8 to -15 dB` for `0.2–0.5s` right before the big reveal** | Full in gaps, **`-9 dB` under speech**, `-6 to -10 dB` during reading |
| **3. Layered Hero Impacts** (Ric Viers) | `1–3` hand-picked payoff moments ONLY | **3-layer stack:** *(a) Transient* (crisp dry click/snap) + *(b) Body* (pitch-dropped thud/sub hit) + *(c) Tail* (filtered air burst/shimmer matched to plate space) | `-6 to -10 dBFS` vs VO peak |
| **4. Tactile Foley** | Makes SVG cards & marker strokes feel physical | Quiet paper rustle / shutter flick / muted pen scratch / dry UI toggle tick placed `0–2f` early (whooshes start `3–4f` before peak smear) | `-12 to -20 dB` vs VO peak |
| **5. Room / Space Bed** | Glues mismatched footage + graphics together | Subtle room tone / vinyl hiss / clock-tick texture spanning cuts so digital zero-silence gaps never sound fake | `-26 to -34 dB` |

**Master Bus Target:** **`-14 LUFS` integrated** (`±0.5`), **True Peak `≤ -1.0 dBTP`**, stereo & mono-folded checked. *(Note on your `v2` audio: Mixkit #132 `"Hazy After Hours"` uses the Mixkit Stock Music Free License — safe locally, never commit raw MP3s to public GitHub.)*

---

## 6. Verified Benchmark: `Warm Film Lab v1` → `v2` → Target `v3`

| Metric (`look.py` measured) | `Warm Film Lab v1` | `Warm Film Lab v2` (Current Approved) | Human Film Band | `Warm Film Lab v3` Target |
|---|---|---|---|---|
| **Mean Luma Motion** | `2.93 / 255` | **`3.74 / 255`** (+28%) | `4.4 – 9.8` (median `6.8`) | **`4.8 – 6.2 / 255`** (calm, legible, breathes!) |
| **Loudness / LRA / Peak** | `-13.8 LUFS` / `1.6 LU` / `-1.5 dBFS` | **`-13.5 LUFS` / `4.5 LU` / `-1.5 dBFS`** | `-14 LUFS` / `4–7 LU` / `≤ -1 dBTP` | **`-14.0 LUFS` / `5.5–6.5 LU` / `-1.2 dBTP`** |
| **End Hold / Anti-Slop** | `0.00s` (loop) / `G0,G2,G3 PASS` | **`0.00s` (loop) / `G0,G2,G3 PASS`, `15/15` lint** | `≤ 1.4s` hold / `0` slop | Keep `0.00s` seamless loop |
| **Proof-Card Cut Sync** | Within `±0.11s` | Rapid cuts `13.7–15.17s` drifted `0.99–1.83s` from strong onset | Tight `≤ 0.07s` (`±2f`) on hero flips | Snap card flips to **`120 BPM` (`15f / 0.50s`)** + tactile paper-shutter Foley |

```mermaid
flowchart TD
  A["Script: 5-Second Moment + Dopamine Loop + SUCCESs"] --> B["Voice Record (leave ~15% headroom!)"]
  B --> C["Whisper Word-Level Timings + Silence Trim"]
  C --> D["Pre-Color Script + Handoff Table (A last frame -> B first frame)"]
  D --> E["Motion Build: G1 Camera + G3 Demote + 12fps Drawn Accents"]
  E --> F["5-Layer Audio: VO + Ducked Groove + 0.3s Pre-Drop Hush + 3-Layer Hits"]
  F --> G["QA Gates: look.py + lint.mjs + Visual Sheet + Headphone Check"]
```

### Concrete `Warm Film Lab v3` Upgrade Checklist (Next Render)
1. **Motion Density (`3.74 → ~5.2`):** Keep **1 calm focal hero**, add **`G3` `title-demote-to-label`** transitions so headlines never just vanish, and weave **1× `line-carry-transition`** connecting the clockwork beat straight into the proof frame.
2. **Tactile Paper Layer (`12fps` on twos):** Posterize *only* SVG hand-drawn ovals (`hand-drawn-ellipse`), arrows (`converging-arrows`), and highlighter strokes at `12fps` against the smooth `30fps` camera — instant Vox handmade warmth!
3. **Act Flip Upgrade (`T5`):** Replace simple wipe into Cream Desk (`#F1EDE4`) with a **4-frame flat grey dip** (or `T7` feathered wipe starting `0.16s` before the spoken line ends) carrying the moving anchor at `1.5×`.
4. **Upgrade 2 Proof Mechanics:** Swap static card swap for **`doc-park-left-pill-deal`** on the main article receipt + **`unit-grid-proportion`** (100 dots) whenever a script states a ratio/percentage + **`error-retype`** or **`word-slot-cycle`** inside the Hook/Re-Hook.
5. **Tighten Audio Arc & Beat Sync:** Add **`0.30s` intentional music hush (`-12 dB`)** right before the `11.82s` drop; upgrade the drop to a **Ric Viers 3-layer impact** (dry snap + sub thump + air tail); put crisp, soft paper-flick Foley on each proof flip snapped to `120 BPM` (`0.50s = 15f`) multiples; verify **stereo + mono** peaks.
6. **Raw Capture Checklist (You):** Leave **~15% headroom above your hair/crown** when filming so cutouts never clip at `y=0`, keep eyes level with lens, and embrace a deliberate `0.5s` silent pause before your 5-second twist line!

---

## 7. Quick Links to Local Sources & Installed Tools
- Measured math: `motion.md` · `motion.js` · `type.md` · `transitions.md` · `sound-sync.md` · `idea.md`
- Recipe banks: `taxonomy.md` (108 cards) · `cinematography.md` · `MOTION_PHILOSOPHY.md`
- House style baseline: `HOUSE_STYLE_BLUEPRINT.md` · `render_house_style_v2.py` · `STYLE_CARD.md`
- Repo mirror: `MOTION_CODEX.md`
