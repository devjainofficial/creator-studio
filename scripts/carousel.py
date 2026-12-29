#!/usr/bin/env python3
"""carousel.py - Render 1080x1350 (4:5) branded Instagram carousels + ZIP bundle.

Uses Playwright + Chromium (no external API cost, works cleanly offline) and Python
stdlib `zipfile` to package PNG slides + `caption.txt` + `credits.txt` into a ready ZIP.

Usage:
    python3 scripts/carousel.py list
    python3 scripts/carousel.py render cr001 --out exports/cr001
    python3 scripts/carousel.py render cr001 --theme dark_terminal --out exports/cr001_dark
"""
import argparse
import html
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAROUSELS_PATH = ROOT / "data" / "carousels.json"

THEMES = {
    "cream_editorial": {
        "bg": "#F2F0E6",
        "surface": "#FFFFFF",
        "text": "#171717",
        "muted": "#5C594F",
        "accent": "#D96B43",
        "border": "#DDD8C8",
    },
    "dark_terminal": {
        "bg": "#0B0C10",
        "surface": "#141722",
        "text": "#F4F6FB",
        "muted": "#9AA3B8",
        "accent": "#4B74FF",
        "border": "#262B3D",
    },
}


def build_slide_html(carousel: dict, slide: dict, theme_name: str, total: int) -> str:
    t = THEMES.get(theme_name, THEMES["cream_editorial"])
    kicker = html.escape(slide.get("kicker", ""))
    headline = html.escape(slide.get("headline", ""))
    body = html.escape(slide.get("body", ""))
    footer = html.escape(slide.get("footer", f"{slide.get('index', 1)}/{total}"))
    credit = html.escape(carousel.get("source_credit", ""))
    idx = slide.get("index", 1)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1080px; height: 1350px; overflow: hidden;
    background: {t['bg']}; color: {t['text']};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 78px 82px 72px;
  }}
  .top {{ display: flex; justify-content: space-between; align-items: center; }}
  .kicker {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 24px; font-weight: 700; letter-spacing: 0.14em;
    color: {t['accent']}; text-transform: uppercase;
  }}
  .count {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 24px; font-weight: 700; color: {t['muted']};
    border: 2px solid {t['border']}; border-radius: 999px; padding: 10px 22px;
  }}
  .card {{
    background: {t['surface']}; border: 2px solid {t['border']};
    border-radius: 36px; padding: 72px 64px; margin: 40px 0;
    flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 38px;
  }}
  h1 {{
    font-size: 74px; line-height: 1.07; letter-spacing: -0.03em; font-weight: 800;
  }}
  p {{
    font-size: 38px; line-height: 1.42; color: {t['muted']}; font-weight: 500;
  }}
  .bar {{ height: 8px; width: 140px; border-radius: 999px; background: {t['accent']}; }}
  .bottom {{
    display: flex; justify-content: space-between; align-items: center; gap: 24px;
    font-size: 24px; font-weight: 600; color: {t['muted']};
  }}
  .credit {{ font-size: 20px; max-width: 68%; }}
  .cta {{ color: {t['accent']}; font-weight: 800; font-family: ui-monospace, monospace; white-space: nowrap; }}
</style>
</head>
<body>
  <div class="top">
    <div class="kicker">{kicker}</div>
    <div class="count">{idx}/{total}</div>
  </div>
  <main class="card">
    <div class="bar"></div>
    <h1>{headline}</h1>
    <p>{body}</p>
  </main>
  <div class="bottom">
    <div class="credit">{credit}</div>
    <div class="cta">{footer}</div>
  </div>
</body>
</html>"""


def render_carousel(carousel_id: str, out_dir: Path, theme_override: str | None = None) -> Path:
    data = json.loads(CAROUSELS_PATH.read_text(encoding="utf-8"))
    car = next((c for c in data.get("carousels", []) if c["id"] == carousel_id), None)
    if not car:
        sys.exit(f"Carousel '{carousel_id}' not found in data/carousels.json")

    theme_name = theme_override or car.get("theme", "cream_editorial")
    slides = car.get("slides", [])
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered_pngs = []

    chrome = Path("/usr/bin/google-chrome")
    launch_kwargs = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if chrome.exists():
        launch_kwargs["executable_path"] = str(chrome)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        for sl in slides:
            doc = build_slide_html(car, sl, theme_name, len(slides))
            page.set_content(doc, wait_until="load")
            png_path = out_dir / f"slide_{sl['index']:02d}.png"
            page.screenshot(path=str(png_path), type="png")
            rendered_pngs.append(png_path)
        browser.close()

    caption_txt = out_dir / "caption.txt"
    cap_content = car.get("caption", "") + "\n\n" + " ".join(car.get("hashtags", []))
    caption_txt.write_text(cap_content.strip() + "\n", encoding="utf-8")

    credits_txt = out_dir / "credits.txt"
    credits_txt.write_text((car.get("source_credit", "") or "Original content") + "\n", encoding="utf-8")

    zip_path = out_dir / f"{carousel_id}_{theme_name}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in [*rendered_pngs, caption_txt, credits_txt]:
            zf.write(f, arcname=f.name)

    print(json.dumps({
        "carousel_id": carousel_id,
        "theme": theme_name,
        "slides": len(rendered_pngs),
        "zip": str(zip_path),
        "size_kb": round(zip_path.stat().st_size / 1024, 1),
    }, indent=2))
    return zip_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Render 1080x1350 carousels to PNG + ZIP via Playwright")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p_r = sub.add_parser("render")
    p_r.add_argument("carousel_id")
    p_r.add_argument("--theme", choices=list(THEMES.keys()))
    p_r.add_argument("--out", default="exports/carousel")
    args = ap.parse_args()

    if args.cmd == "list":
        data = json.loads(CAROUSELS_PATH.read_text(encoding="utf-8"))
        for c in data.get("carousels", []):
            print(f"{c['id']}: {c['title']} ({len(c.get('slides', []))} slides · {c.get('theme')})")
    elif args.cmd == "render":
        render_carousel(args.carousel_id, Path(args.out), args.theme)


if __name__ == "__main__":
    main()
