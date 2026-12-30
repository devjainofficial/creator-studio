// Creator Studio OS — Dual-Mode Live Full-Stack Dashboard + Static Pages Preview
import { buildZipBlob } from './zip.js';
import { detectServer, apiJson, renderJobsDrawer } from './live.js';

if (!('switch' in HTMLInputElement.prototype)) {
  document.documentElement.classList.add('no-native-switch');
}

const STORAGE_KEY = 'creator_studio_os_overlay_v1';
const THEME_KEY = 'creator_studio_os_theme';
const MODES = ['ALL', 'talking-head', 'faceless', 'clip'];
const STAGES = ['ALL', 'IDEA', 'SCRIPTED', 'MAKING', 'RECORDED', 'EDITED', 'READY', 'SCHEDULED', 'POSTED'];
const STAGE_COLOR = {
  IDEA: 'blue', SCRIPTED: 'amber', MAKING: 'blue', RECORDED: 'amber', EDITED: 'blue',
  READY: 'emerald', SCHEDULED: 'teal', POSTED: 'emerald',
};
const MODE_LABEL = { 'talking-head': 'Talking-Head', faceless: 'Faceless B-Roll', clip: 'Clip', carousel: 'Carousel' };
const BANNED_BUZZWORDS = [
  'delve', 'unlock', 'unleash', 'elevate', 'game-changer', 'revolutionize', 'leverage',
  'harness', 'seamlessly', 'cutting-edge', 'empower', 'tapestry', 'realm', 'landscape',
  'pivotal', 'transformative', 'skyrocket', 'supercharge', 'effortless', 'synergy',
];
const TITLE_VAGUE = new Set([
  'amazing', 'incredible', 'insane', 'crazy', 'huge', 'massive', 'ultimate', 'best',
  'powerful', 'secret', 'revolutionary', 'mindblowing', 'epic', 'perfect', 'complete',
  'everything', 'khatarnak', 'dhamakedar', 'bawaal', 'unbelievable',
]);
const TITLE_STOP = new Set([
  'the', 'a', 'an', 'of', 'for', 'to', 'in', 'on', 'and', 'or', 'is', 'are', 'with',
  'your', 'you', 'my', 'i', 'this', 'that', 'it', 'how', 'what', 'why', 'vs',
  'ka', 'ki', 'ke', 'ko', 'se', 'mein', 'par', 'aur', 'hai', 'hain', 'tha', 'thi',
  'ye', 'yeh', 'woh', 'wo', 'kya', 'kyun', 'kaise', 'ek', 'bhi', 'toh', 'sirf',
]);
const DATA_FILES = [
  'pipeline', 'analytics_log', 'brain', 'autopilot',
  'carousels', 'ping', 'clip_queue', 'research_radar', 'registry',
];

let liveServer = null;
let pollTimer = null;
let baseState = {};
let state = {};
let dirtyCount = 0;
let activeMode = 'ALL';
let activeStage = 'ALL';
let activeAgentId = 'kestrel';
let activeBrainTab = 'learned';
let activeCarouselId = null;
let activeSlideIdx = 0;
let teleTimer = null;
let lastCopyMessage = '';
const copyTimers = new WeakMap();

function esc(s = '') {
  return String(s).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}
function deepClone(obj) { return JSON.parse(JSON.stringify(obj)); }
function todayISO() { return new Date().toISOString().slice(0, 10); }
function toastErr(err) {
  const out = document.getElementById('askOutput');
  out.hidden = false;
  out.innerHTML = `<div style="color:var(--coral);"><strong>Action failed:</strong> ${esc(err.message || err)}</div>`;
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function saveOverlay() {
  if (liveServer) return; // Server mode writes directly to SQLite!
  dirtyCount += 1;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      pipeline: state.pipeline, analytics_log: state.analytics_log, brain: state.brain,
      autopilot: state.autopilot, carousels: state.carousels, ping: state.ping,
      clip_queue: state.clip_queue, dirtyCount,
    }));
  } catch { /* quota */ }
  renderSyncBanner();
  renderTopBar();
}

function renderSyncBanner() {
  const banner = document.getElementById('syncBanner');
  if (!liveServer && dirtyCount > 0) {
    banner.hidden = false;
    document.getElementById('syncBannerText').textContent =
      `${dirtyCount} local browser edit${dirtyCount === 1 ? '' : 's'} unsynced. Export JSON Bundle to commit back to data/.`;
  } else {
    banner.hidden = true;
  }
}

function renderLiveBar() {
  const bar = document.getElementById('liveBar');
  const jobsWrap = document.getElementById('jobsStripWrap');
  bar.hidden = false;

  if (liveServer) {
    bar.className = 'live-bar';
    const igOk = state.integrations?.instagram_publish;
    const whOk = state.integrations?.instagram_webhook;
    const ytOk = state.integrations?.youtube_publish;
    bar.innerHTML = `
      <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
        <span class="card-tag emerald">● LIVE SERVER · SQLITE</span>
        <span class="mono muted" style="font-size:11.5px;">AI: <b>${esc(state.ai_engine)}</b> · IG: ${igOk ? 'LIVE' : 'DRY-RUN'} · WH: ${whOk ? 'VERIFIED' : 'OPEN TEST'} · YT: ${ytOk ? 'LIVE' : 'DRY-RUN'}</span>
      </div>
      <div class="sync-actions">
        <button type="button" class="btn-sm primary" id="btnRunBatch">⚡ Run Full Batch</button>
        <button type="button" class="btn-sm" id="btnRunResearch">🔎 Research Now</button>
        <a class="btn-sm ghost" href="/api/export/bundle" style="text-decoration:none;">↓ DB ZIP</a>
      </div>`;
    document.getElementById('btnRunBatch').addEventListener('click', async () => {
      try {
        const job = await apiJson('/api/batch/run', { method: 'POST', body: JSON.stringify({ query: 'AI' }) });
        showJobStarted(`Full Katran batch started (${job.id}): Research → Script → Real MP4 → Chief QA`);
        await refreshServerState();
      } catch (err) { toastErr(err); }
    });
    document.getElementById('btnRunResearch').addEventListener('click', async () => {
      try {
        const job = await apiJson('/api/research/run', { method: 'POST', body: JSON.stringify({ query: 'AI' }) });
        showJobStarted(`Kestrel live HN + RSS scan queued (${job.id})`);
        await refreshServerState();
      } catch (err) { toastErr(err); }
    });
    jobsWrap.innerHTML = renderJobsDrawer(state.jobs || [], esc);
  } else {
    bar.className = 'live-bar static';
    bar.innerHTML = `
      <span><strong>Static Pages Preview</strong> — Run <code>bash run_studio.sh</code> locally (or deploy the <code>Dockerfile</code>) for real SQLite, live HN/RSS research, neural TTS MP4 rendering, podcast clipping &amp; Meta IG webhooks.</span>
      <span class="card-tag blue">LOCALSTORAGE MODE</span>`;
    jobsWrap.innerHTML = '';
  }
}

function showJobStarted(msg) {
  const out = document.getElementById('askOutput');
  out.hidden = false;
  out.innerHTML = `<div><strong>Worker queued:</strong> ${esc(msg)}</div>`;
}

async function refreshServerState() {
  if (!liveServer) return;
  const data = await apiJson('/api/state');
  state = data;
  renderAll();
  const hasActive = (state.jobs || []).some((j) => j.status === 'queued' || j.status === 'running');
  if (hasActive && !pollTimer) {
    pollTimer = setInterval(async () => {
      const next = await apiJson('/api/state');
      state = next;
      renderAll();
      if (!(state.jobs || []).some((j) => j.status === 'queued' || j.status === 'running')) {
        clearInterval(pollTimer); pollTimer = null;
      }
    }, 2000);
  }
}

// ---------- Theme ----------
function applyTheme(choice) {
  if (choice === 'light' || choice === 'dark') {
    document.documentElement.setAttribute('data-theme', choice);
    localStorage.setItem(THEME_KEY, choice);
  } else {
    document.documentElement.removeAttribute('data-theme');
    localStorage.removeItem(THEME_KEY);
  }
  const cur = document.documentElement.getAttribute('data-theme');
  document.getElementById('themeToggle').textContent = cur === 'light' ? '☾ Dark' : cur === 'dark' ? '☀ Light' : '◐ Theme';
}
document.getElementById('themeToggle').addEventListener('click', () => {
  const cur = document.documentElement.getAttribute('data-theme');
  if (!cur) applyTheme(matchMedia('(prefers-color-scheme: dark)').matches ? 'light' : 'dark');
  else applyTheme(cur === 'dark' ? 'light' : 'dark');
});

// ---------- Copy Buttons ----------
function legacyCopy(text) {
  const prev = document.activeElement;
  const field = Object.assign(document.createElement('textarea'), { value: text });
  field.setAttribute('readonly', ''); field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
  document.body.append(field); field.select();
  try { return document.execCommand('copy'); } finally { field.remove(); prev?.focus({ preventScroll: true }); }
}
function reportCopy(button, ok) {
  const tip = button.nextElementSibling;
  if (!tip) return;
  clearTimeout(copyTimers.get(button));
  button.removeAttribute('data-copied'); button.removeAttribute('data-failed');
  let msg = ok ? 'Copied' : 'Copy failed';
  if (msg === lastCopyMessage) msg += '\u00A0';
  lastCopyMessage = msg; tip.textContent = ''; void button.offsetWidth;
  button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
  requestAnimationFrame(() => { tip.textContent = msg; });
  copyTimers.set(button, setTimeout(() => {
    button.removeAttribute('data-copied'); button.removeAttribute('data-failed'); tip.textContent = '';
  }, 1800));
}
async function doCopy(button, target) {
  const text = target.matches('input, textarea') ? target.value : target.innerText.trim();
  if (!text) return;
  try { await navigator.clipboard.writeText(text); reportCopy(button, true); }
  catch { reportCopy(button, legacyCopy(text)); }
}
if ('CommandEvent' in window) {
  document.addEventListener('command', (ev) => { if (ev.command === '--copy') doCopy(ev.source, ev.target); }, true);
} else {
  document.addEventListener('click', (ev) => {
    const btn = ev.target.closest('button[command="--copy"]');
    if (!btn) return;
    const t = document.getElementById(btn.getAttribute('commandfor'));
    if (t) doCopy(btn, t);
  });
}
function copyBlock(id, label, text) {
  return `<div class="copy-block"><div class="copy-head"><span class="mono">${esc(label)}</span><span class="copy"><button type="button" class="copy-button" command="--copy" commandfor="${esc(id)}" aria-label="Copy ${esc(label)}">Copy</button><span class="tip" role="status"></span></span></div><pre><code id="${esc(id)}">${esc(text)}</code></pre></div>`;
}

