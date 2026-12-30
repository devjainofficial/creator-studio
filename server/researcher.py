"""Kestrel Live Researcher (`server/researcher.py`).

Crawls real public tech/AI sources at $0 API cost:
  1. Hacker News Algolia Search API (fresh last-7-day high-score AI/dev launches)
  2. Public RSS/Atom feeds (TechCrunch AI, Ars Technica, The Verge)
  3. Optional `yt-dlp --flat-playlist -J` competitor YouTube channel outlier scan (reusing swipe.py logic)

Stores deduplicated real leads (with publisher, URL, date, score) in SQLite `research_radar`.
"""
from __future__ import annotations

import html
import re
import statistics
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import requests

from server import db

USER_AGENT = "CreatorStudioOS/1.0 (+https://github.com/devjainofficial/creator-studio)"
RSS_FEEDS = [
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab"),
]


def _slug_id(url: str, title: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "_", (title or url).lower()).strip("_")[:36]
    return f"lead_{clean}"


def fetch_hn_stories(query: str = "AI OR LLM OR developer OR agent", limit: int = 8) -> list[dict[str, Any]]:
    since_ts = int((datetime.now(timezone.utc) - timedelta(days=7)).timestamp())
    resp = requests.get(
        "https://hn.algolia.com/api/v1/search_by_date",
        params={
            "query": query,
            "tags": "story",
            "numericFilters": f"created_at_i>{since_ts},points>40",
            "hitsPerPage": limit * 2,
        },
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    )
    resp.raise_for_status()
    hits = resp.json().get("hits", [])
    items = []
    for h in hits:
        url = (h.get("url") or "").strip()
        title = (h.get("title") or "").strip()
        if not url or not title:
            continue
        pts = int(h.get("points") or 0)
        cmts = int(h.get("num_comments") or 0)
        host = urlparse(url).netloc.replace("www.", "")
        items.append({
            "id": _slug_id(url, title),
            "topic": title,
            "source": f"Hacker News → {host}",
            "date": (h.get("created_at") or db.today_iso())[:10],
            "url": url,
            "summary": f"{pts} HN points · {cmts} comments on {host}.",
            "score": pts + cmts * 2,
            "multiple": round(max(1.0, pts / 50.0), 1),
            "hook_formula": "News-Urgency + Proof",
            "status": "DISCOVERED",
        })
    items.sort(key=lambda x: x["score"], reverse=True)
    return items[:limit]


def fetch_rss_stories(limit_per_feed: int = 3) -> list[dict[str, Any]]:
    out = []
    for pub, feed_url in RSS_FEEDS:
        try:
            r = requests.get(feed_url, headers={"User-Agent": USER_AGENT}, timeout=12)
            r.raise_for_status()
            root = ET.fromstring(r.content)
            entries = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
            count = 0
            for el in entries:
                title_el = el.find("title")
                if title_el is None:
                    title_el = el.find("{http://www.w3.org/2005/Atom}title")
                link_el = el.find("link")
                if link_el is None:
                    link_el = el.find("{http://www.w3.org/2005/Atom}link")
                desc_el = el.find("description")
                if desc_el is None:
                    desc_el = el.find("{http://www.w3.org/2005/Atom}summary")
                title = html.unescape((title_el.text or "").strip()) if title_el is not None else ""
                url = ""
                if link_el is not None:
                    url = (link_el.attrib.get("href") or link_el.text or "").strip()
                desc = html.unescape(re.sub(r"<[^>]+>", " ", (desc_el.text or ""))) if desc_el is not None else ""
                desc = re.sub(r"\s+", " ", desc).strip()[:180]
                if not title or not url:
                    continue
                out.append({
                    "id": _slug_id(url, title),
                    "topic": title,
                    "source": pub,
                    "date": db.today_iso(),
                    "url": url,
                    "summary": desc,
                    "score": 80,
                    "multiple": None,
                    "hook_formula": "News-Urgency",
                    "status": "DISCOVERED",
                })
                count += 1
                if count >= limit_per_feed:
                    break
        except Exception:
            continue
    return out


def scan_youtube_channel_outliers(channel_url: str, min_multiple: float = 1.8, max_items: int = 25) -> list[dict[str, Any]]:
    """Run yt-dlp metadata-only scan on a public YouTube channel/playlist to compute real view multiples."""
    import yt_dlp

    opts = {"quiet": True, "extract_flat": True, "playlistend": max_items, "no_warnings": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(channel_url, download=False)
    entries = [e for e in (info.get("entries") or []) if e and e.get("title") and e.get("view_count")]
    if not entries:
        return []
    views = [float(e["view_count"]) for e in entries]
    med = max(1.0, statistics.median(views))
    ch_name = info.get("channel") or info.get("uploader") or info.get("title") or "YouTube"
    results = []
    for e in entries:
        mult = round(float(e["view_count"]) / med, 2)
        if mult >= min_multiple:
            vid = e.get("id") or ""
            url = e.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else "")
            if url and not url.startswith("http"):
                url = f"https://www.youtube.com/watch?v={url}"
            results.append({
                "id": _slug_id(url, e["title"]),
                "topic": e["title"],
                "source": f"YT Outlier · {ch_name}",
                "date": db.today_iso(),
                "url": url,
                "summary": f"{int(e['view_count']):,} views vs channel median {int(med):,} ({mult}×).",
                "score": int(mult * 100),
                "multiple": mult,
                "hook_formula": "Channel Outlier",
                "status": "DISCOVERED",
            })
    results.sort(key=lambda x: x["multiple"] or 0, reverse=True)
    return results


def run_live_research(query: str = "AI", channel_url: str | None = None) -> dict[str, Any]:
    radar = db.get_kv("research_radar", {"schema_version": 1, "outliers": []}) or {"outliers": []}
    existing_urls = {o.get("url") for o in radar.get("outliers", []) if o.get("url")}
    added = []
    sources_checked = []

    try:
        hn = fetch_hn_stories(query=query or "AI", limit=8)
        sources_checked.append(f"HN ({len(hn)})")
        for it in hn:
            if it["url"] not in existing_urls:
                added.append(it)
                existing_urls.add(it["url"])
    except Exception as exc:
        sources_checked.append(f"HN error: {exc}")

    rss = fetch_rss_stories(limit_per_feed=3)
    sources_checked.append(f"RSS ({len(rss)})")
    for it in rss:
        if it["url"] not in existing_urls:
            added.append(it)
            existing_urls.add(it["url"])

    if channel_url and channel_url.strip():
        try:
            yt = scan_youtube_channel_outliers(channel_url.strip())
            sources_checked.append(f"YT outliers ({len(yt)})")
            for it in yt:
                if it["url"] not in existing_urls:
                    added.append(it)
                    existing_urls.add(it["url"])
        except Exception as exc:
            sources_checked.append(f"YT error: {exc}")

    # Keep newest discovered + prior scripted leads (max 40)
    radar["outliers"] = (added + radar.get("outliers", []))[:40]
    radar["updated_at"] = db.today_iso()
    db.set_kv("research_radar", radar)
    return {
        "added_count": len(added),
        "total_leads": len(radar["outliers"]),
        "sources_checked": sources_checked,
        "top_added": added[:5],
    }
