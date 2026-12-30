"""Background Worker Pool & Pilot Scheduler Daemon (`server/worker.py`).

Executes real asynchronous pipeline tasks (research, full autonomous Katran-style batch,
MP4 faceless rendering, talking-head auto-edit, podcast clipping, carousel PNG/ZIP
rendering, Chief ffprobe QA) with persistent progress & logs in SQLite `jobs`.
"""
from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from server import ai, chief_media_qa, db, media_engine, publisher, researcher

_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="studio-worker")
_SCHED_STARTED = False
_SCHED_STOP = threading.Event()


def _valid_refs() -> set[str]:
    reg = db.get_kv("registry", {"references": []}) or {"references": []}
    return {r["id"] for r in reg.get("references", [])}


def submit_job(job_type: str, target_id: str | None, fn: Callable[[Callable[[int, str], None]], dict[str, Any]]) -> dict[str, Any]:
    job_id = f"job_{uuid.uuid4().hex[:10]}"
    job = db.create_job(job_id, job_type, target_id, f"Queued {job_type}")

    def _run() -> None:
        def report(pct: int, msg: str) -> None:
            db.update_job(job_id, status="running", progress=pct, message=msg, log_line=msg)

        try:
            report(5, f"Started {job_type}")
            result = fn(report)
            db.update_job(job_id, status="done", progress=100, message="Completed", log_line="Completed cleanly", result=result)
        except Exception as exc:
            db.update_job(job_id, status="failed", message=f"Failed: {exc}", log_line=f"ERROR: {exc}", error=str(exc))

    _POOL.submit(_run)
    return job


def queue_research(query: str = "AI", channel_url: str | None = None) -> dict[str, Any]:
    def task(report):
        report(20, f"Kestrel scanning HN + RSS feeds for '{query}'...")
        res = researcher.run_live_research(query=query, channel_url=channel_url)
        report(90, f"Found {res['added_count']} fresh lead(s).")
        return res

    return submit_job("research", None, task)


def queue_render_reel(ep_id: str, voice: str = "en-IN-PrabhatNeural") -> dict[str, Any]:
    def task(report):
        ep = db.get_episode(ep_id)
        if not ep:
            raise ValueError(f"Episode '{ep_id}' not found")
        ep["stage"] = "MAKING"
        db.upsert_episode(ep)
        res = media_engine.render_faceless_reel(ep, voice=voice, on_progress=report)
        ep["media_url"] = res["media_url"]
        ep["srt_url"] = res["srt_url"]
        ep["video_path"] = res["video_path"]
        ep["export_file"] = Path(res["video_path"]).name
        ep["duration"] = f"{res['duration_sec']}s"
        ep["stage"] = "READY"
        report(92, "Chief running ffprobe/LUFS media QA + 6-panel contact sheet...")
        qa = chief_media_qa.full_qa(ep, _valid_refs(), Path(res["video_path"]))
        ep["chief_qa"] = qa
        ep["contact_sheet_url"] = qa.get("contact_sheet_url")
        db.upsert_episode(ep)
        return {**res, "qa_score": qa["score"], "qa_passed": qa["passed"], "contact_sheet_url": qa.get("contact_sheet_url")}

    return submit_job("render_reel", ep_id, task)


