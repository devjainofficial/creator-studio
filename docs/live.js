// Live Full-Stack Backend Client (`docs/live.js`)
// Auto-detects FastAPI `/api/health`. When running behind `server/app.py`, enables:
//   - Real SQLite persistence (no static localStorage disconnect)
//   - Real autonomous Katran batch (`Kestrel -> Quill -> Snip MP4 -> Chief ffprobe QA`)
//   - Real inline <video> Draft playback + contact sheet + SRT download
//   - Real talking-head MP4 upload -> Auto-Edit & podcast URL/file -> 9:16 Clip cuts
//   - Real server Playwright Carousel PNG+ZIP rendering
//   - Real Meta Instagram Webhook simulator + SQLite ping_logs + publish_logs

export async function detectServer() {
  try {
    const r = await fetch('/api/health', { cache: 'no-store' });
    if (!r.ok) return null;
    const j = await r.json();
    return j && j.ok && j.mode === 'server' ? j : null;
  } catch {
    return null;
  }
}

export async function apiJson(url, opts = {}) {
  const res = await fetch(url, {
    headers: opts.body instanceof FormData ? undefined : { 'Content-Type': 'application/json' },
    ...opts,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try { const err = await res.json(); msg = err.detail || msg; } catch { /* ignore */ }
    throw new Error(msg);
  }
  return res.json();
}

export function renderJobsDrawer(jobs = [], escFn) {
  if (!jobs.length) return '';
  const active = jobs.filter((j) => j.status === 'running' || j.status === 'queued');
  const shown = active.length ? active : jobs.slice(0, 3);
  return `
    <div class="jobs-strip">
      <div class="jobs-head">
        <strong class="mono" style="font-size:11.5px;">WORKER QUEUE ${active.length ? `· ${active.length} ACTIVE` : '· IDLE'}</strong>
        <span class="muted mono" style="font-size:11px;">${shown.length} recent job(s)</span>
      </div>
      <div class="jobs-list">
        ${shown.map((j) => `
          <div class="job-row">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <span><span class="card-tag ${j.status === 'done' ? 'emerald' : j.status === 'failed' ? 'coral' : 'blue'}">${escFn(j.status)}</span> <strong>${escFn(j.type)}</strong> ${j.target_id ? `<code>${escFn(j.target_id)}</code>` : ''}</span>
              <span class="mono muted tnum" style="font-size:11px;">${j.progress}%</span>
            </div>
            <div class="progress-track" style="height:6px;"><div class="progress-fill" style="width:${j.progress}%"></div></div>
            <div class="muted" style="font-size:11.5px;">${escFn(j.message)}</div>
          </div>`).join('')}
      </div>
    </div>`;
}