// ---------- Tabs ----------
const tabs = [...document.querySelectorAll('[role="tab"]')];
const panels = [...document.querySelectorAll('[role="tabpanel"]')];
function selectTab(selected, focus = false) {
  tabs.forEach((tab, i) => {
    const isSel = tab === selected;
    tab.ariaSelected = String(isSel);
    tab.tabIndex = isSel ? 0 : -1;
    panels[i].hidden = isSel ? false : 'until-found';
    if (isSel) panels[i].tabIndex = 0; else panels[i].removeAttribute('tabindex');
  });
  selected.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (focus) selected.focus();
}
function jumpToTab(id) { const el = document.getElementById(id); if (el) selectTab(el); }
tabs.forEach((tab, idx) => {
  tab.tabIndex = idx === 0 ? 0 : -1;
  tab.addEventListener('click', () => selectTab(tab));
  tab.addEventListener('keydown', (e) => {
    let n = idx;
    if (e.key === 'ArrowRight') n = (idx + 1) % tabs.length;
    else if (e.key === 'ArrowLeft') n = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') n = 0;
    else if (e.key === 'End') n = tabs.length - 1;
    else return;
    e.preventDefault(); selectTab(tabs[n], true);
  });
  panels[idx].addEventListener('beforematch', () => selectTab(tab));
});
document.querySelectorAll('dialog').forEach((dlg) => {
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    dlg.addEventListener('click', (ev) => {
      if (ev.target !== dlg) return;
      const r = dlg.getBoundingClientRect();
      if (!(r.top <= ev.clientY && ev.clientY <= r.bottom && r.left <= ev.clientX && ev.clientX <= r.right)) dlg.close();
    });
  }
});
document.getElementById('epDialog').addEventListener('close', () => {
  if (teleTimer) { clearInterval(teleTimer); teleTimer = null; }
});

// ---------- Client QA helper (fallback when ep.chief_qa missing) ----------
function computeChiefQA(ep) {
  if (ep.chief_qa && Array.isArray(ep.chief_qa.checks) && ep.chief_qa.checks.length) return ep.chief_qa;
  const checks = [];
  const lines = ep.script || [];
  const spoken = lines.map((l) => l.line || '').join(' ');
  const igTags = ep.instagram?.hashtags || [];
  const ytTitle = ep.youtube?.title || '';
  const firstT = (lines[0]?.t || '').trim();
  const numMatch = firstT.match(/\d+(?:\.\d+)?/);
  const hookOk = Boolean(numMatch && parseFloat(numMatch[0]) === 0);
  checks.push({ label: 'Hook lands at 0s', status: hookOk && lines.length ? 'pass' : 'fail', detail: hookOk ? firstT : 'Missing 0s beat' });
  const corpus = `${spoken} ${ep.instagram?.caption || ''} ${ytTitle}`.toLowerCase();
  const hits = BANNED_BUZZWORDS.filter((w) => new RegExp(`\\b${w}\\b`, 'i').test(corpus));
  checks.push({ label: 'Zero AI-slop words', status: hits.length === 0 ? 'pass' : 'fail', detail: hits.length ? hits.join(', ') : 'Clean voice' });
  const longB = lines.filter((l) => (l.line || '').trim().split(/\s+/).length > 24);
  checks.push({ label: 'Mute-readable beat length', status: longB.length === 0 ? 'pass' : 'warn', detail: longB.length ? `Trim ${longB.map((b) => b.t).join(', ')}` : `${lines.length} crisp beats` });
  const isNews = /news/i.test(ep.pillar || '') || (ep.sources || []).length > 0;
  checks.push({ label: 'Source saved & credited', status: (!isNews || (ep.credits || []).length || (ep.sources || []).length) ? 'pass' : 'fail', detail: (ep.sources || []).length ? `${ep.sources.length} source(s)` : 'Original' });
  checks.push({ label: 'IG hashtags (3–5 rule)', status: (igTags.length >= 3 && igTags.length <= 5) ? 'pass' : 'warn', detail: `${igTags.length} tag(s)` });
  checks.push({ label: 'YT title ≤ 70 chars', status: ytTitle.length > 0 && ytTitle.length <= 70 ? 'pass' : 'warn', detail: `${ytTitle.length} chars` });
  const failed = checks.some((c) => c.status === 'fail');
  const passed = checks.filter((c) => c.status === 'pass').length;
  return { passed: !failed, score: Math.round((passed / checks.length) * 100), passed_checks: passed, total_checks: checks.length, checks };
}

function renderTopBar() {
  const eps = state.pipeline.episodes || [];
  const needs = eps.filter((e) => (e.approval?.status || 'pending') === 'pending' && ['IDEA', 'SCRIPTED', 'READY'].includes(e.stage)).length;
  const a = state.autopilot;
  document.getElementById('topStatusPills').innerHTML = `
    <span class="pill ${needs ? 'amber' : 'emerald'} tnum">Needs you: ${needs}</span>
    <span class="pill ${a.instagram_autopilot_enabled ? 'emerald' : 'blue'} tnum">Autopilot: ${a.instagram_autopilot_enabled ? 'IG ON' : `${a.approval_streak}/${a.unlock_threshold} Locked`}</span>
  `;
  const links = state.pipeline.channel?.drive_links || {};
  document.getElementById('driveLinks').innerHTML = [['inbox', '↑ Inbox'], ['exports', '↓ Exports'], ['scripts', '✎ Scripts'], ['references', '★ Refs']]
    .filter(([k]) => links[k]).map(([k, lbl]) => `<a class="link-pill" href="${esc(links[k])}" target="_blank" rel="noopener">${lbl}</a>`).join('');
}

// ---------- 1. BOARD ----------
function renderBoard() {
  const eps = state.pipeline.episodes || [];
  const a = state.autopilot;
  const needsCount = eps.filter((e) => ['IDEA', 'SCRIPTED', 'READY'].includes(e.stage) && (e.approval?.status || 'pending') !== 'approved').length;
  const readyVideos = eps.filter((e) => Boolean(e.media_url)).length;
  document.getElementById('statsRow').innerHTML = `
    <div class="stat-card amber"><div class="lbl">Needs You</div><div class="val">${needsCount}</div><div class="sub">${readyVideos} rendered MP4 ready</div></div>
    <div class="stat-card blue"><div class="lbl">Carousels</div><div class="val">${(state.carousels.carousels || []).length}</div><div class="sub">4:5 decks ready to ZIP</div></div>
    <div class="stat-card ${a.instagram_autopilot_enabled ? 'emerald' : ''}"><div class="lbl">Approval Streak</div><div class="val">${a.approval_streak}/${a.unlock_threshold}</div><div class="sub">${a.instagram_autopilot_enabled ? 'IG unlocked' : 'IG unlocks at 10'}</div></div>
    <div class="stat-card"><div class="lbl">Brain Memory</div><div class="val">${(state.brain.learned || []).length + (state.brain.rejects || []).length}</div><div class="sub">${(state.brain.rules || []).length} QA rules</div></div>
    <div class="stat-card emerald"><div class="lbl">Ping Triggers</div><div class="val">${(state.ping.triggers || []).filter((t) => t.active).length}</div><div class="sub">${(state.ping_logs || []).length} webhook log(s)</div></div>
  `;

  const quick = liveServer ? ['run batch', 'research AI', 'render ep002', 'qa ep002'] : ['qa ep002', 'autopilot', 'brain', 'comment SETUP', 'carousel', 'clips'];
  const qWrap = document.getElementById('askQuickChips');
  qWrap.innerHTML = quick.map((p) => `<button type="button" class="chip" data-q="${esc(p)}">${esc(p)}</button>`).join('');
  qWrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    document.getElementById('askInput').value = b.dataset.q; runAsk(b.dataset.q);
  }));

  const mWrap = document.getElementById('modeFilters');
  mWrap.innerHTML = MODES.map((m) => `<button type="button" class="chip" data-mode="${m}" aria-pressed="${m === activeMode}">${m === 'ALL' ? 'All' : MODE_LABEL[m]}</button>`).join('');
  mWrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => { activeMode = b.dataset.mode; renderBoard(); }));

  const sWrap = document.getElementById('stageFilters');
  sWrap.innerHTML = STAGES.map((st) => `<button type="button" class="chip" data-stage="${st}" aria-pressed="${st === activeStage}">${st}</button>`).join('');
  sWrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => { activeStage = b.dataset.stage; renderBoard(); }));

  const filtered = eps.filter((ep) =>
    (activeMode === 'ALL' || (ep.mode || 'talking-head') === activeMode) &&
    (activeStage === 'ALL' || ep.stage === activeStage)
  );
  const buckets = [
    { title: 'Needs You', dot: 'amber', items: filtered.filter((e) => ['IDEA', 'SCRIPTED', 'READY'].includes(e.stage)) },
    { title: 'Making', dot: 'blue', items: filtered.filter((e) => ['RECORDED', 'EDITED', 'MAKING'].includes(e.stage)) },
    { title: 'Scheduled & Posted', dot: 'emerald', items: filtered.filter((e) => ['SCHEDULED', 'POSTED'].includes(e.stage)) },
  ];
  document.getElementById('boardColumns').innerHTML = buckets.map((col) => `
    <section class="kanban-col">
      <div class="col-head"><div class="col-title"><span class="dot ${col.dot}"></span>${esc(col.title)}</div><span class="col-count tnum">${col.items.length}</span></div>
      ${col.items.length ? col.items.map((ep) => {
        const qa = computeChiefQA(ep);
        const appStatus = ep.approval?.status || 'pending';
        return `
          <article class="card ep-card ${ep.stage === 'READY' ? 'ep-ready' : ''} ${appStatus === 'rejected' ? 'ep-rejected' : ''}" data-ep="${esc(ep.id)}">
            <div class="card-tags">
              <span class="card-tag ${STAGE_COLOR[ep.stage] || 'blue'}">${esc(ep.stage)}</span>
              <span class="card-tag slate">${esc(MODE_LABEL[ep.mode] || ep.mode || 'Talking-Head')}</span>
              <span class="card-tag ${qa.passed ? 'emerald' : 'coral'} tnum">QA ${qa.score}%</span>
              ${ep.media_url ? '<span class="card-tag emerald">▶ MP4</span>' : ''}
              ${appStatus === 'approved' ? '<span class="card-tag emerald">APPROVED</span>' : ''}
              ${appStatus === 'rejected' ? '<span class="card-tag coral">REJECTED</span>' : ''}
            </div>
            <h2>${esc(ep.title)}</h2>
            <div class="ep-meta"><span class="mono">${esc(ep.id.toUpperCase())}</span><span>${esc(ep.duration || 'TBD')}</span><span><code>${esc(ep.reference)}</code></span></div>
            <button type="button" class="btn-open">${ep.media_url ? 'Watch MP4, QA & Approve →' : 'Open Draft, Render & Teleprompter →'}</button>
          </article>`;
      }).join('') : `<div class="col-empty">No items here yet.</div>`}
    </section>`).join('');

  document.querySelectorAll('.ep-card').forEach((card) => {
    const ep = eps.find((e) => e.id === card.dataset.ep);
    card.addEventListener('click', () => openEpisode(ep));
  });
}