def queue_autonomous_batch(query: str = "AI", voice: str = "en-IN-PrabhatNeural") -> dict[str, Any]:
    """Full Katran autonomous loop: Kestrel research -> Quill script -> Snip real MP4 -> Chief QA -> Drafts."""
    def task(report):
        report(10, "Step 1/4 Kestrel: scanning live tech/AI feeds...")
        r_res = researcher.run_live_research(query=query)
        radar = db.get_kv("research_radar", {"outliers": []}) or {"outliers": []}
        lead = next((o for o in radar.get("outliers", []) if o.get("status") == "DISCOVERED"), None)
        if not lead:
            raise RuntimeError("No fresh lead returned by research sources.")

        report(25, f"Step 2/4 Quill: scripting '{lead['topic'][:48]}'...")
        ep = ai.generate_episode_draft(lead, mode="faceless")
        ep["stage"] = "MAKING"
        db.upsert_episode(ep)
        lead["status"] = f"DRAFTED ({ep['id']})"
        db.set_kv("research_radar", radar)

        report(35, f"Step 3/4 Snip: rendering {ep['id']} (TTS + music + captions + source proof)...")
        m_res = media_engine.render_faceless_reel(ep, voice=voice, on_progress=lambda p, m: report(35 + int(p * 0.5), m))
        ep["media_url"] = m_res["media_url"]
        ep["srt_url"] = m_res["srt_url"]
        ep["video_path"] = m_res["video_path"]
        ep["export_file"] = Path(m_res["video_path"]).name
        ep["duration"] = f"{m_res['duration_sec']}s"
        ep["stage"] = "READY"

        report(90, "Step 4/4 Chief: verifying resolution, -14 LUFS loudness & contact sheet...")
        qa = chief_media_qa.full_qa(ep, _valid_refs(), Path(m_res["video_path"]))
        ep["chief_qa"] = qa
        ep["contact_sheet_url"] = qa.get("contact_sheet_url")
        db.upsert_episode(ep)

        return {
            "episode_id": ep["id"],
            "title": ep["title"],
            "research_added": r_res["added_count"],
            "media_url": m_res["media_url"],
            "duration_sec": m_res["duration_sec"],
            "tts_engine": m_res["tts_engine"],
            "qa_score": qa["score"],
            "contact_sheet_url": qa.get("contact_sheet_url"),
        }

    return submit_job("auto_batch", None, task)


def queue_auto_edit(input_path: Path, title: str = "", ep_id: str | None = None) -> dict[str, Any]:
    def task(report):
        eid = ep_id or db.next_episode_id("ep")
        report(25, f"Cutting silences, conforming 1080×1920 30fps & normalizing -14 LUFS...")
        res = media_engine.auto_edit_talking_head(input_path, eid, title_overlay=title)
        ep = db.get_episode(eid) or {
            "id": eid,
            "title": title or f"Auto-Edited Raw Take ({input_path.name})",
            "pillar": "Talking-Head Edit",
            "mode": "talking-head",
            "stage": "READY",
            "reference": "01_dark_terminal_bento",
            "created_at": db.today_iso(),
            "platforms": ["instagram", "youtube"],
            "sources": [],
            "credits": [],
            "hooks": [title or "Auto-edited talking-head take"],
            "script": [{"t": "00:00–00:05", "line": title or "Uploaded raw footage", "cue": "Auto-edited video"}],
            "instagram": {"caption": f"{title or 'New reel'}\n\nComment SETUP for workflow.", "hashtags": ["#TechIndia", "#Reels", "#AIWorkflow"]},
            "youtube": {"title": (title or "Auto-Edited Reel")[:60], "description": "Auto-edited in Creator Studio OS.", "tags": ["shorts", "tech india"], "pinned_comment": "Thoughts?"},
            "approval": {"status": "pending", "note": "Auto-edited from uploaded raw footage.", "decided_at": None},
        }
        ep["media_url"] = res["media_url"]
        ep["video_path"] = res["video_path"]
        ep["duration"] = f"{res['final_duration_sec']}s"
        ep["raw_removed"] = f"{res['removed_sec']}s dead air cut"
        ep["stage"] = "READY"
        report(80, "Chief auditing edited MP4 + generating contact sheet...")
        qa = chief_media_qa.full_qa(ep, _valid_refs(), Path(res["video_path"]))
        ep["chief_qa"] = qa
        ep["contact_sheet_url"] = qa.get("contact_sheet_url")
        db.upsert_episode(ep)

        cq = db.get_kv("clip_queue", {"clips": [], "auto_edit_jobs": []}) or {"clips": [], "auto_edit_jobs": []}
        cq.setdefault("auto_edit_jobs", []).insert(0, {
            "id": f"edit_{eid}",
            "episode_ref": eid,
            "mode": "talking-head",
            "source_file": input_path.name,
            "reference": ep.get("reference", "01_dark_terminal_bento"),
            "raw_removed": ep["raw_removed"],
            "final_duration": ep["duration"],
            "loudness": f"{(qa.get('media_meta') or {}).get('lufs', '-14')} LUFS",
            "status": "DONE",
            "media_url": res["media_url"],
            "output_file": Path(res["video_path"]).name,
        })
        db.set_kv("clip_queue", cq)
        return {**res, "episode_id": eid, "qa_score": qa["score"]}

    return submit_job("auto_edit", ep_id, task)


