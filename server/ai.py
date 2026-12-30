"""AI Router (`server/ai.py`): Zero-key deterministic Hinglish engine + optional Gemini API upgrade.

- When `GEMINI_API_KEY` is NOT set: uses zero-key structured synthesis grounded in the
  real fetched article/topic metadata, `prompts/voice_profile.md`, and `data/brain.json`.
- When `GEMINI_API_KEY` IS set: uses the official `google-genai` SDK (`client.interactions.create`
  with `model="gemini-helium"`) for richer Hinglish scripting, carousels, and Ask Studio Q&A.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from server import db


def gemini_enabled() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def _call_gemini(prompt: str, system: str = "") -> str:
    from google import genai

    client = genai.Client()
    full_input = f"{system}\n\n{prompt}".strip() if system else prompt
    interaction = client.interactions.create(
        model="gemini-helium",
        input=full_input,
    )
    return (interaction.output_text or "").strip()


def _extract_json(raw: str) -> dict[str, Any] | None:
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    candidate = m.group(1).strip() if m else raw.strip()
    try:
        return json.loads(candidate)
    except Exception:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(candidate[start : end + 1])
            except Exception:
                return None
    return None


def _clean_text(s: str, limit: int = 180) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def _extract_keyword(title: str) -> str:
    words = [re.sub(r"[^A-Za-z]", "", w).upper() for w in title.split()]
    stop = {"THE", "AND", "FOR", "WITH", "FROM", "THAT", "THIS", "YOUR", "INTO", "OVER", "SHOW", "HOW", "WHY", "NEW", "ABOUT", "AFTER"}
    for w in words:
        if len(w) >= 4 and w not in stop:
            return w[:12]
    return "TECH"


def generate_episode_draft(lead: dict[str, Any], mode: str = "faceless") -> dict[str, Any]:
    """Generate a zero-slop structured episode draft from a researched lead."""
    brain = db.get_kv("brain", {}) or {}
    title = _clean_text(lead.get("topic") or lead.get("title") or "Latest AI Update", 90)
    url = (lead.get("url") or "").strip()
    publisher = _clean_text(lead.get("source") or "News Source", 60)
    date_str = (lead.get("date") or db.today_iso())[:10]
    summary = _clean_text(lead.get("summary") or "", 260)
    kw = _extract_keyword(title)
    ep_id = db.next_episode_id("ep")

    if gemini_enabled():
        try:
            prompt = (
                f"Write a tight 32-second Hinglish (Roman script + English tech terms) short-form Reel script "
                f"for this verified news item. NO banned AI-slop words (delve, unlock, unleash, game-changer, leverage, seamlessly). "
                f"Short punchy lines (8-14 words each). Keep all numbers factual to the input — do NOT invent metrics.\n\n"
                f"Title: {title}\nPublisher: {publisher}\nDate: {date_str}\nURL: {url}\nSummary: {summary}\n"
                f"Brain learned lessons: {json.dumps(brain.get('learned', [])[:4])}\n"
                f"Brain rejects to avoid: {json.dumps(brain.get('rejects', [])[:4])}\n\n"
                f"Return STRICT JSON with keys: title, hooks (3 strings), script (list of {{t, line, cue}} 5-6 beats starting at 00:00–00:03), "
                f"ig_caption, ig_hashtags (4 tags), yt_title (<=60 chars), yt_description, yt_tags (4 strings), pinned_comment."
            )
            data = _extract_json(_call_gemini(prompt))
            if data and isinstance(data.get("script"), list) and data["script"]:
                return _assemble_episode(ep_id, lead, mode, data, kw, "gemini-helium")
        except Exception as exc:
            print(f"[ai] Gemini fallback to zero-key template: {exc}")

    # Zero-key deterministic factual Hinglish generator (zero invented stats!)
    short_t = title if len(title) <= 52 else title[:49].rsplit(" ", 1)[0] + "..."
    detail_line = (
        f"Report ke hisaab se: {summary[:110]}."
        if summary
        else f"{publisher} par yeh update {date_str} ko live hua — source screen par hai."
    )
    yt_title = f"{title[:48].strip()} #Shorts"
    if len(yt_title) > 65:
        yt_title = f"{title[:42].rsplit(' ', 1)[0]} #Shorts"

    data = {
        "title": title,
        "hooks": [
            f"{short_t} — seedha update ({date_str} · IG/YT)",
            f"Developers ke liye bada shift: {short_t} (News-Urgency · IG)",
            f"Kya {kw.title()} sach mein workflow badlega? Proof dekho (Question · YT)",
        ],
        "script": [
            {
                "t": "00:00–00:05",
                "line": f"Abhi ek fresh tech update aaya hai: {short_t}.",
                "cue": f"Hook card: headline \"{short_t}\" + pill \"{date_str}\"",
            },
            {
                "t": "00:05–00:13",
                "line": detail_line,
                "cue": f"Live webpage capture of {publisher} with Source badge",
            },
            {
                "t": "00:13–00:21",
                "line": f"Simple baat ye hai: agar tum AI ya software build karte ho, {kw.title()} par nazar rakhna padega.",
                "cue": "Split proof card + animated accent underline",
            },
            {
                "t": "00:21–00:27",
                "line": "Hype pe blind trust mat karo — official link padh ke khud test karo.",
                "cue": "Dark/Cream emphasis card: TEST FIRST, HYPE LATER",
            },
            {
                "t": "00:27–00:32",
                "line": f"Comment {kw} agar exact source link chahiye.",
                "cue": f"CTA card + IG comment pill \"{kw}\"",
            },
        ],
        "ig_caption": (
            f"{title}\n\n"
            f"{summary + chr(10) + chr(10) if summary else ''}"
            f"Source: {publisher} ({date_str}).\n\n"
            f"Comment \"{kw}\" agar direct link DM mein chahiye."
        ),
        "ig_hashtags": ["#TechNewsIndia", "#AIUpdates", "#DevIndia", f"#{kw.title()}"],
        "yt_title": yt_title,
        "yt_description": f"{title}\n\nSource: {publisher} ({date_str}) — {url}\n\n#Shorts #TechNewsIndia #AI",
        "yt_tags": [kw.lower(), "tech news india", "ai updates", "hinglish tech"],
        "pinned_comment": f"Tumhara take kya hai is {kw.title()} update par — real shift ya hype?",
    }
    return _assemble_episode(ep_id, lead, mode, data, kw, "zero-key-engine")


def _assemble_episode(ep_id: str, lead: dict[str, Any], mode: str, d: dict[str, Any], kw: str, engine: str) -> dict[str, Any]:
    url = (lead.get("url") or "").strip()
    publisher = _clean_text(lead.get("source") or "Source", 60)
    date_str = (lead.get("date") or db.today_iso())[:10]
    ref = "02_cream_split_broll" if url else "01_dark_terminal_bento"
    words = sum(len((s.get("line") or "").split()) for s in d["script"])
    return {
        "id": ep_id,
        "title": d["title"],
        "pillar": "Breaking Tech News" if url else "AI Workflows",
        "mode": mode,
        "stage": "SCRIPTED",
        "duration": f"~{max(20, round(words / 2.4))}s ({words} words)",
        "reference": ref,
        "created_at": db.today_iso(),
        "scheduled_for": f"{db.today_iso()}T19:30:00+05:30",
        "platforms": ["instagram", "youtube"],
        "generated_by": engine,
        "cta_keyword": kw,
        "sources": [{"publisher": publisher, "date": date_str, "url": url}] if url else [],
        "credits": [{"label": f"Source: {publisher}", "url": url}] if url else [],
        "hooks": d["hooks"],
        "script": d["script"],
        "instagram": {
            "caption": d["ig_caption"],
            "hashtags": d["ig_hashtags"][:5],
        },
        "youtube": {
            "title": d["yt_title"],
            "description": d["yt_description"],
            "tags": d["yt_tags"],
            "pinned_comment": d["pinned_comment"],
        },
        "approval": {"status": "pending", "note": f"Auto-drafted by Quill ({engine}). Render MP4 & review.", "decided_at": None},
        "chief_qa": None,
        "media_url": None,
        "contact_sheet_url": None,
        "export_file": None,
        "metrics": None,
    }


def generate_carousel_from_topic(topic: str, credit: str = "", url: str = "", theme: str = "cream_editorial") -> dict[str, Any]:
    """Generate a real 6-slide carousel deck from any topic string or article."""
    topic = _clean_text(topic, 100)
    cars = db.get_kv("carousels", {"schema_version": 1, "carousels": []}) or {"carousels": []}
    cid = f"cr{len(cars.get('carousels', [])) + 1:03d}"
    kw = _extract_keyword(topic)

    if gemini_enabled():
        try:
            prompt = (
                f"Create a 6-slide Instagram carousel (4:5) in crisp Hinglish (Roman script + English tech terms) about:\n"
                f"Topic: {topic}\nCredit: {credit}\nURL: {url}\n"
                f"Do NOT invent statistics or use AI-slop words. Return STRICT JSON with keys: "
                f"slides (list of 6 {{index, kicker, headline, body, footer}}), caption, hashtags (4 tags)."
            )
            data = _extract_json(_call_gemini(prompt))
            if data and isinstance(data.get("slides"), list) and len(data["slides"]) == 6:
                deck = {
                    "id": cid, "title": topic, "theme": theme, "aspect": "4:5", "width": 1080, "height": 1350,
                    "stage": "READY", "source_credit": credit or (f"Source: {url}" if url else "Original breakdown"),
                    "caption": data.get("caption", topic), "hashtags": data.get("hashtags", ["#TechIndia", "#AI"])[:5],
                    "slides": data["slides"], "generated_by": "gemini-helium",
                }
                cars.setdefault("carousels", []).insert(0, deck)
                cars["updated_at"] = db.today_iso()
                db.set_kv("carousels", cars)
                return deck
        except Exception as exc:
            print(f"[ai] Gemini carousel fallback: {exc}")

    deck = {
        "id": cid, "title": topic, "theme": theme, "aspect": "4:5", "width": 1080, "height": 1350,
        "stage": "DRAFT",
        "source_credit": credit or (f"Source: {url}" if url else "Creator Studio OS · Hinglish Breakdown"),
        "caption": f"{topic}\n\nSwipe through all 6 slides for the crisp breakdown.\n\nComment \"{kw}\" for the full resource link.",
        "hashtags": ["#TechNewsIndia", "#AIUpdates", "#DevIndia", f"#{kw.title()}"],
        "generated_by": "zero-key-engine",
        "slides": [
            {"index": 1, "kicker": "UPDATE", "headline": topic, "body": "Swipe karo — bina hype aur fluff ke seedha breakdown.", "footer": "Swipe 1/6 →"},
            {"index": 2, "kicker": "WHY IT MATTERS", "headline": "Kyun log is par baat kar rahe hain?", "body": "Har update news nahi hota. Dekhte hain kya actually change ho raha hai builders ke liye.", "footer": "2/6"},
            {"index": 3, "kicker": "KEY SHIFT", "headline": "Purana tareeka vs naya workflow", "body": "Manual steps aur bottlenecks replace karne par asli leverage milta hai — sirf buzzwords se nahi.", "footer": "3/6"},
            {"index": 4, "kicker": "HOW TO TEST", "headline": "Aaj 15 minute mein khud check karo", "body": "Official docs/source kholo, ek chhota real task run karo, aur time compare karo.", "footer": "4/6"},
            {"index": 5, "kicker": "THE CATCH", "headline": "Free lunch nahi hota.", "body": "Cost, rate limits, privacy, aur maintenance hamesha pehle calculate karo.", "footer": "5/6"},
            {"index": 6, "kicker": "YOUR TAKE", "headline": f"Comment {kw} & drop your verdict.", "body": "Save karo taaki next build session mein kaam aaye.", "footer": "6/6 · Save"},
        ],
    }
    cars.setdefault("carousels", []).insert(0, deck)
    cars["updated_at"] = db.today_iso()
    db.set_kv("carousels", cars)
    return deck


def answer_ask(query: str, context_summary: str) -> str:
    """Answer free-form Ask Studio questions using Gemini if configured, else clear routing reply."""
    if gemini_enabled():
        try:
            return _call_gemini(
                f"Context:\n{context_summary}\n\nUser ask: {query}",
                system="You are Katran/Creator Studio OS assistant for an Indian Hinglish tech creator. Be concise, practical, zero fluff.",
            )
        except Exception as exc:
            return f"Gemini call failed ({exc}). Running zero-key routing instead."
    return ""