async function runAsk(raw) {
  const q = raw.trim();
  const out = document.getElementById('askOutput');
  if (!q) { out.hidden = true; return; }
  out.hidden = false;
  if (liveServer) {
    try {
      const res = await apiJson('/api/ask', { method: 'POST', body: JSON.stringify({ query: q }) });
      out.innerHTML = `<div><strong>Ask Studio (${esc(res.action)}):</strong> ${esc(res.reply)}</div>`;
      if (res.job) await refreshServerState();
    } catch (err) { toastErr(err); }
    return;
  }
  const low = q.toLowerCase();
  if (/qa|chief/.test(low)) {
    out.innerHTML = (state.pipeline.episodes || []).map((e) => {
      const qa = computeChiefQA(e);
      return `<div><strong>${esc(e.id.toUpperCase())}:</strong> ${qa.passed ? 'PASS' : 'BLOCKED'} ${qa.score}% — ${esc(e.title)}</div>`;
    }).join('');
  } else if (/autopilot|streak/.test(low)) {
    out.innerHTML = `<div>Streak <b>${state.autopilot.approval_streak}/${state.autopilot.unlock_threshold}</b> · YouTube always manual. <button type="button" class="btn-sm" id="jAuto">Open Autopilot →</button></div>`;
    document.getElementById('jAuto')?.addEventListener('click', () => jumpToTab('tab-autopilot'));
  } else if (/setup|meesho|guide|comment|ping/.test(low)) {
    const h = matchPingComment(q);
    out.innerHTML = h ? `<div><strong>Ping matched ${esc(h.keyword)}:</strong> "${esc(h.public_reply)}"</div>` : `<div>No trigger matched.</div>`;
  } else {
    out.innerHTML = `<div>Run <code>bash run_studio.sh</code> for live Ask Studio, batch MP4 rendering &amp; Gemini integration.</div>`;
  }
}
document.getElementById('askForm').addEventListener('submit', (e) => { e.preventDefault(); runAsk(document.getElementById('askInput').value); });

// ---------- Episode Modal ----------
function openEpisode(ep) {
  const dlg = document.getElementById('epDialog');
  document.getElementById('dlgMeta').textContent = `${ep.id.toUpperCase()} · ${MODE_LABEL[ep.mode] || ep.mode} · ${ep.stage} · ${ep.reference}`;
  document.getElementById('dlgTitle').textContent = ep.title;
  const qa = computeChiefQA(ep);
  const igText = `${ep.instagram?.caption || ''}\n\n${(ep.instagram?.hashtags || []).join(' ')}`.trim();
  const appStatus = ep.approval?.status || 'pending';

  const mediaHtml = ep.media_url ? `
    <section class="video-preview-wrap">
      <div>
        <video class="video-player" controls playsinline preload="metadata" src="${esc(ep.media_url)}"></video>
        <div class="card-tags" style="margin-top:8px;">
          <a class="btn-sm primary" href="${esc(ep.media_url)}" download style="text-decoration:none;">↓ Download MP4</a>
          ${ep.srt_url ? `<a class="btn-sm" href="${esc(ep.srt_url)}" download style="text-decoration:none;">↓ SRT</a>` : ''}
        </div>
      </div>
      <div class="form-stack">
        <div class="card-tag emerald">REAL RENDERED MP4 · READY TO WATCH</div>
        ${ep.contact_sheet_url ? `<img class="sheet-img" src="${esc(ep.contact_sheet_url)}" alt="6-panel QA contact sheet">` : ''}
        <div class="card-tags">
          ${liveServer ? `<button type="button" class="btn-sm" id="btnReRender">↻ Re-render MP4</button><button type="button" class="btn-sm" id="btnRunMediaQa">✓ Re-run ffprobe QA</button>` : ''}
        </div>
      </div>
    </section>` : (liveServer ? `
    <section class="approval-box" style="flex-direction:row;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;">
      <div><strong>No MP4 rendered yet</strong><div class="muted" style="font-size:12px;">Click Render to synthesize Indian Hinglish voiceover (edge-tts), ambient music bed, word-synced captions &amp; live webpage proof clip.</div></div>
      <button type="button" class="btn-sm primary" id="btnRenderMp4">🎬 Render Real 1080×1920 MP4</button>
    </section>` : '');

  document.getElementById('dlgBody').innerHTML = `
    ${mediaHtml}
    <section class="approval-box">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">
        <div><strong>Pilot Approval Gate</strong><div class="muted" style="font-size:12px;">Status: <b>${esc(appStatus.toUpperCase())}</b> · Streak: ${state.autopilot.approval_streak}/${state.autopilot.unlock_threshold}</div></div>
        <div class="card-tags">
          <button type="button" class="btn-sm emerald" id="btnApproveEp">✓ Approve Draft</button>
          <button type="button" class="btn-sm danger" id="btnRejectEp">✕ Reject &amp; Teach Brain</button>
          ${liveServer ? `<button type="button" class="btn-sm" id="btnPubIg">IG Publish (Dry-Run)</button><button type="button" class="btn-sm" id="btnPubYt">YT Upload (Dry-Run)</button>` : ''}
        </div>
      </div>
      <div id="rejectReasonWrap" hidden style="display:none;gap:8px;">
        <input id="rejectReasonInput" placeholder="Why reject? (Logged directly to Brain)" style="flex:1;background:var(--surface);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:7px 10px;">
        <button type="button" class="btn-sm danger" id="btnConfirmReject">Confirm Reject</button>
      </div>
      <div id="pubOut" class="muted mono" style="font-size:12px;"></div>
    </section>

    <section>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <h3 style="margin:0;">Chief Automated QA Scorecard</h3>
        <span class="card-tag ${qa.passed ? 'emerald' : 'coral'} tnum">${qa.passed ? 'PASS' : 'BLOCKED'} · ${qa.passed_checks}/${qa.total_checks} (${qa.score}%)</span>
      </div>
      <div class="qa-grid">${(qa.checks || []).map((c) => `<div class="qa-item"><span class="qa-icon ${c.status}">${c.status === 'pass' ? '✓' : c.status === 'warn' ? '!' : '✕'}</span><div><strong>${esc(c.label)}</strong><div class="muted" style="font-size:11.5px;">${esc(c.detail)}</div></div></div>`).join('')}</div>
    </section>

    <section>
      <div class="tele-controls"><strong style="font-size:14px;">Mobile Teleprompter</strong><button type="button" class="chip" id="telePlay">▶ Auto-Scroll</button><label class="muted" style="font-size:12px;">Speed <input id="teleSpeed" type="range" min="1" max="5" value="2"></label></div>
      <div class="tele-box" id="teleBox">${(ep.script || []).map((ln) => `<div class="tele-line"><div class="tele-time">${esc(ln.t)}</div><div class="tele-spoken">${esc(ln.line)}</div><div class="tele-cue">Visual: ${esc(ln.cue)}</div></div>`).join('')}</div>
    </section>

    <section><h3>1-Tap Publishing Package</h3>
      <div class="pkg-grid">
        ${copyBlock('igCap', 'Instagram Caption + Hashtags', igText)}
        ${copyBlock('ytTitle', 'YouTube Shorts Title', ep.youtube?.title || '')}
        ${copyBlock('ytDesc', 'YouTube Description', ep.youtube?.description || '')}
        ${copyBlock('ytPin', 'Pinned Debate Comment', ep.youtube?.pinned_comment || '')}
      </div>
    </section>
  `;

  document.getElementById('btnRenderMp4')?.addEventListener('click', async () => {
    try { await apiJson(`/api/episodes/${ep.id}/render`, { method: 'POST', body: JSON.stringify({}) }); dlg.close(); await refreshServerState(); }
    catch (err) { toastErr(err); }
  });
  document.getElementById('btnReRender')?.addEventListener('click', async () => {
    try { await apiJson(`/api/episodes/${ep.id}/render`, { method: 'POST', body: JSON.stringify({}) }); dlg.close(); await refreshServerState(); }
    catch (err) { toastErr(err); }
  });
  document.getElementById('btnRunMediaQa')?.addEventListener('click', async () => {
    try { await apiJson(`/api/episodes/${ep.id}/qa`, { method: 'POST' }); await refreshServerState(); openEpisode(state.pipeline.episodes.find((x) => x.id === ep.id)); }
    catch (err) { toastErr(err); }
  });
  document.getElementById('btnPubIg')?.addEventListener('click', async () => {
    const r = await apiJson(`/api/episodes/${ep.id}/publish`, { method: 'POST', body: JSON.stringify({ platform: 'instagram', live: false }) });
    document.getElementById('pubOut').textContent = r.detail;
  });
  document.getElementById('btnPubYt')?.addEventListener('click', async () => {
    try {
      const r = await apiJson(`/api/episodes/${ep.id}/publish`, { method: 'POST', body: JSON.stringify({ platform: 'youtube', live: false }) });
      document.getElementById('pubOut').textContent = r.detail;
    } catch (err) { document.getElementById('pubOut').textContent = err.message; }
  });

  document.getElementById('btnApproveEp').addEventListener('click', async () => {
    if (liveServer) {
      await apiJson(`/api/episodes/${ep.id}/approve`, { method: 'POST', body: JSON.stringify({ note: 'Approved in Creator Studio OS' }) });
      await refreshServerState(); openEpisode(state.pipeline.episodes.find((x) => x.id === ep.id));
      return;
    }
    ep.approval = { status: 'approved', note: 'Approved in browser', decided_at: new Date().toISOString() };
    if (['READY', 'EDITED', 'SCRIPTED'].includes(ep.stage)) ep.stage = 'SCHEDULED';
    state.autopilot.approval_streak += 1;
    state.autopilot.approval_log.unshift({ at: todayISO(), episode_id: ep.id, decision: 'approved', note: 'Approved in browser' });
    saveOverlay(); renderAll(); openEpisode(ep);
  });
  document.getElementById('btnRejectEp').addEventListener('click', () => {
    const rw = document.getElementById('rejectReasonWrap'); rw.hidden = false; rw.style.display = 'flex';
    document.getElementById('rejectReasonInput').focus();
  });
  document.getElementById('btnConfirmReject').addEventListener('click', async () => {
    const reason = document.getElementById('rejectReasonInput').value.trim() || 'Needs tighter pacing';
    if (liveServer) {
      await apiJson(`/api/episodes/${ep.id}/reject`, { method: 'POST', body: JSON.stringify({ reason }) });
      await refreshServerState(); openEpisode(state.pipeline.episodes.find((x) => x.id === ep.id));
      return;
    }
    ep.approval = { status: 'rejected', note: reason, decided_at: new Date().toISOString() };
    state.autopilot.approval_streak = 0; state.autopilot.instagram_autopilot_enabled = false;
    state.autopilot.approval_log.unshift({ at: todayISO(), episode_id: ep.id, decision: 'rejected', note: reason });
    state.brain.rejects.unshift({ date: todayISO(), episode_id: ep.id, reason });
    saveOverlay(); renderAll(); openEpisode(ep);
  });

  const tb = document.getElementById('teleBox'), tbtn = document.getElementById('telePlay'), tsp = document.getElementById('teleSpeed');
  tbtn.addEventListener('click', () => {
    if (teleTimer) { clearInterval(teleTimer); teleTimer = null; tbtn.textContent = '▶ Auto-Scroll'; }
    else {
      tbtn.textContent = '⏸ Pause Scroll';
      teleTimer = setInterval(() => {
        tb.scrollTop += Number(tsp.value) * 0.9;
        if (tb.scrollTop + tb.clientHeight >= tb.scrollHeight - 2) { clearInterval(teleTimer); teleTimer = null; tbtn.textContent = '▶ Auto-Scroll'; }
      }, 30);
    }
  });
  if (!dlg.open) dlg.showModal();
}