def queue_clip_video(source_path: Path | None, url: str | None, transcript_text: str | None, max_clips: int = 2) -> dict[str, Any]:
    def task(report):
        target_path = source_path
        tmp_dir = media_engine.MEDIA_DIR / "uploads" / f"dl_{uuid.uuid4().hex[:8]}"
        if not target_path and url:
            report(15, f"Downloading source video via yt-dlp...")
            target_path = media_engine.download_url_video(url, tmp_dir)
        if not target_path or not target_path.exists():
            raise ValueError("Provide a video file upload or valid public URL.")
        report(45, "Scoring moments & cutting 9:16 vertical MP4 clips...")
        clips = media_engine.clip_long_video(target_path, uuid.uuid4().hex[:8], transcript_text=transcript_text, max_clips=max_clips)
        cq = db.get_kv("clip_queue", {"clips": [], "auto_edit_jobs": []}) or {"clips": [], "auto_edit_jobs": []}
        cq["clips"] = (clips + cq.get("clips", []))[:30]
        db.set_kv("clip_queue", cq)
        return {"clips": clips}

    return submit_job("clip_video", None, task)


def queue_render_carousel(carousel_id: str, theme: str | None = None) -> dict[str, Any]:
    def task(report):
        cars = db.get_kv("carousels", {"carousels": []}) or {"carousels": []}
        deck = next((c for c in cars.get("carousels", []) if c["id"] == carousel_id), None)
        if not deck:
            raise ValueError(f"Carousel '{carousel_id}' not found")
        report(35, f"Rendering {len(deck.get('slides', []))} PNG slides (1080×1350) + ZIP...")
        res = media_engine.render_carousel_to_media(deck, theme_override=theme)
        deck["zip_url"] = res["zip_url"]
        deck["slide_urls"] = res["slide_urls"]
        deck["theme"] = res["theme"]
        deck["stage"] = "READY"
        db.set_kv("carousels", cars)
        return res

    return submit_job("render_carousel", carousel_id, task)


def _scheduler_loop() -> None:
    while not _SCHED_STOP.is_set():
        try:
            auto = db.get_kv("autopilot", {}) or {}
            if not auto.get("paused", False):
                now_utc = datetime.now(timezone.utc)
                ig_auto_ok = (
                    bool(auto.get("instagram_autopilot_enabled"))
                    and int(auto.get("approval_streak", 0)) >= int(auto.get("unlock_threshold", 10))
                )
                for ep in db.list_episodes():
                    if ep.get("stage") != "SCHEDULED":
                        continue
                    sched_raw = ep.get("scheduled_for")
                    if not sched_raw:
                        continue
                    try:
                        due_dt = datetime.fromisoformat(sched_raw.replace("Z", "+00:00"))
                        if due_dt.tzinfo is None:
                            due_dt = due_dt.replace(tzinfo=timezone.utc)
                    except ValueError:
                        continue
                    if due_dt > now_utc:
                        continue

                    approved = (ep.get("approval") or {}).get("status") == "approved"
                    if "instagram" in (ep.get("platforms") or []) and (approved or ig_auto_ok):
                        publisher.publish_episode(ep, "instagram", live=False)
                        ep["stage"] = "POSTED"
                        ep["posted_at"] = db.now_iso()
                        db.upsert_episode(ep)
                    # Note: YouTube ALWAYS waits for explicit human approval via UI/API.
        except Exception as exc:
            print(f"[scheduler] tick error: {exc}")
        _SCHED_STOP.wait(30.0)


def start_scheduler() -> None:
    global _SCHED_STARTED
    if _SCHED_STARTED:
        return
    _SCHED_STARTED = True
    t = threading.Thread(target=_scheduler_loop, name="pilot-scheduler", daemon=True)
    t.start()
