"""Ping Real Meta Instagram Webhook Handler (`server/webhook.py`).

Supports:
  - GET /webhooks/instagram : Meta challenge verification (`hub.verify_token`)
  - POST /webhooks/instagram: HMAC-SHA256 `X-Hub-Signature-256` verification,
    live keyword matching against SQLite `ping` triggers, rotated anti-spam public
    replies + Graph API v21 DM dispatch (or dry-run log when token absent).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import random
import re
from typing import Any

import requests

from server import db


def verify_signature(raw_body: bytes, header_sig: str | None) -> bool:
    secret = os.getenv("META_APP_SECRET", "").strip()
    if not secret:
        # Allow local unconfigured testing; enforce strictly whenever META_APP_SECRET is set
        return True
    if not header_sig or not header_sig.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = header_sig.split("=", 1)[1].strip()
    return hmac.compare_digest(expected, provided)


def match_trigger(comment_text: str) -> dict[str, Any] | None:
    ping_cfg = db.get_kv("ping", {"triggers": []}) or {"triggers": []}
    low = (comment_text or "").lower()
    for trig in ping_cfg.get("triggers", []):
        if not trig.get("active", True):
            continue
        terms = [trig.get("keyword", "")] + list(trig.get("aliases") or [])
        for term in terms:
            t = term.strip().lower()
            if t and re.search(rf"\b{re.escape(t)}\b", low):
                replies = trig.get("public_replies") or ["Sent you a DM!"]
                return {
                    "keyword": trig["keyword"],
                    "public_reply": random.choice(replies),
                    "dm_message": trig.get("dm_message", ""),
                }
    return None


def _send_graph_replies(comment_id: str, public_reply: str, dm_message: str) -> tuple[bool, str]:
    token = os.getenv("IG_ACCESS_TOKEN", "").strip()
    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    if not token or not ig_user_id or not comment_id:
        return False, "dry_run"

    try:
        r1 = requests.post(
            f"https://graph.facebook.com/v21.0/{comment_id}/replies",
            data={"message": public_reply, "access_token": token},
            timeout=15,
        )
        r2 = requests.post(
            f"https://graph.facebook.com/v21.0/{ig_user_id}/messages",
            json={"recipient": {"comment_id": comment_id}, "message": {"text": dm_message}},
            params={"access_token": token},
            timeout=15,
        )
        ok = r1.ok and r2.ok
        return ok, "live_sent" if ok else f"live_error:{r1.status_code}/{r2.status_code}"
    except Exception as exc:
        return False, f"live_exception:{exc}"


def handle_webhook_payload(payload: dict[str, Any], event_type: str = "meta_webhook") -> list[dict[str, Any]]:
    processed = []
    entries = payload.get("entry") or []
    for entry in entries:
        for ch in entry.get("changes") or []:
            if ch.get("field") != "comments":
                continue
            val = ch.get("value") or {}
            cid = str(val.get("id") or "")
            text = str(val.get("text") or "").strip()
            if not text:
                continue
            hit = match_trigger(text)
            if not hit:
                db.log_ping(event_type, cid, text, None, None, None, "ignored")
                processed.append({"comment_id": cid, "matched": False})
                continue
            _, mode = _send_graph_replies(cid, hit["public_reply"], hit["dm_message"])
            db.log_ping(event_type, cid, text, hit["keyword"], hit["public_reply"], hit["dm_message"], mode)
            processed.append({
                "comment_id": cid,
                "matched": True,
                "keyword": hit["keyword"],
                "public_reply": hit["public_reply"],
                "mode": mode,
            })
    return processed