// ---------- 2. AUTOPILOT ----------
function renderAutopilot() {
  const a = state.autopilot;
  const pct = Math.min(100, Math.round(((a.approval_streak || 0) / (a.unlock_threshold || 10)) * 100));
  const unlocked = (a.approval_streak || 0) >= (a.unlock_threshold || 10);
  document.getElementById('autopilotRoot').innerHTML = `
    <div class="grid-2">
      <article class="card">
        <div class="card-tag ${unlocked ? 'emerald' : 'blue'}">10-APPROVAL SAFETY GATE</div>
        <h2>Instagram Autopilot</h2>
        <div class="streak-meter">
          <div style="display:flex;justify-content:space-between;font-size:13px;"><span>Consecutive approvals</span><strong class="tnum">${a.approval_streak} / ${a.unlock_threshold}</strong></div>
          <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
          <p class="muted" style="margin:0;font-size:12.5px;">${unlocked ? 'Unlocked! You can toggle Instagram Autopilot on. YouTube remains MANUAL ONLY.' : `Approve ${a.unlock_threshold - a.approval_streak} more draft(s) in a row to unlock IG Autopilot.`}</p>
        </div>
        <div class="slot-row"><div><strong>Instagram Auto-Post</strong><div class="muted" style="font-size:11.5px;">Max ${a.daily_ig_api_limit}/day Meta Graph API limit</div></div><label class="switch-label"><input id="swIgAuto" type="checkbox" switch ${a.instagram_autopilot_enabled ? 'checked' : ''} ${unlocked ? '' : 'disabled'}><span>${a.instagram_autopilot_enabled ? 'ON' : unlocked ? 'OFF' : 'LOCKED'}</span></label></div>
        <div class="slot-row"><div><strong>YouTube Shorts Auto-Post</strong><div class="muted" style="font-size:11.5px;">Always waits for explicit OK</div></div><span class="card-tag amber">MANUAL ONLY</span></div>
        <div class="slot-row"><div><strong>Global Posting Pause</strong><div class="muted" style="font-size:11.5px;">Freeze scheduler ticks immediately</div></div><label class="switch-label"><input id="swPaused" type="checkbox" switch ${a.paused ? 'checked' : ''}><span>${a.paused ? 'PAUSED' : 'ACTIVE'}</span></label></div>
      </article>
      <article class="card">
        <div class="card-tag teal">SCHEDULE · ${esc(a.timezone)}</div>
        <h2>Recurring Slots</h2>
        <div class="list-items">${(a.schedule_slots || []).map((s, idx) => `<div class="slot-row"><div><strong>${esc(s.label)}</strong><div class="muted mono" style="font-size:11.5px;">${esc(s.cadence)} · ${esc(s.mode)}</div></div><label class="switch-label"><input type="checkbox" switch data-slot="${idx}" ${s.enabled ? 'checked' : ''}><span class="muted" style="font-size:11.5px;">${s.ask_first ? 'Ask first' : 'Auto'}</span></label></div>`).join('')}</div>
      </article>
    </div>
    <article class="card"><div class="card-tag slate">APPROVAL &amp; PUBLISH AUDIT LOG</div><h2>History</h2>
      ${(a.approval_log || []).length ? `<div class="list-items">${a.approval_log.map((l) => `<div class="list-row" style="grid-template-columns:auto auto 1fr;gap:10px;align-items:center;"><span class="card-tag ${l.decision === 'approved' ? 'emerald' : 'coral'}">${esc(l.decision)}</span><span class="mono" style="font-size:12px;">${esc(l.episode_id)} · ${esc(l.at)}</span><span>${esc(l.note)}</span></div>`).join('')}</div>` : `<div class="empty-box">No approval decisions yet.</div>`}
      ${(state.publish_logs || []).length ? `<h3 style="margin-top:8px;">Publish Events</h3><div class="list-items">${state.publish_logs.map((p) => `<div class="list-row"><span class="card-tag blue">${esc(p.platform)} · ${esc(p.status)}</span><span>${esc(p.episode_id)} — ${esc(p.detail)}</span></div>`).join('')}</div>` : ''}
    </article>`;

  document.getElementById('swIgAuto').addEventListener('change', async (e) => {
    if (liveServer) { await apiJson('/api/autopilot', { method: 'PATCH', body: JSON.stringify({ instagram_autopilot_enabled: e.target.checked }) }); return refreshServerState(); }
    state.autopilot.instagram_autopilot_enabled = e.target.checked; saveOverlay(); renderAutopilot();
  });
  document.getElementById('swPaused').addEventListener('change', async (e) => {
    if (liveServer) { await apiJson('/api/autopilot', { method: 'PATCH', body: JSON.stringify({ paused: e.target.checked }) }); return refreshServerState(); }
    state.autopilot.paused = e.target.checked; saveOverlay(); renderAutopilot();
  });
  document.querySelectorAll('[data-slot]').forEach((chk) => chk.addEventListener('change', async () => {
    state.autopilot.schedule_slots[Number(chk.dataset.slot)].enabled = chk.checked;
    if (liveServer) { await apiJson('/api/autopilot', { method: 'PATCH', body: JSON.stringify({ schedule_slots: state.autopilot.schedule_slots }) }); return refreshServerState(); }
    saveOverlay();
  }));
}

