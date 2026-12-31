# `05_daylight_cove` — Sunlit Daylight Cove Studio

- **Status:** `ACTIVE` (Approved by creator on `2026-12-31` from the `9.0s` cyclorama reset in `04_studio_cutout_motion`)
- **Core Thesis:** Shoot every talking-head take inside a **warm sunlit limestone photography cyclorama (`#F6F3EC → #E2D9C6`)** instead of dark gradients or boxed splits. Your AI-matted cutout glides smoothly across **Left / Center / Right studio marks** with a **physically reactive cast wall shadow**, paired with **matte-ink (`#141413`) editorial proof slabs**, **`#FFBE0B` amber highlights**, **`Playfair Display` italic headlines**, and **subtle Portra-inspired plaster grain + daylight window shafts**.

## Verified Palette (WCAG 2.2 AA/AAA)
| Role | Hex | Contrast | Usage |
|---|---|---|---|
| Sunlit Limestone Wall | `#F6F3EC` | — | Upper cyclorama plaster backdrop + soft top-right key falloff |
| Warm Cove Floor Curve | `#E2D9C6` | — | Bottom horizon bend grounding the speaker in physical space |
| Studio Hairline Stone | `#D0C7B8` | — | Hard-offset editorial card shadows + corner ticks |
| Matte Studio Ink | `#141413` | `16.8:1` on wall | Proof slabs, display headlines, caption pills, framing borders |
| Muted Gallery Meta | `#524E46` | `7.2:1` on wall | Top-right index labels, chapter stamps, hairline rules |
| Amber Highlight | `#FFBE0B` | `11.1:1` on `#141413` | Active spoken word, `365d` metric, `2027 →` CTA pill, progress bar |
| Claim Stamp Crimson | `#B53318` | `5.5:1` on wall | Tilted editorial stamp interrupts (`DEBUNKED`) |

## Typography (Local `@fontsource` — Zero CDN)
- **Hero Headlines:** `Playfair Display` (`700` bold & italic)
- **Card Copy & Stats:** `Inter` (`600`, `700`, `800`)
- **Gallery Meta, Timestamps & Captions:** `JetBrains Mono` (`500`, `700`)

## Signature Studio Mechanics
1. **Directional Cast Wall Shadow:** Soft Gaussian silhouette shadow shifts dynamically opposite the active softbox angle:
   - Speaker **Right** (`+155px`) → shadow falls **left-down** (`-28px, +16px`)
   - Speaker **Left** (`-155px`) → shadow falls **right-down** (`+28px, +16px`)
   - Speaker **Center** (`0px`) → balanced ambient contact halo (`0px, +14px`)
2. **Asymmetric Ping-Pong Choreography:** Speaker glides cleanly between marks (`smoothstep`) to make room for full-height editorial columns and rapid-fire proof cards (`tech → news → cricket → memes`) without ever crowding the face.
3. **Subtle Organic Cove Atmosphere:** Fine deterministic film grain (`±2.2` luma) + soft diagonal sunlit window gobo across the plaster wall, warming gently into golden hour on the finale beat.
4. **Matte-Ink Proof Slabs:** Solid `#141413` cards with hard limestone offset shadows (`12px 12px 0 #D0C7B8`) for instant daylight scroll-stopping contrast.
5. **High-Contrast Safe Captions:** Anchored at `y=1604` inside a compact `#141413` pill with `#FAF7F2` mono text and `#FFBE0B` active-word highlight (`>11:1` contrast, clear of chin and IG/YT bottom chrome).

## Cutout & Audio Engine
- **Segmentation:** `silueta.onnx` (`320×320` strided keyframes) → `600×600` Guided Filter (`r=4, eps=1.2e-3`) + `0.72` temporal EMA + lower-torso morphological closing (`15×15`) + foreground dilation spill decontamination (`11×11`).
- **Daylight Relight:** Clean neutral contrast lift (`(fg - 128) * 1.05 + 132`) with natural warmth — zero synthetic neon rims on bright stone!
- **Audio:** `highpass=f=85,afftdn=nf=-24`, `−16 LUFS` voice, `120ms` pre-cut J-cut whooshes, spring-synced pop accents, `−14 LUFS` final master (`48kHz` AAC `192k`, `+faststart`).

## Safe Zones (`1080×1920`)
- Editorial column (Right/Left split beats): `x = 54..526` or `x = 554..1026`, `y = 180..980`.
- Full-width centered proof stage: `x = 64..1016`, `y = 190..860`.
- Captions: `y = 1604` centered pill (never drops below `y = 1700`).
