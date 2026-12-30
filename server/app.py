"""Creator Studio OS — Full-Stack FastAPI Server (`server/app.py`).

Run locally or in Docker:
    python3 -m uvicorn server.app:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import io
import json
import os
import re
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from server import ai, chief_media_qa, db, publisher, webhook, worker

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
MEDIA_DIR = ROOT / "media"
UPLOAD_DIR = MEDIA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    worker.start_scheduler()
    yield


app = FastAPI(title="Creator Studio OS API", version="2.0.0", lifespan=lifespan)


class ResearchReq(BaseModel):
    query: str = "AI"
    channel_url: str | None = None


class BatchReq(BaseModel):
    query: str = "AI"
    voice: str = "en-IN-PrabhatNeural"


class RenderReq(BaseModel):
    voice: str = "en-IN-PrabhatNeural"


class DecisionReq(BaseModel):
    note: str = "Approved in Creator Studio OS"
    reason: str = ""


class PublishReq(BaseModel):
    platform: str = "instagram"
    public_video_url: str | None = None
    live: bool = False


class AskReq(BaseModel):
    query: str


class CarouselNewReq(BaseModel):
    title: str
    credit: str = ""
    url: str = ""
    theme: str = "cream_editorial"


class CarouselUpdateReq(BaseModel):
    deck: dict[str, Any]


class BrainLessonReq(BaseModel):
    note: str
    source: str = "studio-server"


class BrainRuleReq(BaseModel):
    label: str
    owner: str = "Chief"
    severity: str = "warn"


class AutopilotPatchReq(BaseModel):
    instagram_autopilot_enabled: bool | None = None
    paused: bool | None = None
    schedule_slots: list[dict[str, Any]] | None = None


class PingTriggerReq(BaseModel):
    keyword: str
    link: str
    dm_message: str
    aliases: list[str] = []


class PingTestReq(BaseModel):
    comment: str
    comment_id: str = "test_comment_001"


class MetricReq(BaseModel):
    episode_id: str
    platform: str
    views: int = 0
    hold_3s: float = 0.0
    avg_pct: float = 0.0
    saves: int = 0
    shares: int = 0
    date: str | None = None
    lesson: str = ""


class ClipUrlReq(BaseModel):
    url: str
    transcript_text: str | None = None
    max_clips: int = 2


@app.get("/api/health")
def api_health():
    return {
        "ok": True,
        "mode": "server",
        "db_path": str(db.DB_PATH),
        "integrations": publisher.integration_status(),
        "ai_engine": "gemini-helium" if ai.gemini_enabled() else "zero-key-engine",
    }


@app.get("/api/state")
def api_state():
    return {
        "mode": "server",
        "integrations": publisher.integration_status(),
        "ai_engine": "gemini-helium" if ai.gemini_enabled() else "zero-key-engine",
        "pipeline": {
            "schema_version": 2,
            "channel": db.get_kv("channel", {}),
            "updated_at": db.today_iso(),
            "episodes": db.list_episodes(),
        },
        "brain": db.get_kv("brain", {}),
        "autopilot": db.get_kv("autopilot", {}),
        "carousels": db.get_kv("carousels", {"carousels": []}),
        "ping": db.get_kv("ping", {"triggers": []}),
        "clip_queue": db.get_kv("clip_queue", {"clips": [], "auto_edit_jobs": []}),
        "research_radar": db.get_kv("research_radar", {"outliers": []}),
        "analytics_log": db.get_kv("analytics_log", {"entries": []}),
        "registry": db.get_kv("registry", {"references": []}),
        "jobs": db.list_jobs(20),
        "ping_logs": db.list_ping_logs(30),
        "publish_logs": db.list_publish_logs(20),
    }


@app.get("/api/jobs")
def api_jobs():
    return {"jobs": db.list_jobs(30)}


@app.get("/api/jobs/{job_id}")
def api_job_detail(job_id: str):
    j = db.get_job(job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    return j


@app.post("/api/research/run")
def api_research_run(req: ResearchReq):
    return worker.queue_research(query=req.query, channel_url=req.channel_url)


@app.post("/api/batch/run")
def api_batch_run(req: BatchReq):
    return worker.queue_autonomous_batch(query=req.query, voice=req.voice)


@app.post("/api/research/draft/{lead_id}")
def api_draft_from_lead(lead_id: str, mode: str = "faceless"):
    radar = db.get_kv("research_radar", {"outliers": []}) or {"outliers": []}
    lead = next((o for o in radar.get("outliers", []) if o.get("id") == lead_id), None)
    if not lead:
        raise HTTPException(404, "Lead not found")
    ep = ai.generate_episode_draft(lead, mode=mode)
    db.upsert_episode(ep)
    lead["status"] = f"DRAFTED ({ep['id']})"
    db.set_kv("research_radar", radar)
    return ep


@app.post("/api/episodes/{ep_id}/render")
def api_render_episode(ep_id: str, req: RenderReq):
    if not db.get_episode(ep_id):
        raise HTTPException(404, "Episode not found")
    return worker.queue_render_reel(ep_id, voice=req.voice)


@app.post("/api/episodes/{ep_id}/qa")
def api_qa_episode(ep_id: str):
    ep = db.get_episode(ep_id)
    if not ep:
        raise HTTPException(404, "Episode not found")
    reg = db.get_kv("registry", {"references": []}) or {"references": []}
    valid_refs = {r["id"] for r in reg.get("references", [])}
    vp = Path(ep["video_path"]) if ep.get("video_path") else None
    qa = chief_media_qa.full_qa(ep, valid_refs, vp if (vp and vp.exists()) else None)
    ep["chief_qa"] = qa
    if qa.get("contact_sheet_url"):
        ep["contact_sheet_url"] = qa["contact_sheet_url"]
    db.upsert_episode(ep)
    return qa


@app.post("/api/episodes/{ep_id}/approve")
def api_approve_episode(ep_id: str, req: DecisionReq):
    ep = db.get_episode(ep_id)
    if not ep:
        raise HTTPException(404, "Episode not found")
    ep["approval"] = {"status": "approved", "note": req.note, "decided_at": db.now_iso()}
    if ep.get("stage") in ("READY", "EDITED", "SCRIPTED"):
        ep["stage"] = "SCHEDULED"
    db.upsert_episode(ep)
    auto = db.get_kv("autopilot", {}) or {}
    auto["approval_streak"] = int(auto.get("approval_streak", 0)) + 1
    auto.setdefault("approval_log", []).insert(0, {"at": db.now_iso(), "episode_id": ep_id, "decision": "approved", "note": req.note})
    db.set_kv("autopilot", auto)
    return {"episode": ep, "autopilot": auto}


@app.post("/api/episodes/{ep_id}/reject")
def api_reject_episode(ep_id: str, req: DecisionReq):
    ep = db.get_episode(ep_id)
    if not ep:
        raise HTTPException(404, "Episode not found")
    reason = req.reason.strip() or "Needs tighter hook/pacing"
    ep["approval"] = {"status": "rejected", "note": reason, "decided_at": db.now_iso()}
    db.upsert_episode(ep)
    auto = db.get_kv("autopilot", {}) or {}
    auto["approval_streak"] = 0
    auto["instagram_autopilot_enabled"] = False
    auto.setdefault("approval_log", []).insert(0, {"at": db.now_iso(), "episode_id": ep_id, "decision": "rejected", "note": reason})
    db.set_kv("autopilot", auto)
    brain = db.get_kv("brain", {}) or {}
    brain.setdefault("rejects", []).insert(0, {"date": db.today_iso(), "episode_id": ep_id, "reason": reason})
    db.set_kv("brain", brain)
    return {"episode": ep, "autopilot": auto, "brain": brain}


@app.post("/api/episodes/{ep_id}/publish")
def api_publish_episode(ep_id: str, req: PublishReq):
    ep = db.get_episode(ep_id)
    if not ep:
        raise HTTPException(404, "Episode not found")
    if req.platform == "youtube" and (ep.get("approval") or {}).get("status") != "approved":
        raise HTTPException(400, "Safety rule: YouTube Shorts always require approval first.")
    res = publisher.publish_episode(ep, req.platform, public_video_url=req.public_video_url, live=req.live)
    return res


@app.post("/api/auto-edit/upload")
async def api_auto_edit_upload(file: UploadFile = File(...), title: str = Form(""), ep_id: str = Form("")):
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename or "upload.mp4")
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:6]}_{safe_name}"
    dest.write_bytes(await file.read())
    return worker.queue_auto_edit(dest, title=title, ep_id=ep_id or None)


@app.post("/api/clips/url")
def api_clips_url(req: ClipUrlReq):
    return worker.queue_clip_video(None, req.url, req.transcript_text, max_clips=max(1, min(4, req.max_clips)))


@app.post("/api/clips/upload")
async def api_clips_upload(file: UploadFile = File(...), transcript_text: str = Form(""), max_clips: int = Form(2)):
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename or "podcast.mp4")
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:6]}_{safe_name}"
    dest.write_bytes(await file.read())
    return worker.queue_clip_video(dest, None, transcript_text or None, max_clips=max(1, min(4, max_clips)))


@app.post("/api/carousels/generate")
def api_carousel_generate(req: CarouselNewReq):
    deck = ai.generate_carousel_from_topic(req.title, credit=req.credit, url=req.url, theme=req.theme)
    job = worker.queue_render_carousel(deck["id"], theme=req.theme)
    return {"deck": deck, "job": job}


@app.put("/api/carousels/{cid}")
def api_carousel_update(cid: str, req: CarouselUpdateReq):
    cars = db.get_kv("carousels", {"carousels": []}) or {"carousels": []}
    for i, c in enumerate(cars.get("carousels", [])):
        if c["id"] == cid:
            cars["carousels"][i] = req.deck
            db.set_kv("carousels", cars)
            return req.deck
    raise HTTPException(404, "Carousel not found")


@app.post("/api/carousels/{cid}/render")
def api_carousel_render(cid: str, theme: str | None = None):
    return worker.queue_render_carousel(cid, theme=theme)


@app.patch("/api/autopilot")
def api_autopilot_patch(req: AutopilotPatchReq):
    auto = db.get_kv("autopilot", {}) or {}
    if req.instagram_autopilot_enabled is True:
        streak = int(auto.get("approval_streak", 0))
        need = int(auto.get("unlock_threshold", 10))
        if streak < need:
            raise HTTPException(400, f"LOCKED: Instagram Autopilot requires {need} consecutive approvals (current {streak}/{need}).")
        auto["instagram_autopilot_enabled"] = True
    elif req.instagram_autopilot_enabled is False:
        auto["instagram_autopilot_enabled"] = False
    if req.paused is not None:
        auto["paused"] = req.paused
    if req.schedule_slots is not None:
        auto["schedule_slots"] = req.schedule_slots
    auto["youtube_autopilot_allowed"] = False
    db.set_kv("autopilot", auto)
    return auto


@app.post("/api/brain/lesson")
def api_brain_lesson(req: BrainLessonReq):
    brain = db.get_kv("brain", {}) or {}
    entry = {"date": db.today_iso(), "source": req.source, "note": req.note.strip()}
    brain.setdefault("learned", []).insert(0, entry)
    db.set_kv("brain", brain)
    return brain


@app.post("/api/brain/rule")
def api_brain_rule(req: BrainRuleReq):
    brain = db.get_kv("brain", {}) or {}
    brain.setdefault("rules", []).append({
        "id": f"rule_{uuid.uuid4().hex[:8]}",
        "label": req.label.strip(),
        "owner": req.owner,
        "severity": "blocker" if req.severity == "blocker" else "warn",
    })
    db.set_kv("brain", brain)
    return brain


@app.post("/api/ping/trigger")
def api_ping_add(req: PingTriggerReq):
    ping = db.get_kv("ping", {"triggers": []}) or {"triggers": []}
    kw = req.keyword.strip().upper()
    ping.setdefault("triggers", []).append({
        "id": f"trig_{uuid.uuid4().hex[:8]}",
        "keyword": kw,
        "aliases": [a.lower() for a in req.aliases],
        "active": True,
        "public_replies": [f"Bhej diya DM mein! Check karo ({kw})", "Sent — check your DMs!"],
        "dm_message": req.dm_message.strip(),
        "link": req.link.strip(),
    })
    db.set_kv("ping", ping)
    return ping


@app.patch("/api/ping/triggers/{idx}")
def api_ping_toggle(idx: int, active: bool = Query(...)):
    ping = db.get_kv("ping", {"triggers": []}) or {"triggers": []}
    trigs = ping.get("triggers", [])
    if idx < 0 or idx >= len(trigs):
        raise HTTPException(404, "Trigger index not found")
    trigs[idx]["active"] = active
    db.set_kv("ping", ping)
    return ping


@app.post("/api/ping/simulate")
def api_ping_simulate(req: PingTestReq):
    fake_payload = {"entry": [{"changes": [{"field": "comments", "value": {"id": req.comment_id, "text": req.comment}}]}]}
    res = webhook.handle_webhook_payload(fake_payload, event_type="simulator")
    return {"results": res, "logs": db.list_ping_logs(20)}


@app.get("/webhooks/instagram")
def ig_webhook_verify(request: Request):
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge", "")
    expected = os.getenv("META_VERIFY_TOKEN", "").strip()
    if mode == "subscribe" and expected and token == expected:
        return PlainTextResponse(challenge)
    raise HTTPException(403, "Webhook verification failed (check META_VERIFY_TOKEN).")


@app.post("/webhooks/instagram")
async def ig_webhook_receive(request: Request):
    raw = await request.body()
    if not webhook.verify_signature(raw, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(403, "Invalid X-Hub-Signature-256")
    payload = json.loads(raw.decode("utf-8"))
    results = webhook.handle_webhook_payload(payload, event_type="meta_webhook")
    return {"ok": True, "processed": results}


@app.post("/api/analytics")
def api_add_metric(req: MetricReq):
    alog = db.get_kv("analytics_log", {"schema_version": 1, "entries": []}) or {"entries": []}
    entry = {
        "episode_id": req.episode_id,
        "platform": req.platform,
        "views": req.views,
        "hold_3s": req.hold_3s,
        "avg_pct": req.avg_pct,
        "saves": req.saves,
        "shares": req.shares,
        "date": req.date or db.today_iso(),
    }
    alog.setdefault("entries", []).append(entry)
    db.set_kv("analytics_log", alog)
    ep = db.get_episode(req.episode_id)
    if ep:
        ep["stage"] = "POSTED"
        ep["metrics"] = entry
        db.upsert_episode(ep)
    if req.lesson.strip():
        brain = db.get_kv("brain", {}) or {}
        brain.setdefault("learned", []).insert(0, {"date": entry["date"], "source": req.episode_id, "note": req.lesson.strip()})
        db.set_kv("brain", brain)
    return entry


@app.post("/api/ask")
def api_ask(req: AskReq):
    q = req.query.strip()
    low = q.lower()
    if any(k in low for k in ("run batch", "make a reel", "generate reel", "create reel", "autopilot batch")):
        job = worker.queue_autonomous_batch(query="AI")
        return {"reply": f"Started full Katran autonomous batch ({job['id']}): Kestrel research → Quill script → Snip MP4 render → Chief QA.", "job": job, "action": "job"}
    if any(k in low for k in ("research", "find ideas", "scan news", "outliers")):
        job = worker.queue_research(query="AI")
        return {"reply": f"Kestrel started live HN + RSS research scan ({job['id']}).", "job": job, "action": "job"}
    if "render" in low:
        m = re.search(r"\b(ep\d+)\b", low)
        if m and db.get_episode(m.group(1)):
            job = worker.queue_render_reel(m.group(1))
            return {"reply": f"Snip started rendering real 1080×1920 MP4 for {m.group(1)} ({job['id']}).", "job": job, "action": "job"}
    if "qa" in low or "chief" in low:
        m = re.search(r"\b(ep\d+)\b", low)
        target = m.group(1) if m else None
        eps = [db.get_episode(target)] if target else db.list_episodes()
        eps = [e for e in eps if e]
        reg = db.get_kv("registry", {"references": []}) or {"references": []}
        vrefs = {r["id"] for r in reg.get("references", [])}
        summary = []
        for e in eps:
            vp = Path(e["video_path"]) if e.get("video_path") else None
            qa = chief_media_qa.full_qa(e, vrefs, vp if (vp and vp.exists()) else None)
            summary.append(f"{e['id'].upper()}: {qa['score']}% ({'PASS' if qa['passed'] else 'BLOCKED'})")
        return {"reply": "Chief QA → " + " · ".join(summary), "action": "qa"}

    # Try Gemini if configured
    ctx = f"Episodes: {len(db.list_episodes())}, Streak: {(db.get_kv('autopilot', {}) or {}).get('approval_streak', 0)}/10"
    gem = ai.answer_ask(q, ctx)
    if gem:
        return {"reply": gem, "action": "gemini"}
    return {
        "reply": "Zero-key Ask Studio commands: 'run batch', 'research AI', 'render ep002', 'qa ep002'. Add GEMINI_API_KEY in .env for free-form AI chat.",
        "action": "help",
    }


@app.get("/api/export/bundle")
def api_export_bundle():
    bundle = db.export_bundle_dict()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname, content in bundle.items():
            zf.writestr(f"data/{fname}", json.dumps(content, indent=2, ensure_ascii=False) + "\n")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="creator-studio-db-{db.today_iso()}.zip"'},
    )


# Serve generated MP4s, contact sheets, and carousel PNGs/ZIPs
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

# Serve frontend dashboard cleanly at /
app.mount("/", StaticFiles(directory=str(DOCS_DIR), html=True), name="docs")