// ---------- 3. BRAIN & TEAM ----------
function renderBrain() {
  const b = state.brain;
  const agents = b.agents || [];
  const activeAgent = agents.find((a) => a.id === activeAgentId) || agents[0];
  const coords = [[50, 14], [84, 34], [84, 68], [50, 86], [16, 68], [16, 34]];
  const linesSvg = agents.map((ag, i) => {
    const [x, y] = coords[i] || [50, 50];
    const hot = ag.id === activeAgent.id;
    return `<line x1="50" y1="50" x2="${x}" y2="${y}" stroke="${hot ? '#4b74ff' : 'rgba(148,163,184,0.28)'}" stroke-width="${hot ? '0.9' : '0.45'}" stroke-dasharray="${hot ? '' : '2 2'}" />`;
  }).join('');
  const subtabs = [['learned', 'Learned'], ['rejects', 'Rejects'], ['style', 'Style'], ['hooks', 'Hooks'], ['captions', 'Captions'], ['edits', 'Edits'], ['rules', 'QA Rules']];

  let tabBody = '';
  if (activeBrainTab === 'learned') {
    tabBody = `<div class="list-items">${(b.learned || []).map((l) => `<div class="list-row"><span class="mono muted" style="font-size:11px;">${esc(l.date)} · ${esc(l.source)}</span><span>${esc(l.note)}</span></div>`).join('')}</div>
      <form id="addLearnedForm" class="ask-form" style="margin-top:8px;"><input name="note" required placeholder="Teach Brain a new rule or lesson..."><button type="submit" class="btn-sm primary">+ Save Lesson</button></form>`;
  } else if (activeBrainTab === 'rejects') {
    tabBody = (b.rejects || []).length ? `<div class="list-items">${b.rejects.map((r) => `<div class="list-row"><span class="mono" style="color:var(--coral);font-size:11px;">${esc(r.date)} · ${esc(r.episode_id)}</span><span>${esc(r.reason)}</span></div>`).join('')}</div>` : `<div class="empty-box">Zero rejections logged yet.</div>`;
  } else if (activeBrainTab === 'style') {
    tabBody = `<div class="list-items"><div class="list-row"><code>${esc(b.style.default_reference)}</code> · ${esc(b.style.resolution)} · ${esc(b.style.fps)}fps · ${esc(b.style.audio_lufs)} LUFS</div><div class="list-row">${esc(b.style.music_rule)}</div></div>`;
  } else if (activeBrainTab === 'hooks') {
    tabBody = `<div class="list-items"><div class="list-row">${esc(b.hooks.two_layer_rule)}</div><div class="list-row">${esc((b.hooks.top_patterns || []).join(' · '))}</div></div>`;
  } else if (activeBrainTab === 'captions') {
    tabBody = `<div class="list-items"><div class="list-row">Max ${esc(b.captions.max_words_per_line)} words/line · Hashtags: ${esc(b.captions.hashtag_min)}–${esc(b.captions.hashtag_max)}</div><div class="list-row">${esc(b.captions.cta_rule)}</div></div>`;
  } else if (activeBrainTab === 'edits') {
    tabBody = `<div class="list-items"><div class="list-row">${esc(b.edits.vfr_to_cfr)}fps CFR · ${esc(b.edits.color_range)} · ${esc(b.edits.qa_contact_sheet)}</div></div>`;
  } else {
    tabBody = `<div class="list-items">${(b.rules || []).map((r) => `<div class="list-row" style="grid-template-columns:auto auto 1fr;gap:8px;align-items:center;"><span class="card-tag ${r.severity === 'blocker' ? 'coral' : 'amber'}">${esc(r.severity)}</span><span class="mono muted" style="font-size:11px;">${esc(r.owner)}</span><span>${esc(r.label)}</span></div>`).join('')}</div>
      <form id="addRuleForm" class="ask-form" style="margin-top:8px;"><input name="label" required placeholder="Add QA rule..."><select name="severity" style="background:var(--raised);border:1px solid var(--border);color:var(--text);border-radius:10px;padding:8px;"><option value="warn">warn</option><option value="blocker">blocker</option></select><button type="submit" class="btn-sm primary">+ Add Rule</button></form>`;
  }

  document.getElementById('brainRoot').innerHTML = `
    <div class="team-layout">
      <div class="orbit-stage"><svg class="orbit-svg" viewBox="0 0 100 100" preserveAspectRatio="none"><circle cx="50" cy="50" r="36" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="0.4" stroke-dasharray="2 2"/><circle cx="50" cy="50" r="22" fill="none" stroke="rgba(75,116,255,0.22)" stroke-width="0.4"/>${linesSvg}</svg>
        <div class="orbit-hub"><div><strong>Your Brain</strong><span>${(b.learned || []).length} notes · ${(b.rules || []).length} rules</span></div></div>
        ${agents.map((ag, i) => `<button type="button" class="orbit-node ${ag.id === activeAgent.id ? 'active' : ''}" data-agent="${esc(ag.id)}" style="left:${coords[i][0]}%;top:${coords[i][1]}%;">${esc(ag.name)}</button>`).join('')}
      </div>
      <article class="card"><div class="card-tag ${esc(activeAgent.accent || 'blue')}">${esc(activeAgent.name.toUpperCase())}</div><h2>${esc(activeAgent.role)}</h2><ul class="clean-list">${(activeAgent.owns || []).map((o) => `<li>${esc(o)}</li>`).join('')}</ul>${copyBlock('agentCli', `Engine (${activeAgent.script})`, `python3 ${activeAgent.script} --help`)}</article>
    </div>
    <article class="card"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;"><h2 style="margin:0;">Shared Page Brain</h2><div class="brain-subtabs">${subtabs.map(([k, lbl]) => `<button type="button" class="chip" data-btab="${k}" aria-pressed="${activeBrainTab === k}">${lbl}</button>`).join('')}</div></div>${tabBody}</article>`;

  document.querySelectorAll('[data-agent]').forEach((btn) => btn.addEventListener('click', () => { activeAgentId = btn.dataset.agent; renderBrain(); }));
  document.querySelectorAll('[data-btab]').forEach((btn) => btn.addEventListener('click', () => { activeBrainTab = btn.dataset.btab; renderBrain(); }));
  document.getElementById('addLearnedForm')?.addEventListener('submit', async (e) => {
    e.preventDefault(); const note = e.target.note.value.trim(); if (!note) return;
    if (liveServer) { await apiJson('/api/brain/lesson', { method: 'POST', body: JSON.stringify({ note }) }); return refreshServerState(); }
    state.brain.learned.unshift({ date: todayISO(), source: 'dashboard', note }); saveOverlay(); renderBrain();
  });
  document.getElementById('addRuleForm')?.addEventListener('submit', async (e) => {
    e.preventDefault(); const label = e.target.label.value.trim(); if (!label) return;
    if (liveServer) { await apiJson('/api/brain/rule', { method: 'POST', body: JSON.stringify({ label, severity: e.target.severity.value }) }); return refreshServerState(); }
    state.brain.rules.push({ id: `rule_${Date.now()}`, label, owner: 'Chief', severity: e.target.severity.value }); saveOverlay(); renderBrain();
  });
}

// ---------- 4. CAROUSELS ----------
function wrapCanvasText(ctx, text, maxWidth) {
  const words = (text || '').split(/\s+/); const lines = []; let line = '';
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > maxWidth && line) { lines.push(line); line = w; } else line = test;
  }
  if (line) lines.push(line); return lines;
}
async function renderSlidePngBytes(car, slide, total) {
  const c = document.createElement('canvas'); c.width = 1080; c.height = 1350;
  const ctx = c.getContext('2d'); const dark = car.theme === 'dark_terminal';
  const pal = dark ? { bg: '#0B0C10', surf: '#141722', text: '#F4F6FB', muted: '#9AA3B8', acc: '#4B74FF', border: '#262B3D' }
    : { bg: '#F2F0E6', surf: '#FFFFFF', text: '#171717', muted: '#5C594F', acc: '#D96B43', border: '#DDD8C8' };
  ctx.fillStyle = pal.bg; ctx.fillRect(0, 0, 1080, 1350);
  ctx.fillStyle = pal.acc; ctx.font = '700 24px ui-monospace, monospace'; ctx.fillText((slide.kicker || '').toUpperCase(), 82, 106);
  ctx.fillStyle = pal.surf; ctx.beginPath(); ctx.roundRect(82, 162, 916, 1010, 36); ctx.fill();
  ctx.strokeStyle = pal.border; ctx.lineWidth = 2; ctx.stroke();
  ctx.fillStyle = pal.acc; ctx.beginPath(); ctx.roundRect(148, 360, 140, 8, 4); ctx.fill();
  ctx.fillStyle = pal.text; ctx.font = '800 68px Inter, -apple-system, sans-serif';
  let y = 468; for (const ln of wrapCanvasText(ctx, slide.headline, 780).slice(0, 5)) { ctx.fillText(ln, 148, y); y += 78; }
  ctx.fillStyle = pal.muted; ctx.font = '500 36px Inter, -apple-system, sans-serif'; y += 30;
  for (const ln of wrapCanvasText(ctx, slide.body, 780).slice(0, 6)) { ctx.fillText(ln, 148, y); y += 52; }
  ctx.font = '500 20px sans-serif'; ctx.fillStyle = pal.muted; ctx.fillText((car.source_credit || '').slice(0, 68), 82, 1266);
  ctx.textAlign = 'right'; ctx.fillStyle = pal.acc; ctx.font = '700 24px ui-monospace, monospace'; ctx.fillText(slide.footer || `${slide.index}/${total}`, 998, 1266);
  const blob = await new Promise((res) => c.toBlob(res, 'image/png'));
  return new Uint8Array(await blob.arrayBuffer());
}

function renderCarousels() {
  const list = state.carousels.carousels || [];
  if (!list.length) {
    document.getElementById('carouselsRoot').innerHTML = `<div class="empty-box">No carousels yet. <button type="button" class="btn-sm primary" id="btnNewCarEmpty">+ New 6-Slide Carousel</button></div>`;
    document.getElementById('btnNewCarEmpty')?.addEventListener('click', () => document.getElementById('newCarouselDialog').showModal());
    return;
  }
  const car = list.find((c) => c.id === activeCarouselId) || list[0];
  activeCarouselId = car.id; if (activeSlideIdx >= car.slides.length) activeSlideIdx = 0;
  const sl = car.slides[activeSlideIdx];
  const fullCap = `${car.caption || ''}\n\n${(car.hashtags || []).join(' ')}`.trim();

  document.getElementById('carouselsRoot').innerHTML = `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">
      <div class="chip-row">${list.map((c) => `<button type="button" class="chip" data-car="${esc(c.id)}" aria-pressed="${c.id === car.id}">${esc(c.id.toUpperCase())} · ${esc(c.title.slice(0, 26))}</button>`).join('')}</div>
      <div class="card-tags">
        <button type="button" class="btn-sm" id="btnToggleCarTheme">${car.theme === 'dark_terminal' ? 'Cream Editorial' : 'Dark Terminal'}</button>
        ${liveServer ? `<button type="button" class="btn-sm emerald" id="btnRenderCarSrv">Render HQ ZIP (Playwright)</button>` : ''}
        ${car.zip_url ? `<a class="btn-sm primary" href="${esc(car.zip_url)}" download style="text-decoration:none;">↓ Download Server ZIP</a>` : `<button type="button" class="btn-sm primary" id="btnDownloadCarZip">↓ Download 6 PNGs ZIP</button>`}
        <button type="button" class="btn-sm" id="btnNewCar">+ New Deck</button>
      </div>
    </div>
    <div class="carousel-layout">
      <div>
        <div class="slide-stage ${esc(car.theme)}">
          <div style="display:flex;justify-content:space-between;align-items:center;"><span class="slide-kicker">${esc(sl.kicker)}</span><span class="mono" style="font-size:11px;opacity:0.7;">${sl.index}/${car.slides.length}</span></div>
          <div class="slide-inner"><div class="slide-bar"></div><h3>${esc(sl.headline)}</h3><p>${esc(sl.body)}</p></div>
          <div class="slide-foot"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(car.source_credit || '')}</span><span class="slide-kicker" style="flex:none;">${esc(sl.footer)}</span></div>
        </div>
        <div class="slide-thumbs">${car.slides.map((s, i) => `<button type="button" class="thumb-btn ${i === activeSlideIdx ? 'active' : ''}" data-sidx="${i}">${i + 1}/${car.slides.length}</button>`).join('')}</div>
      </div>
      <div class="form-stack">
        <article class="card">
          <div class="card-tag blue">EDIT SLIDE ${sl.index} OF ${car.slides.length}</div>
          <label class="field"><span>Kicker</span><input id="slKicker" value="${esc(sl.kicker)}"></label>
          <label class="field"><span>Headline</span><textarea id="slHeadline">${esc(sl.headline)}</textarea></label>
          <label class="field"><span>Body</span><textarea id="slBody">${esc(sl.body)}</textarea></label>
          <div class="two-col"><label class="field"><span>Footer</span><input id="slFooter" value="${esc(sl.footer)}"></label><label class="field"><span>Source Credit</span><input id="carCredit" value="${esc(car.source_credit || '')}"></label></div>
          <label class="field"><span>Caption</span><textarea id="carCaption">${esc(car.caption || '')}</textarea></label>
          <div class="form-actions"><span id="zipStatus" class="muted mono" style="font-size:11.5px;align-self:center;"></span><button type="button" class="btn-sm emerald" id="btnSaveSlide">Save Slide Edits</button></div>
        </article>
        ${copyBlock('carCapCopy', 'IG Caption + Hashtags', fullCap)}
      </div>
    </div>`;

  document.querySelectorAll('[data-car]').forEach((b) => b.addEventListener('click', () => { activeCarouselId = b.dataset.car; activeSlideIdx = 0; renderCarousels(); }));
  document.querySelectorAll('[data-sidx]').forEach((b) => b.addEventListener('click', () => { activeSlideIdx = Number(b.dataset.sidx); renderCarousels(); }));
  document.getElementById('btnToggleCarTheme').addEventListener('click', async () => {
    car.theme = car.theme === 'dark_terminal' ? 'cream_editorial' : 'dark_terminal';
    if (liveServer) { await apiJson(`/api/carousels/${car.id}`, { method: 'PUT', body: JSON.stringify({ deck: car }) }); return refreshServerState(); }
    saveOverlay(); renderCarousels();
  });
  document.getElementById('btnRenderCarSrv')?.addEventListener('click', async () => {
    await apiJson(`/api/carousels/${car.id}/render?theme=${car.theme}`, { method: 'POST' }); await refreshServerState();
  });
  document.getElementById('btnNewCar').addEventListener('click', () => document.getElementById('newCarouselDialog').showModal());
  document.getElementById('btnSaveSlide').addEventListener('click', async () => {
    sl.kicker = document.getElementById('slKicker').value; sl.headline = document.getElementById('slHeadline').value;
    sl.body = document.getElementById('slBody').value; sl.footer = document.getElementById('slFooter').value;
    car.source_credit = document.getElementById('carCredit').value; car.caption = document.getElementById('carCaption').value;
    if (liveServer) { await apiJson(`/api/carousels/${car.id}`, { method: 'PUT', body: JSON.stringify({ deck: car }) }); return refreshServerState(); }
    saveOverlay(); renderCarousels();
  });
  document.getElementById('btnDownloadCarZip')?.addEventListener('click', async () => {
    const st = document.getElementById('zipStatus'); st.textContent = 'Rendering 1080×1350 PNGs…';
    const enc = new TextEncoder(); const files = [];
    for (const s of car.slides) files.push({ name: `slide_${String(s.index).padStart(2, '0')}.png`, data: await renderSlidePngBytes(car, s, car.slides.length) });
    files.push({ name: 'caption.txt', data: enc.encode(fullCap + '\n') }, { name: 'credits.txt', data: enc.encode((car.source_credit || 'Original') + '\n') });
    const zb = buildZipBlob(files); downloadBlob(zb, `${car.id}_${car.theme}.zip`);
    st.textContent = `Downloaded (${Math.round(zb.size / 1024)} KB)`;
  });
}

document.getElementById('newCarouselForm').addEventListener('submit', async (e) => {
  e.preventDefault(); const fd = new FormData(e.target);
  const title = String(fd.get('title')).trim(); const credit = String(fd.get('credit')).trim(); const theme = String(fd.get('theme'));
  if (liveServer) {
    const res = await apiJson('/api/carousels/generate', { method: 'POST', body: JSON.stringify({ title, credit, theme }) });
    activeCarouselId = res.deck.id; activeSlideIdx = 0;
    document.getElementById('newCarouselDialog').close(); e.target.reset();
    return refreshServerState();
  }
  const id = `cr${String((state.carousels.carousels || []).length + 1).padStart(3, '0')}`;
  state.carousels.carousels.unshift({
    id, title, theme, aspect: '4:5', width: 1080, height: 1350, stage: 'DRAFT', source_credit: credit,
    caption: `${title}\n\nSwipe through all 6 slides.`, hashtags: ['#TechIndia', '#AI'],
    slides: [1, 2, 3, 4, 5, 6].map((i) => ({ index: i, kicker: `SLIDE ${i}`, headline: i === 1 ? title : `Point ${i}`, body: 'Edit inline.', footer: `${i}/6` })),
  });
  activeCarouselId = id; activeSlideIdx = 0; saveOverlay();
  document.getElementById('newCarouselDialog').close(); e.target.reset(); renderAll();
});

// ---------- 5. CLIPPING & AUTO-EDIT ----------
function renderClipping() {
  const clips = state.clip_queue.clips || [];
  const jobs = state.clip_queue.auto_edit_jobs || [];
  document.getElementById('clippingRoot').innerHTML = `
    <div class="grid-2">
      <article class="card">
        <div class="card-tag blue">SNIP · TALKING-HEAD AUTO-EDIT</div>
        <h2>Upload Raw Footage → Auto-Edit MP4</h2>
        <div class="timeline"><div class="playhead"></div>
          <div class="track"><span class="mono">VIDEO</span><div class="track-bar"><span class="seg vid" style="left:1%;width:32%"></span><span class="seg vid" style="left:35%;width:27%"></span><span class="seg vid" style="left:64%;width:34%"></span></div></div>
          <div class="track"><span class="mono">CAPTIONS</span><div class="track-bar"><span class="seg cap" style="left:2%;width:22%"></span><span class="seg cap" style="left:26%;width:18%"></span><span class="seg cap" style="left:46%;width:24%"></span><span class="seg cap" style="left:72%;width:25%"></span></div></div>
          <div class="track"><span class="mono">MUSIC</span><div class="track-bar"><span class="seg mus" style="left:0%;width:99%"></span></div></div>
          <div class="track"><span class="mono">ZOOMS</span><div class="track-bar"><span class="seg zoom" style="left:18%;width:10%"></span><span class="seg zoom" style="left:55%;width:12%"></span></div></div>
        </div>
        ${liveServer ? `
          <form id="aeUploadForm" class="form-stack">
            <label class="field"><span>Hook Title Overlay (optional)</span><input name="title" placeholder="e.g. Stop Editing Manually"></label>
            <label class="field"><span>Select raw MP4/MOV file</span><input name="file" type="file" accept="video/*" required></label>
            <button type="submit" class="btn-sm primary">Upload &amp; Auto-Edit (-14 LUFS + Silence Cut)</button>
          </form>` : `<div class="empty-box">Start <code>bash run_studio.sh</code> to upload raw MP4s for real silence-cutting, 9:16 conform, -14 LUFS mastering &amp; Chief contact sheets.</div>`}
      </article>

      <article class="card">
        <div class="card-tag coral">SNIP · PODCAST / LONG-VIDEO CLIPPER</div>
        <h2>Cut Real 9:16 Vertical Clips</h2>
        ${liveServer ? `
          <form id="clipUrlForm" class="form-stack">
            <label class="field"><span>Paste public video / podcast URL (yt-dlp)</span><input name="url" placeholder="https://..."></label>
            <label class="field"><span>OR Upload video/audio file</span><input name="file" type="file" accept="video/*,audio/*"></label>
            <label class="field"><span>Optional SRT / VTT / Whisper JSON (for viral hook scoring)</span><textarea name="transcript" style="min-height:80px;" placeholder="00:00:00,000 --> 00:00:10,000 ..."></textarea></label>
            <button type="submit" class="btn-sm primary">✂ Cut Vertical MP4 Clips</button>
          </form>` : `<div class="empty-box">Start <code>bash run_studio.sh</code> to cut real vertical MP4 clips via <code>yt-dlp</code> + <code>ffmpeg</code>.</div>`}
      </article>
    </div>

    ${clips.length ? `<article class="card"><div class="card-tag emerald">RENDERED CLIPS (${clips.length})</div><div class="pkg-grid">
      ${clips.map((c) => `<div class="list-row">
        <strong>${esc(c.range_label || c.id)} · Score ${esc(c.score)}</strong>
        <div class="muted" style="font-size:12px;">${esc(c.hook_preview || '')}</div>
        ${c.media_url ? `<video class="video-player" style="max-height:300px;margin-top:6px;" controls src="${esc(c.media_url)}"></video><a class="btn-sm" href="${esc(c.media_url)}" download style="text-decoration:none;margin-top:6px;">↓ Download MP4</a>` : ''}
      </div>`).join('')}
    </div></article>` : ''}

    <article class="card"><div class="card-tag slate">AUTO-EDIT JOB HISTORY</div><div class="list-items">
      ${jobs.map((j) => `<div class="list-row" style="grid-template-columns:auto 1fr auto;gap:10px;align-items:center;"><span class="card-tag emerald">${esc(j.status)}</span><div><strong>${esc(j.episode_ref)}</strong> · ${esc(j.raw_removed)} → ${esc(j.final_duration)}</div>${j.media_url ? `<a class="btn-sm" href="${esc(j.media_url)}" download style="text-decoration:none;">↓ MP4</a>` : `<span class="mono muted" style="font-size:11px;">${esc(j.output_file || '')}</span>`}</div>`).join('')}
    </div></article>`;

  document.getElementById('aeUploadForm')?.addEventListener('submit', async (e) => {
    e.preventDefault(); const fd = new FormData(e.target);
    try { await apiJson('/api/auto-edit/upload', { method: 'POST', body: fd }); e.target.reset(); await refreshServerState(); }
    catch (err) { toastErr(err); }
  });
  document.getElementById('clipUrlForm')?.addEventListener('submit', async (e) => {
    e.preventDefault(); const fd = new FormData(e.target);
    const f = fd.get('file'); const url = String(fd.get('url') || '').trim();
    const transcript = String(fd.get('transcript') || '').trim();
    try {
      if (f && f.size > 0) {
        const up = new FormData(); up.append('file', f); up.append('transcript_text', transcript);
        await apiJson('/api/clips/upload', { method: 'POST', body: up });
      } else if (url) {
        await apiJson('/api/clips/url', { method: 'POST', body: JSON.stringify({ url, transcript_text: transcript || null }) });
      } else throw new Error('Provide a video URL or upload a file.');
      e.target.reset(); await refreshServerState();
    } catch (err) { toastErr(err); }
  });
}

// ---------- 6. PERFORMANCE ----------
function lintYtTitle(title, thumb) {
  const t = title.trim(); const issues = [], good = [];
  if (!t) return { issues: ['Enter a YouTube title.'], good: [] };
  if (t.length > 100) issues.push(`${t.length} chars — over 100 limit`);
  else if (t.length > 60) issues.push(`${t.length} chars — desktop cuts near 60`);
  else good.push(`${t.length} chars (inside desktop cut)`);
  const words = (t.toLowerCase().match(/[a-z0-9']+/g) || []);
  const vague = words.filter((w) => TITLE_VAGUE.has(w));
  if (vague.length) issues.push(`Vague: ${[...new Set(vague)].join(', ')}`);
  if (/(?:[₹$€]\s?\d|\d+(?:%|x|×|cr|l|k|m)?)/i.test(t)) good.push('Concrete figure / date');
  else issues.push('Missing concrete number/date');
  if (thumb.trim()) {
    const tw = new Set(words.filter((w) => !TITLE_STOP.has(w)));
    const hw = new Set((thumb.toLowerCase().match(/[a-z0-9']+/g) || []).filter((w) => !TITLE_STOP.has(w)));
    const dup = [...tw].filter((w) => hw.has(w));
    if (dup.length) issues.push(`Duplicates thumbnail word(s): ${dup.join(', ')}`);
    else good.push('Title + thumbnail stay complementary');
  }
  return { issues, good };
}

function renderPerformance() {
  const rows = state.analytics_log.entries || [];
  const outliers = state.research_radar.outliers || [];
  const maxViews = Math.max(1, ...rows.map((r) => Number(r.views || 0)));
  document.getElementById('performanceRoot').innerHTML = `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">
      <div><h2 style="margin:0;">48h Performance &amp; Live Kestrel Radar</h2><div class="muted" style="font-size:13px;">Real entries &amp; real HN/RSS/YT-dlp leads only.</div></div>
      <div class="card-tags">
        ${liveServer ? `<button type="button" class="btn-sm" id="btnKestrelScan">🔎 Scan Live News Now</button>` : ''}
        <button type="button" class="btn-sm primary" id="btnOpenMetricDlg">+ Log 48h Metrics</button>
      </div>
    </div>
    ${rows.length ? `<article class="card"><div class="bar-chart">${rows.map((r) => `<div class="bar-col"><span class="bar-val">${esc(r.views || 0)}</span><div class="bar-fill" style="height:${Math.max(6, Math.round((Number(r.views || 0) / maxViews) * 100))}%"></div><span class="bar-lbl">${esc(r.episode_id)}</span></div>`).join('')}</div></article>` : `<div class="empty-box">No 48h metrics logged yet.</div>`}
    <div class="grid-2">
      <article class="card"><div class="card-tag slate">KESTREL · RESEARCH RADAR (${outliers.length})</div><div class="list-items">
        ${outliers.slice(0, 12).map((o) => `<div class="list-row">
          <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;"><strong>${esc(o.topic)}</strong><span class="card-tag blue">${esc(o.status)}</span></div>
          <div class="muted" style="font-size:12px;">${esc(o.source)} · ${esc(o.date)} ${o.summary ? `— ${esc(o.summary)}` : ''}</div>
          <div class="card-tags" style="margin-top:4px;">
            <a class="btn-sm ghost" href="${esc(o.url)}" target="_blank" rel="noopener" style="text-decoration:none;">Source ↗</a>
            ${liveServer && o.status === 'DISCOVERED' ? `<button type="button" class="btn-sm primary" data-draft-lead="${esc(o.id)}">✎ Draft Reel from Lead</button>` : ''}
          </div>
        </div>`).join('')}
      </div></article>
      <article class="card"><div class="card-tag amber">QUILL · LIVE TITLE + THUMB LINTER</div>
        <label class="field"><span>YouTube Shorts Title</span><input id="lintTitle" value="Meesho Runs 65% of Tech Pods With AI Agents (The Catch) #Shorts"></label>
        <label class="field"><span>Thumbnail Overlay</span><input id="lintThumb" value="1 DEV = FULL POD?"></label>
        <div id="lintOut" class="list-items"></div>
      </article>
    </div>`;

  document.getElementById('btnKestrelScan')?.addEventListener('click', async () => {
    await apiJson('/api/research/run', { method: 'POST', body: JSON.stringify({ query: 'AI' }) }); await refreshServerState();
  });
  document.querySelectorAll('[data-draft-lead]').forEach((btn) => btn.addEventListener('click', async () => {
    try { await apiJson(`/api/research/draft/${btn.dataset.draftLead}`, { method: 'POST' }); await refreshServerState(); jumpToTab('tab-board'); }
    catch (err) { toastErr(err); }
  }));
  document.getElementById('btnOpenMetricDlg').addEventListener('click', () => {
    document.getElementById('metricEpSelect').innerHTML = (state.pipeline.episodes || []).map((e) => `<option value="${esc(e.id)}">${esc(e.id.toUpperCase())} — ${esc(e.title.slice(0, 30))}</option>`).join('');
    document.querySelector('#metricForm input[name="date"]').value = todayISO();
    document.getElementById('metricDialog').showModal();
  });
  function updLint() {
    const r = lintYtTitle(document.getElementById('lintTitle').value, document.getElementById('lintThumb').value);
    document.getElementById('lintOut').innerHTML = r.good.map((g) => `<div class="qa-item"><span class="qa-icon pass">✓</span><span>${esc(g)}</span></div>`).join('') + r.issues.map((i) => `<div class="qa-item"><span class="qa-icon warn">!</span><span>${esc(i)}</span></div>`).join('');
  }
  updLint(); document.getElementById('lintTitle').addEventListener('input', updLint); document.getElementById('lintThumb').addEventListener('input', updLint);
}

document.getElementById('metricForm').addEventListener('submit', async (e) => {
  e.preventDefault(); const fd = new FormData(e.target);
  const payload = {
    episode_id: String(fd.get('episode_id')), platform: String(fd.get('platform')),
    views: Number(fd.get('views')), hold_3s: Number(fd.get('hold_3s')), avg_pct: Number(fd.get('avg_pct')),
    saves: Number(fd.get('saves')), shares: Number(fd.get('shares')), date: String(fd.get('date')), lesson: String(fd.get('lesson') || ''),
  };
  if (liveServer) { await apiJson('/api/analytics', { method: 'POST', body: JSON.stringify(payload) }); document.getElementById('metricDialog').close(); return refreshServerState(); }
  state.analytics_log.entries.push(payload);
  const ep = (state.pipeline.episodes || []).find((x) => x.id === payload.episode_id); if (ep) { ep.stage = 'POSTED'; ep.metrics = payload; }
  if (payload.lesson) state.brain.learned.unshift({ date: payload.date, source: payload.episode_id, note: payload.lesson });
  saveOverlay(); document.getElementById('metricDialog').close(); renderAll();
});

// ---------- 7. PING (Real Meta Webhook + Simulator) ----------
function matchPingComment(text) {
  const low = text.toLowerCase();
  for (const t of state.ping.triggers || []) {
    if (!t.active) continue;
    for (const term of [t.keyword, ...(t.aliases || [])]) {
      const clean = term.trim().toLowerCase();
      if (clean && new RegExp(`\\b${clean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(low)) {
        const list = t.public_replies || ['Sent!'];
        return { keyword: t.keyword, public_reply: list[Math.floor(Math.random() * list.length)], dm_message: t.dm_message };
      }
    }
  }
  return null;
}

function renderPing() {
  const trigs = state.ping.triggers || [];
  const logs = state.ping_logs || [];
  document.getElementById('pingRoot').innerHTML = `
    <div class="grid-2">
      <article class="card">
        <div class="card-tag teal">PING · ${liveServer ? 'LIVE WEBHOOK ENDPOINT (/webhooks/instagram)' : 'SIMULATOR'}</div>
        <h2>Test Comment → Public Reply + DM</h2>
        <form id="pingTestForm" class="ask-form"><input id="pingCommentInput" value="Bhai SETUP bhejo"><button type="submit" class="btn-sm primary">${liveServer ? 'Send Through Webhook' : 'Test Match'}</button></form>
        <div id="pingTestOut" class="list-items"></div>
      </article>
      <article class="card"><div class="card-tag blue">ADD KEYWORD TRIGGER</div><h2>New Auto-DM Rule</h2>
        <form id="pingAddForm" class="form-stack">
          <div class="two-col"><label class="field"><span>Keyword</span><input name="keyword" required placeholder="PROMPTS"></label><label class="field"><span>Link</span><input name="link" required placeholder="https://..."></label></div>
          <label class="field"><span>DM Message</span><textarea name="dm" required placeholder="Hey! Yeh raha link..."></textarea></label>
          <div class="form-actions"><button type="submit" class="btn-sm emerald">+ Add Trigger</button></div>
        </form>
      </article>
    </div>
    <div class="grid-2">${trigs.map((t, idx) => `<article class="card"><div style="display:flex;justify-content:space-between;align-items:center;"><span class="card-tag ${t.active ? 'emerald' : 'slate'}">${esc(t.keyword)}</span><label class="switch-label"><input type="checkbox" switch data-trig="${idx}" ${t.active ? 'checked' : ''}><span class="muted" style="font-size:11.5px;">${t.active ? 'Active' : 'Paused'}</span></label></div><div class="list-row"><span class="mono muted" style="font-size:10.5px;">DM PAYLOAD</span><span style="white-space:pre-line;">${esc(t.dm_message)}</span></div></article>`).join('')}</div>
    ${logs.length ? `<article class="card"><div class="card-tag slate">SQLITE WEBHOOK EVENT LOGS (${logs.length})</div><div class="list-items">${logs.map((l) => `<div class="list-row" style="grid-template-columns:auto 1fr auto;gap:10px;align-items:center;"><span class="card-tag ${l.matched_keyword ? 'emerald' : 'slate'}">${esc(l.matched_keyword || 'NO MATCH')}</span><span>"${esc(l.comment_text)}" → ${esc(l.public_reply || 'ignored')}</span><span class="mono muted" style="font-size:11px;">${esc(l.mode)}</span></div>`).join('')}</div></article>` : ''}`;

  document.getElementById('pingTestForm').addEventListener('submit', async (e) => {
    e.preventDefault(); const comment = document.getElementById('pingCommentInput').value;
    if (liveServer) {
      const res = await apiJson('/api/ping/simulate', { method: 'POST', body: JSON.stringify({ comment }) });
      state.ping_logs = res.logs;
      const r0 = res.results[0];
      document.getElementById('pingTestOut').innerHTML = r0?.matched ? `<div class="list-row"><span class="card-tag emerald">WEBHOOK ${esc(r0.mode)}</span><span>Matched <b>${esc(r0.keyword)}</b> → "${esc(r0.public_reply)}"</span></div>` : `<div class="empty-box">No active keyword matched.</div>`;
      renderPing(); return;
    }
    const h = matchPingComment(comment);
    document.getElementById('pingTestOut').innerHTML = h ? `<div class="list-row"><span class="card-tag emerald">MATCHED: ${esc(h.keyword)}</span><span>"${esc(h.public_reply)}"</span></div>` : `<div class="empty-box">No match.</div>`;
  });
  document.querySelectorAll('[data-trig]').forEach((chk) => chk.addEventListener('change', async () => {
    if (liveServer) { await apiJson(`/api/ping/triggers/${chk.dataset.trig}?active=${chk.checked}`, { method: 'PATCH' }); return refreshServerState(); }
    state.ping.triggers[Number(chk.dataset.trig)].active = chk.checked; saveOverlay(); renderPing();
  }));
  document.getElementById('pingAddForm').addEventListener('submit', async (e) => {
    e.preventDefault(); const fd = new FormData(e.target);
    if (liveServer) {
      await apiJson('/api/ping/trigger', { method: 'POST', body: JSON.stringify({ keyword: fd.get('keyword'), link: fd.get('link'), dm_message: fd.get('dm') }) });
      return refreshServerState();
    }
    state.ping.triggers.push({ id: `trig_${Date.now()}`, keyword: String(fd.get('keyword')).toUpperCase(), aliases: [], active: true, public_replies: ['Sent!'], dm_message: String(fd.get('dm')), link: String(fd.get('link')) });
    saveOverlay(); renderPing();
  });
}

// ---------- 8. REFERENCES & 9. EXPORTS ----------
function renderReferences() {
  document.getElementById('refGrid').innerHTML = (state.registry.references || []).map((r) => `
    <article class="card"><div style="display:flex;justify-content:space-between;align-items:center;"><span class="card-tag ${r.default ? 'emerald' : 'blue'}">${r.default ? 'DEFAULT · ACTIVE' : 'ACTIVE'}</span><span class="mono muted" style="font-size:11.5px;">${esc(r.resolution)} · ${esc(r.fps)}fps</span></div><h2>${esc(r.name)}</h2>${r.preview_sheet ? `<img class="ref-img" src="${esc(r.preview_sheet)}" alt="${esc(r.name)}">` : ''}<div class="muted" style="font-size:12.5px;">Source: <a href="${esc(r.source_url)}" target="_blank" rel="noopener" style="color:var(--blue-soft);">${esc(r.source_creator)} ↗</a></div></article>`).join('');
}
function renderExportButtons() {
  const names = ['pipeline', 'brain', 'autopilot', 'carousels', 'ping', 'analytics_log'];
  const wrap = document.getElementById('exportButtons');
  wrap.innerHTML = names.map((n) => `<button type="button" class="btn-sm" data-exp="${n}">↓ ${n}.json</button>`).join('');
  wrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    downloadBlob(new Blob([JSON.stringify(state[b.dataset.exp], null, 2) + '\n'], { type: 'application/json' }), `${b.dataset.exp}.json`);
  }));
}
document.getElementById('btnExportBundle').addEventListener('click', () => {
  if (liveServer) { location.href = '/api/export/bundle'; return; }
  const enc = new TextEncoder();
  const files = ['pipeline', 'brain', 'autopilot', 'carousels', 'ping', 'analytics_log'].map((n) => ({ name: `data/${n}.json`, data: enc.encode(JSON.stringify(state[n], null, 2) + '\n') }));
  downloadBlob(buildZipBlob(files), `creator-studio-state-${todayISO()}.zip`);
});
document.getElementById('btnResetLocal').addEventListener('click', () => {
  localStorage.removeItem(STORAGE_KEY); state = deepClone(baseState); dirtyCount = 0; renderAll();
});

function renderAll() {
  renderSyncBanner(); renderLiveBar(); renderTopBar(); renderBoard();
  renderAutopilot(); renderBrain(); renderCarousels(); renderClipping();
  renderPerformance(); renderPing(); renderReferences(); renderExportButtons();
}

async function init() {
  const savedTheme = localStorage.getItem(THEME_KEY);
  if (savedTheme) applyTheme(savedTheme);
  liveServer = await detectServer();
  if (liveServer) {
    await refreshServerState();
    return;
  }
  const loaded = await Promise.all(DATA_FILES.map((k) => fetch(`data/${k}.json`).then((r) => r.json())));
  DATA_FILES.forEach((k, i) => { baseState[k] = loaded[i]; });
  state = deepClone(baseState);
  try {
    const ov = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
    if (ov) { Object.keys(ov).forEach((k) => { if (k !== 'dirtyCount' && ov[k]) state[k] = ov[k]; }); dirtyCount = ov.dirtyCount || 0; }
  } catch { /* ignore */ }
  renderAll();
}

init().catch((err) => {
  document.getElementById('boardColumns').innerHTML = `<div class="empty-box" style="grid-column:1/-1;">Failed to load Creator Studio OS: ${esc(err.message)}</div>`;
});
