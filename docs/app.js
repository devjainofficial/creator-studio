// Creator Studio OS — Katran-style Autonomous Content Hub (Zero external deps)
import { buildZipBlob } from './zip.js';

if (!('switch' in HTMLInputElement.prototype)) {
  document.documentElement.classList.add('no-native-switch');
}

const STORAGE_KEY = 'creator_studio_os_overlay_v1';
const THEME_KEY = 'creator_studio_os_theme';

const MODES = ['ALL', 'talking-head', 'faceless', 'clip'];
const STAGES = ['ALL', 'IDEA', 'SCRIPTED', 'RECORDED', 'EDITED', 'READY', 'SCHEDULED', 'POSTED'];
const STAGE_COLOR = {
  IDEA: 'blue', SCRIPTED: 'amber', RECORDED: 'amber', EDITED: 'blue',
  READY: 'emerald', SCHEDULED: 'teal', POSTED: 'emerald',
};
const MODE_LABEL = {
  'talking-head': 'Talking-Head',
  faceless: 'Faceless B-Roll',
  clip: 'Clip',
  carousel: 'Carousel',
};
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

const DATA_FILES = [
  'pipeline', 'analytics_log', 'brain', 'autopilot',
  'carousels', 'ping', 'clip_queue', 'research_radar', 'registry',
];

// ---------- Helpers ----------
function esc(s = '') {
  return String(s).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function saveOverlay() {
  const overlay = {
    pipeline: state.pipeline,
    analytics_log: state.analytics_log,
    brain: state.brain,
    autopilot: state.autopilot,
    carousels: state.carousels,
    ping: state.ping,
    clip_queue: state.clip_queue,
    dirtyCount: dirtyCount + 1,
  };
  dirtyCount = overlay.dirtyCount;
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(overlay)); } catch { /* quota */ }
  renderSyncBanner();
  renderTopBar();
}

function loadOverlay() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function renderSyncBanner() {
  const banner = document.getElementById('syncBanner');
  if (dirtyCount > 0) {
    banner.hidden = false;
    document.getElementById('syncBannerText').textContent =
      `${dirtyCount} local edit${dirtyCount === 1 ? '' : 's'} saved in this browser. Export JSON Bundle to commit back to data/.`;
  } else {
    banner.hidden = true;
  }
}

// ---------- Theme toggle ----------
function applyTheme(choice) {
  if (choice === 'light' || choice === 'dark') {
    document.documentElement.setAttribute('data-theme', choice);
    localStorage.setItem(THEME_KEY, choice);
  } else {
    document.documentElement.removeAttribute('data-theme');
    localStorage.removeItem(THEME_KEY);
  }
  const btn = document.getElementById('themeToggle');
  const cur = document.documentElement.getAttribute('data-theme');
  btn.textContent = cur === 'light' ? '☾ Dark' : cur === 'dark' ? '☀ Light' : '◐ Theme';
}

document.getElementById('themeToggle').addEventListener('click', () => {
  const cur = document.documentElement.getAttribute('data-theme');
  if (!cur) {
    const prefersDark = matchMedia('(prefers-color-scheme: dark)').matches;
    applyTheme(prefersDark ? 'light' : 'dark');
  } else {
    applyTheme(cur === 'dark' ? 'light' : 'dark');
  }
});

// ---------- Copy button (Invoker Commands + legacy fallback) ----------
function legacyCopy(text) {
  const prev = document.activeElement;
  const field = Object.assign(document.createElement('textarea'), { value: text });
  field.setAttribute('readonly', '');
  field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
  document.body.append(field);
  field.select();
  try { return document.execCommand('copy'); } finally {
    field.remove();
    prev?.focus({ preventScroll: true });
  }
}

function reportCopy(button, ok) {
  const tip = button.nextElementSibling;
  if (!tip) return;
  clearTimeout(copyTimers.get(button));
  button.removeAttribute('data-copied');
  button.removeAttribute('data-failed');
  let msg = ok ? 'Copied' : 'Copy failed';
  if (msg === lastCopyMessage) msg += '\u00A0';
  lastCopyMessage = msg;
  tip.textContent = '';
  void button.offsetWidth;
  button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
  requestAnimationFrame(() => { tip.textContent = msg; });
  copyTimers.set(button, setTimeout(() => {
    button.removeAttribute('data-copied');
    button.removeAttribute('data-failed');
    tip.textContent = '';
  }, 1800));
}

async function doCopy(button, target) {
  const text = target.matches('input, textarea') ? target.value : target.innerText.trim();
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    reportCopy(button, true);
  } catch {
    reportCopy(button, legacyCopy(text));
  }
}

if ('CommandEvent' in window) {
  document.addEventListener('command', (ev) => {
    if (ev.command === '--copy') doCopy(ev.source, ev.target);
  }, true);
} else {
  document.addEventListener('click', (ev) => {
    if (ev.defaultPrevented) return;
    const btn = ev.target.closest('button[command="--copy"]');
    if (!btn) return;
    const target = document.getElementById(btn.getAttribute('commandfor'));
    if (target) doCopy(btn, target);
  });
}

function copyBlock(id, label, text) {
  return `
    <div class="copy-block">
      <div class="copy-head">
        <span class="mono">${esc(label)}</span>
        <span class="copy">
          <button type="button" class="copy-button" command="--copy" commandfor="${esc(id)}" aria-label="Copy ${esc(label)}">Copy</button>
          <span class="tip" role="status"></span>
        </span>
      </div>
      <pre><code id="${esc(id)}">${esc(text)}</code></pre>
    </div>`;
}

// ---------- Tabs with hidden="until-found" + beforematch ----------
const tabs = [...document.querySelectorAll('[role="tab"]')];
const panels = [...document.querySelectorAll('[role="tabpanel"]')];

function selectTab(selected, focus = false) {
  tabs.forEach((tab, i) => {
    const isSel = tab === selected;
    tab.ariaSelected = String(isSel);
    tab.tabIndex = isSel ? 0 : -1;
    const panel = panels[i];
    if (isSel) {
      panel.hidden = false;
      panel.tabIndex = 0;
    } else {
      panel.hidden = 'until-found';
      panel.removeAttribute('tabindex');
    }
  });
  selected.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (focus) selected.focus();
}

function jumpToTab(tabId) {
  const tab = document.getElementById(tabId);
  if (tab) selectTab(tab);
}

tabs.forEach((tab, idx) => {
  tab.tabIndex = idx === 0 ? 0 : -1;
  tab.addEventListener('click', () => selectTab(tab));
  tab.addEventListener('keydown', (e) => {
    let next = idx;
    if (e.key === 'ArrowRight') next = (idx + 1) % tabs.length;
    else if (e.key === 'ArrowLeft') next = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = tabs.length - 1;
    else return;
    e.preventDefault();
    selectTab(tabs[next], true);
  });
  panels[idx].addEventListener('beforematch', () => selectTab(tab));
});

// ---------- Light-dismiss fallback for <dialog closedby="any"> ----------
document.querySelectorAll('dialog').forEach((dlg) => {
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    dlg.addEventListener('click', (ev) => {
      if (ev.target !== dlg) return;
      const r = dlg.getBoundingClientRect();
      const inside = r.top <= ev.clientY && ev.clientY <= r.bottom && r.left <= ev.clientX && ev.clientX <= r.right;
      if (!inside) dlg.close();
    });
  }
});
document.getElementById('epDialog').addEventListener('close', () => {
  if (teleTimer) { clearInterval(teleTimer); teleTimer = null; }
});

// ---------- Chief QA (live JS mirror of scripts/chief_qa.py) ----------
function computeChiefQA(ep) {
  const checks = [];
  const lines = ep.script || [];
  const spoken = lines.map((l) => l.line || '').join(' ');
  const igCap = ep.instagram?.caption || '';
  const igTags = ep.instagram?.hashtags || [];
  const ytTitle = ep.youtube?.title || '';
  const ytDesc = ep.youtube?.description || '';
  const firstT = (lines[0]?.t || '').trim();
  const numMatch = firstT.match(/\d+(?:\.\d+)?/);
  const hookOk = Boolean(numMatch && parseFloat(numMatch[0]) === 0);
  checks.push({
    label: 'Hook lands at 0s',
    status: hookOk && lines.length ? 'pass' : 'fail',
    detail: hookOk ? `First beat ${firstT}` : 'Missing 0s opener',
  });

  const corpus = `${spoken} ${igCap} ${ytTitle} ${ytDesc}`.toLowerCase();
  const hits = BANNED_BUZZWORDS.filter((w) => new RegExp(`\\b${w}\\b`, 'i').test(corpus));
  checks.push({
    label: 'Zero AI-slop words',
    status: hits.length === 0 ? 'pass' : 'fail',
    detail: hits.length ? `Found: ${hits.join(', ')}` : 'Clean Hinglish voice',
  });

  const longBeats = lines.filter((l) => (l.line || '').trim().split(/\s+/).length > 24);
  checks.push({
    label: 'Mute-readable beat length',
    status: longBeats.length === 0 ? 'pass' : 'warn',
    detail: longBeats.length ? `Trim: ${longBeats.map((b) => b.t).join(', ')}` : `${lines.length} crisp beats`,
  });

  const figures = (spoken + ' ' + ytTitle).match(/(?:[₹$€]\s?\d[\d,.]*|\d[\d,.]*(?:%|x|×|cr|lakh|k|m|b|s|d)?)/gi) || [];
  checks.push({
    label: 'Concrete figure / date',
    status: figures.length ? 'pass' : 'warn',
    detail: figures.length ? [...new Set(figures)].slice(0, 4).join(', ') : 'No number detected',
  });

  const isNews = /news/i.test(ep.pillar || '') || (ep.sources || []).length > 0;
  const hasCred = (ep.credits || []).length > 0 || (ep.sources || []).length > 0;
  checks.push({
    label: 'Source saved & credited',
    status: (!isNews || hasCred) ? 'pass' : 'fail',
    detail: hasCred ? `${(ep.credits || ep.sources).length} source(s)` : 'Original take',
  });

  checks.push({
    label: 'IG hashtags (3–5 rule)',
    status: (igTags.length >= 3 && igTags.length <= 5) ? 'pass' : 'warn',
    detail: `${igTags.length} tag(s)`,
  });

  checks.push({
    label: 'YT title ≤ 70 chars',
    status: ytTitle.length > 0 && ytTitle.length <= 70 ? 'pass' : 'warn',
    detail: `${ytTitle.length} chars`,
  });

  const validRefs = new Set((state.registry.references || []).map((r) => r.id));
  checks.push({
    label: 'Style ref exists',
    status: validRefs.has(ep.reference) ? 'pass' : 'fail',
    detail: ep.reference || 'none',
  });

  const failed = checks.some((c) => c.status === 'fail');
  const passed = checks.filter((c) => c.status === 'pass').length;
  return { passed: !failed, score: Math.round((passed / checks.length) * 100), passed_checks: passed, total_checks: checks.length, checks };
}

// ---------- Top bar ----------
function renderTopBar() {
  const eps = state.pipeline.episodes || [];
  const needs = eps.filter((e) => (e.approval?.status || 'pending') === 'pending' && ['IDEA', 'SCRIPTED', 'READY'].includes(e.stage)).length;
  const auto = state.autopilot;
  const streak = auto.approval_streak || 0;
  const need = auto.unlock_threshold || 10;

  document.getElementById('topStatusPills').innerHTML = `
    <span class="pill ${needs ? 'amber' : 'emerald'} tnum">Needs you: ${needs}</span>
    <span class="pill ${auto.instagram_autopilot_enabled ? 'emerald' : 'blue'} tnum">Autopilot: ${auto.instagram_autopilot_enabled ? 'IG ON' : `${streak}/${need} Locked`}</span>
  `;

  const links = state.pipeline.channel?.drive_links || {};
  const map = [['inbox', '↑ Inbox'], ['exports', '↓ Exports'], ['scripts', '✎ Scripts'], ['references', '★ Refs']];
  document.getElementById('driveLinks').innerHTML = map
    .filter(([k]) => links[k])
    .map(([k, lbl]) => `<a class="link-pill" href="${esc(links[k])}" target="_blank" rel="noopener">${lbl}</a>`)
    .join('');
}

// ---------- 1. BOARD ----------
function renderBoard() {
  const eps = state.pipeline.episodes || [];
  const auto = state.autopilot;
  const cars = state.carousels.carousels || [];
  const trigs = (state.ping.triggers || []).filter((t) => t.active).length;

  const needsCount = eps.filter((e) => ['IDEA', 'SCRIPTED', 'READY'].includes(e.stage) && (e.approval?.status || 'pending') !== 'approved').length;
  document.getElementById('statsRow').innerHTML = `
    <div class="stat-card amber"><div class="lbl">Needs You</div><div class="val">${needsCount}</div><div class="sub">Drafts waiting review</div></div>
    <div class="stat-card blue"><div class="lbl">Carousels</div><div class="val">${cars.length}</div><div class="sub">4:5 decks ready to ZIP</div></div>
    <div class="stat-card ${auto.instagram_autopilot_enabled ? 'emerald' : ''}"><div class="lbl">Approval Streak</div><div class="val">${auto.approval_streak}/${auto.unlock_threshold}</div><div class="sub">${auto.instagram_autopilot_enabled ? 'IG Autopilot unlocked' : 'IG unlocks at 10'}</div></div>
    <div class="stat-card"><div class="lbl">Brain Memory</div><div class="val">${(state.brain.learned || []).length + (state.brain.rejects || []).length}</div><div class="sub">${(state.brain.rules || []).length} active QA rules</div></div>
    <div class="stat-card emerald"><div class="lbl">Ping Triggers</div><div class="val">${trigs}</div><div class="sub">Auto-DM keyword rules</div></div>
  `;

  // Quick Ask chips
  const quickPrompts = ['qa ep002', 'autopilot', 'brain', 'comment SETUP', 'carousel', 'clips'];
  const qWrap = document.getElementById('askQuickChips');
  qWrap.innerHTML = quickPrompts.map((p) => `<button type="button" class="chip" data-q="${esc(p)}">${esc(p)}</button>`).join('');
  qWrap.querySelectorAll('button').forEach((b) => {
    b.addEventListener('click', () => {
      document.getElementById('askInput').value = b.dataset.q;
      runAsk(b.dataset.q);
    });
  });

  // Filters
  const mWrap = document.getElementById('modeFilters');
  mWrap.innerHTML = MODES.map((m) => `<button type="button" class="chip" data-mode="${m}" aria-pressed="${m === activeMode}">${m === 'ALL' ? 'All' : (MODE_LABEL[m] || m)}</button>`).join('');
  mWrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    activeMode = b.dataset.mode; renderBoard();
  }));

  const sWrap = document.getElementById('stageFilters');
  sWrap.innerHTML = STAGES.map((st) => `<button type="button" class="chip" data-stage="${st}" aria-pressed="${st === activeStage}">${st}</button>`).join('');
  sWrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    activeStage = b.dataset.stage; renderBoard();
  }));

  const filtered = eps.filter((ep) =>
    (activeMode === 'ALL' || (ep.mode || 'talking-head') === activeMode) &&
    (activeStage === 'ALL' || ep.stage === activeStage)
  );

  const buckets = [
    { key: 'needs', title: 'Needs You', dot: 'amber', items: filtered.filter((e) => ['IDEA', 'SCRIPTED', 'READY'].includes(e.stage)) },
    { key: 'making', title: 'Making', dot: 'blue', items: filtered.filter((e) => ['RECORDED', 'EDITED', 'MAKING'].includes(e.stage)) },
    { key: 'sched', title: 'Scheduled & Posted', dot: 'emerald', items: filtered.filter((e) => ['SCHEDULED', 'POSTED'].includes(e.stage)) },
  ];

  document.getElementById('boardColumns').innerHTML = buckets.map((col) => `
    <section class="kanban-col" aria-label="${esc(col.title)}">
      <div class="col-head">
        <div class="col-title"><span class="dot ${col.dot}"></span>${esc(col.title)}</div>
        <span class="col-count tnum">${col.items.length}</span>
      </div>
      ${col.items.length ? col.items.map((ep) => {
        const qa = computeChiefQA(ep);
        const appStatus = ep.approval?.status || 'pending';
        return `
          <article class="card ep-card ${ep.stage === 'READY' ? 'ep-ready' : ''} ${appStatus === 'rejected' ? 'ep-rejected' : ''}" data-ep="${esc(ep.id)}">
            <div class="card-tags">
              <span class="card-tag ${STAGE_COLOR[ep.stage] || 'blue'}">${esc(ep.stage)}</span>
              <span class="card-tag slate">${esc(MODE_LABEL[ep.mode] || ep.mode || 'Talking-Head')}</span>
              <span class="card-tag ${qa.passed ? 'emerald' : 'coral'} tnum">QA ${qa.score}%</span>
              ${appStatus === 'approved' ? '<span class="card-tag emerald">APPROVED</span>' : ''}
              ${appStatus === 'rejected' ? '<span class="card-tag coral">REJECTED</span>' : ''}
            </div>
            <h2>${esc(ep.title)}</h2>
            <div class="ep-meta">
              <span class="mono">${esc(ep.id.toUpperCase())}</span>
              <span>${esc(ep.duration || 'TBD')}</span>
              <span><code>${esc(ep.reference)}</code></span>
            </div>
            ${ep.scheduled_for ? `<div class="muted mono" style="font-size:11px;">Slot: ${esc(ep.scheduled_for.slice(0, 16).replace('T', ' '))}</div>` : ''}
            <button type="button" class="btn-open">Open Draft, QA &amp; Teleprompter →</button>
          </article>`;
      }).join('') : `<div class="col-empty">No items here yet.</div>`}
    </section>
  `).join('');

  document.querySelectorAll('.ep-card').forEach((card) => {
    const ep = eps.find((e) => e.id === card.dataset.ep);
    card.addEventListener('click', () => openEpisode(ep));
  });
}

function runAsk(raw) {
  const q = raw.trim().toLowerCase();
  const out = document.getElementById('askOutput');
  if (!q) { out.hidden = true; return; }
  out.hidden = false;

  if (/qa|chief|slop|check/.test(q)) {
    const epMatch = q.match(/\b(ep\d+)\b/);
    const targets = (state.pipeline.episodes || []).filter((e) => !epMatch || e.id === epMatch[1]);
    out.innerHTML = targets.map((e) => {
      const qa = computeChiefQA(e);
      return `<div><strong>Chief QA · ${esc(e.id.toUpperCase())}:</strong> <span class="card-tag ${qa.passed ? 'emerald' : 'coral'}">${qa.passed ? 'PASS' : 'BLOCKED'} ${qa.score}%</span> (${qa.passed_checks}/${qa.total_checks}) — ${esc(e.title)}</div>`;
    }).join('') + `<div class="mono muted">CLI: python3 scripts/studio.py qa --write --sync</div>`;
    return;
  }
  if (/autopilot|pilot|streak|schedule/.test(q)) {
    const a = state.autopilot;
    out.innerHTML = `<div><strong>Pilot Status:</strong> Streak <b>${a.approval_streak}/${a.unlock_threshold}</b> · IG Autopilot <b>${a.instagram_autopilot_enabled ? 'ON' : 'LOCKED'}</b> · YouTube <b>ALWAYS MANUAL</b>. <button type="button" class="btn-sm" data-jump="tab-autopilot">Open Autopilot →</button></div>`;
    out.querySelector('[data-jump]')?.addEventListener('click', () => jumpToTab('tab-autopilot'));
    return;
  }
  if (/comment|ping|dm|setup|meesho|guide/.test(q)) {
    const hit = matchPingComment(raw);
    if (hit) {
      out.innerHTML = `<div><strong>Ping matched "${esc(hit.keyword)}":</strong> Reply → <em>"${esc(hit.public_reply)}"</em> · DM preview ready. <button type="button" class="btn-sm" data-jump="tab-ping">Open Ping →</button></div>`;
      out.querySelector('[data-jump]')?.addEventListener('click', () => jumpToTab('tab-ping'));
      return;
    }
  }
  if (/brain|learn|reject|team/.test(q)) {
    out.innerHTML = `<div><strong>Your Brain:</strong> ${(state.brain.learned || []).length} learned lesson(s), ${(state.brain.rejects || []).length} rejection(s), ${(state.brain.rules || []).length} QA rule(s). <button type="button" class="btn-sm" data-jump="tab-brain">Open Brain →</button></div>`;
    out.querySelector('[data-jump]')?.addEventListener('click', () => jumpToTab('tab-brain'));
    return;
  }
  if (/carousel|slide|zip/.test(q)) {
    out.innerHTML = `<div><strong>Carousels:</strong> ${(state.carousels.carousels || []).length} deck(s) ready to edit and export as 1080×1350 PNG ZIP. <button type="button" class="btn-sm" data-jump="tab-carousels">Open Carousels →</button></div>`;
    out.querySelector('[data-jump]')?.addEventListener('click', () => jumpToTab('tab-carousels'));
    return;
  }
  if (/clip|podcast|edit|auto/.test(q)) {
    out.innerHTML = `<div><strong>Snip:</strong> Paste an .srt/.vtt/Whisper JSON transcript to find viral cuts or plan an auto-edit. <button type="button" class="btn-sm" data-jump="tab-clipping">Open Clipping &amp; Edit →</button></div>`;
    out.querySelector('[data-jump]')?.addEventListener('click', () => jumpToTab('tab-clipping'));
    return;
  }
  out.innerHTML = `<div>Checked across 6 agents for "<strong>${esc(raw)}</strong>". Try: <code>qa ep002</code>, <code>autopilot</code>, <code>brain</code>, <code>comment SETUP</code>, <code>carousel</code>, or <code>clips</code>.</div>`;
}

document.getElementById('askForm').addEventListener('submit', (e) => {
  e.preventDefault();
  runAsk(document.getElementById('askInput').value);
});

// ---------- Episode Modal (Teleprompter + Chief QA + Approve/Reject + 1-Tap Copy) ----------
function openEpisode(ep) {
  const dlg = document.getElementById('epDialog');
  document.getElementById('dlgMeta').textContent = `${ep.id.toUpperCase()} · ${MODE_LABEL[ep.mode] || ep.mode} · ${ep.stage} · ${ep.reference}`;
  document.getElementById('dlgTitle').textContent = ep.title;

  const qa = computeChiefQA(ep);
  const igText = `${ep.instagram?.caption || ''}\n\n${(ep.instagram?.hashtags || []).join(' ')}`.trim();
  const ytTags = (ep.youtube?.tags || []).join(', ');
  const appStatus = ep.approval?.status || 'pending';

  const linesHtml = (ep.script || []).map((ln) => `
    <div class="tele-line">
      <div class="tele-time">${esc(ln.t)}</div>
      <div class="tele-spoken">${esc(ln.line)}</div>
      <div class="tele-cue">Visual: ${esc(ln.cue)}</div>
    </div>`).join('');

  const qaHtml = qa.checks.map((c) => `
    <div class="qa-item">
      <span class="qa-icon ${c.status}">${c.status === 'pass' ? '✓' : c.status === 'warn' ? '!' : '✕'}</span>
      <div><strong>${esc(c.label)}</strong><div class="muted" style="font-size:11.5px;">${esc(c.detail)}</div></div>
    </div>`).join('');

  const creditsHtml = (ep.sources || []).length
    ? `<div style="font-size:12.5px;"><strong>Saved sources &amp; credits:</strong> ${ep.sources.map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener" style="color:var(--blue-soft);">${esc(s.publisher)} (${esc(s.date)}) ↗</a>`).join(' · ')}</div>`
    : '';

  document.getElementById('dlgBody').innerHTML = `
    <section class="approval-box">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">
        <div>
          <strong>Pilot Approval Gate</strong>
          <div class="muted" style="font-size:12px;">Status: <b>${esc(appStatus.toUpperCase())}</b> · Streak: ${state.autopilot.approval_streak}/${state.autopilot.unlock_threshold} (rejections reset streak &amp; log into Brain)</div>
        </div>
        <div class="card-tags">
          <button type="button" class="btn-sm emerald" id="btnApproveEp">✓ Approve Draft</button>
          <button type="button" class="btn-sm danger" id="btnRejectEp">✕ Reject &amp; Teach Brain</button>
        </div>
      </div>
      <div id="rejectReasonWrap" hidden style="display:none;gap:8px;">
        <input id="rejectReasonInput" placeholder="Why reject? (e.g. Middle beat too long — Quill learns this)" style="flex:1;background:var(--surface);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:7px 10px;">
        <button type="button" class="btn-sm danger" id="btnConfirmReject">Confirm Reject</button>
      </div>
      ${ep.approval?.note ? `<div class="muted" style="font-size:12px;">Note: ${esc(ep.approval.note)}</div>` : ''}
    </section>

    <section>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <h3 style="margin:0;">Chief Automated QA Scorecard</h3>
        <span class="card-tag ${qa.passed ? 'emerald' : 'coral'} tnum">${qa.passed ? 'PASS' : 'BLOCKED'} · ${qa.passed_checks}/${qa.total_checks} (${qa.score}%)</span>
      </div>
      <div class="qa-grid">${qaHtml}</div>
    </section>

    <section>
      <div class="tele-controls">
        <strong style="font-size:14px;">Mobile Teleprompter</strong>
        <button type="button" class="chip" id="telePlay">▶ Auto-Scroll</button>
        <label class="muted" style="font-size:12px;">Speed <input id="teleSpeed" type="range" min="1" max="5" value="2"></label>
      </div>
      <div class="tele-box" id="teleBox">${linesHtml}</div>
    </section>

    ${creditsHtml}

    <section>
      <h3>Hook Variants</h3>
      <ul class="hooks-list">${(ep.hooks || []).map((h) => `<li>${esc(h)}</li>`).join('')}</ul>
    </section>

    <section>
      <h3>1-Tap Publishing Package</h3>
      <div class="pkg-grid">
        ${copyBlock('igCap', 'Instagram Caption + Hashtags', igText)}
        ${copyBlock('ytTitle', 'YouTube Shorts Title', ep.youtube?.title || '')}
        ${copyBlock('ytDesc', 'YouTube Description', ep.youtube?.description || '')}
        ${copyBlock('ytTags', 'YouTube Tags', ytTags)}
        ${copyBlock('ytPin', 'Pinned Debate Comment', ep.youtube?.pinned_comment || '')}
      </div>
    </section>
  `;

  document.getElementById('btnApproveEp').addEventListener('click', () => {
    ep.approval = { status: 'approved', note: 'Approved in Creator Studio OS', decided_at: new Date().toISOString() };
    if (['READY', 'EDITED'].includes(ep.stage)) ep.stage = 'SCHEDULED';
    state.autopilot.approval_streak = (state.autopilot.approval_streak || 0) + 1;
    state.autopilot.approval_log.unshift({ at: todayISO(), episode_id: ep.id, decision: 'approved', note: 'Approved in dashboard' });
    saveOverlay();
    renderBoard();
    renderAutopilot();
    openEpisode(ep);
  });

  document.getElementById('btnRejectEp').addEventListener('click', () => {
    const rw = document.getElementById('rejectReasonWrap');
    rw.hidden = false;
    rw.style.display = 'flex';
    document.getElementById('rejectReasonInput').focus();
  });

  document.getElementById('btnConfirmReject').addEventListener('click', () => {
    const reason = document.getElementById('rejectReasonInput').value.trim() || 'Needs tighter hook/pacing';
    ep.approval = { status: 'rejected', note: reason, decided_at: new Date().toISOString() };
    state.autopilot.approval_streak = 0;
    state.autopilot.instagram_autopilot_enabled = false;
    state.autopilot.approval_log.unshift({ at: todayISO(), episode_id: ep.id, decision: 'rejected', note: reason });
    state.brain.rejects.unshift({ date: todayISO(), episode_id: ep.id, reason });
    saveOverlay();
    renderBoard();
    renderAutopilot();
    renderBrain();
    openEpisode(ep);
  });

  const teleBox = document.getElementById('teleBox');
  const teleBtn = document.getElementById('telePlay');
  const teleSpeed = document.getElementById('teleSpeed');
  teleBtn.addEventListener('click', () => {
    if (teleTimer) {
      clearInterval(teleTimer); teleTimer = null;
      teleBtn.textContent = '▶ Auto-Scroll';
    } else {
      teleBtn.textContent = '⏸ Pause Scroll';
      teleTimer = setInterval(() => {
        teleBox.scrollTop += Number(teleSpeed.value) * 0.9;
        if (teleBox.scrollTop + teleBox.clientHeight >= teleBox.scrollHeight - 2) {
          clearInterval(teleTimer); teleTimer = null;
          teleBtn.textContent = '▶ Auto-Scroll';
        }
      }, 30);
    }
  });

  if (!dlg.open) dlg.showModal();
}

// ---------- 2. AUTOPILOT (Pilot) ----------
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
          <div style="display:flex;justify-content:space-between;font-size:13px;">
            <span>Consecutive approvals</span>
            <strong class="tnum">${a.approval_streak} / ${a.unlock_threshold}</strong>
          </div>
          <div class="progress-track" role="progressbar" aria-valuenow="${a.approval_streak}" aria-valuemin="0" aria-valuemax="${a.unlock_threshold}">
            <div class="progress-fill" style="width:${pct}%"></div>
          </div>
          <p class="muted" style="margin:0;font-size:12.5px;">
            ${unlocked
              ? 'Unlocked! You may turn Instagram Autopilot on. YouTube uploads still ALWAYS wait for your manual OK.'
              : `Approve ${a.unlock_threshold - a.approval_streak} more draft(s) in a row on the Board to unlock Instagram Autopilot. Any rejection resets the streak to 0.`}
          </p>
        </div>
        <div class="slot-row">
          <div><strong>Instagram Auto-Post</strong><div class="muted" style="font-size:11.5px;">Max ${a.daily_ig_api_limit}/day Meta Graph API limit</div></div>
          <label class="switch-label">
            <input id="swIgAuto" type="checkbox" switch ${a.instagram_autopilot_enabled ? 'checked' : ''} ${unlocked ? '' : 'disabled'}>
            <span>${a.instagram_autopilot_enabled ? 'ON' : unlocked ? 'OFF' : 'LOCKED'}</span>
          </label>
        </div>
        <div class="slot-row">
          <div><strong>YouTube Shorts Auto-Post</strong><div class="muted" style="font-size:11.5px;">Hard safety rule: always waits for your OK</div></div>
          <span class="card-tag amber">MANUAL ONLY</span>
        </div>
        <div class="slot-row">
          <div><strong>Global Posting Pause</strong><div class="muted" style="font-size:11.5px;">Freeze all scheduled slots immediately</div></div>
          <label class="switch-label">
            <input id="swPaused" type="checkbox" switch ${a.paused ? 'checked' : ''}>
            <span>${a.paused ? 'PAUSED' : 'ACTIVE'}</span>
          </label>
        </div>
      </article>

      <article class="card">
        <div class="card-tag teal">SCHEDULE · ${esc(a.timezone)}</div>
        <h2>Recurring Slots</h2>
        <p class="muted" style="margin:0;font-size:12.5px;">Best posting window: <strong class="mono">${esc(a.best_time)} IST</strong>. Configure cadence before pairing cron or GitHub Actions.</p>
        <div class="list-items">
          ${(a.schedule_slots || []).map((s, idx) => `
            <div class="slot-row">
              <div>
                <strong>${esc(s.label)}</strong>
                <div class="muted mono" style="font-size:11.5px;">${esc(s.cadence)} · ${esc(s.mode)}</div>
              </div>
              <label class="switch-label">
                <input type="checkbox" switch data-slot="${idx}" ${s.enabled ? 'checked' : ''}>
                <span class="muted" style="font-size:11.5px;">${s.ask_first ? 'Ask first' : 'Auto'}</span>
              </label>
            </div>`).join('')}
        </div>
      </article>
    </div>

    <article class="card">
      <div class="card-tag slate">AUDIT LOG</div>
      <h2>Approval History</h2>
      ${(a.approval_log || []).length ? `
        <div class="list-items">
          ${a.approval_log.map((l) => `
            <div class="list-row" style="grid-template-columns:auto auto 1fr;gap:10px;align-items:center;">
              <span class="card-tag ${l.decision === 'approved' ? 'emerald' : 'coral'}">${esc(l.decision)}</span>
              <span class="mono" style="font-size:12px;">${esc(l.episode_id)} · ${esc(l.at)}</span>
              <span>${esc(l.note)}</span>
            </div>`).join('')}
        </div>` : `<div class="empty-box">No approval decisions logged yet. Open any draft on the Board to run Chief QA and approve or reject it.</div>`}
    </article>
  `;

  document.getElementById('swIgAuto').addEventListener('change', (e) => {
    state.autopilot.instagram_autopilot_enabled = e.target.checked;
    saveOverlay();
    renderAutopilot();
  });
  document.getElementById('swPaused').addEventListener('change', (e) => {
    state.autopilot.paused = e.target.checked;
    saveOverlay();
    renderAutopilot();
  });
  document.querySelectorAll('[data-slot]').forEach((chk) => {
    chk.addEventListener('change', () => {
      state.autopilot.schedule_slots[Number(chk.dataset.slot)].enabled = chk.checked;
      saveOverlay();
    });
  });
}

// ---------- 3. BRAIN & TEAM (Interactive 6-agent orbit) ----------
function renderBrain() {
  const b = state.brain;
  const agents = b.agents || [];
  const activeAgent = agents.find((a) => a.id === activeAgentId) || agents[0];
  const coords = [
    [50, 14], [84, 34], [84, 68], [50, 86], [16, 68], [16, 34],
  ];

  const linesSvg = agents.map((ag, i) => {
    const [x, y] = coords[i] || [50, 50];
    const hot = ag.id === activeAgent.id;
    return `<line x1="50" y1="50" x2="${x}" y2="${y}" stroke="${hot ? '#4b74ff' : 'rgba(148,163,184,0.28)'}" stroke-width="${hot ? '0.9' : '0.45'}" stroke-dasharray="${hot ? '' : '2 2'}" />`;
  }).join('');

  const subtabs = [
    ['learned', 'Learned'], ['rejects', 'Rejects'], ['style', 'Style'],
    ['hooks', 'Hooks'], ['captions', 'Captions'], ['edits', 'Edits'], ['rules', 'QA Rules'],
  ];

  let tabBody = '';
  if (activeBrainTab === 'learned') {
    tabBody = `
      <div class="list-items">${(b.learned || []).map((l) => `
        <div class="list-row"><span class="mono muted" style="font-size:11px;">${esc(l.date)} · ${esc(l.source)}</span><span>${esc(l.note)}</span></div>`).join('')}</div>
      <form id="addLearnedForm" class="ask-form" style="margin-top:8px;">
        <input name="note" required placeholder="Teach the Brain a new lesson (e.g. 2-line white pills boost 3s hold)">
        <button type="submit" class="btn-sm primary">+ Save Lesson</button>
      </form>`;
  } else if (activeBrainTab === 'rejects') {
    tabBody = (b.rejects || []).length
      ? `<div class="list-items">${b.rejects.map((r) => `<div class="list-row"><span class="mono" style="color:var(--coral);font-size:11px;">${esc(r.date)} · ${esc(r.episode_id)}</span><span>${esc(r.reason)}</span></div>`).join('')}</div>`
      : `<div class="empty-box">Zero rejections logged yet. Whenever you reject a draft, Pilot records the reason here so Quill &amp; Chief never repeat it.</div>`;
  } else if (activeBrainTab === 'style') {
    tabBody = `<div class="list-items">
      <div class="list-row"><span class="muted mono" style="font-size:11px;">DEFAULT REF</span><span><code>${esc(b.style.default_reference)}</code> (fallback: <code>${esc(b.style.secondary_reference)}</code>)</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">VIDEO SPEC</span><span>${esc(b.style.resolution)} · ${esc(b.style.fps)}fps · ${esc(b.style.audio_lufs)} LUFS (voice ${esc(b.style.voice_lufs)} LUFS)</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">FONTS</span><span>${esc((b.style.fonts || []).join(', '))}</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">MUSIC RULE</span><span>${esc(b.style.music_rule)}</span></div>
    </div>`;
  } else if (activeBrainTab === 'hooks') {
    tabBody = `<div class="list-items">
      <div class="list-row"><span class="muted mono" style="font-size:11px;">2-LAYER RULE</span><span>${esc(b.hooks.two_layer_rule)}</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">PROVEN PATTERNS</span><span>${esc((b.hooks.top_patterns || []).join(' · '))}</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">BANNED OPENERS</span><span>${esc((b.hooks.banned_openers || []).join(' | '))}</span></div>
    </div>`;
  } else if (activeBrainTab === 'captions') {
    tabBody = `<div class="list-items">
      <div class="list-row"><span class="muted mono" style="font-size:11px;">WORDS / LINE</span><span>Max ${esc(b.captions.max_words_per_line)} words · Burn-in mute-readable</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">HASHTAGS</span><span>${esc(b.captions.hashtag_min)}–${esc(b.captions.hashtag_max)} niche tags (no wall)</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">CTA &amp; CREDITS</span><span>${esc(b.captions.cta_rule)} · Source badge required for news: ${b.captions.source_badge_required_for_news ? 'YES' : 'NO'}</span></div>
    </div>`;
  } else if (activeBrainTab === 'edits') {
    tabBody = `<div class="list-items">
      <div class="list-row"><span class="muted mono" style="font-size:11px;">CUTTING</span><span>10ms RMS dead-air cut · ${esc(b.edits.fade_ms)}ms fades · ${esc(b.edits.vfr_to_cfr)}fps CFR</span></div>
      <div class="list-row"><span class="muted mono" style="font-size:11px;">MASTERING</span><span>${esc(b.edits.color_range)} · ${esc(b.edits.container_flags)} · ${esc(b.edits.qa_contact_sheet)}</span></div>
    </div>`;
  } else if (activeBrainTab === 'rules') {
    tabBody = `
      <div class="list-items">${(b.rules || []).map((r) => `
        <div class="list-row" style="grid-template-columns:auto auto 1fr;gap:8px;align-items:center;">
          <span class="card-tag ${r.severity === 'blocker' ? 'coral' : 'amber'}">${esc(r.severity)}</span>
          <span class="mono muted" style="font-size:11px;">${esc(r.owner)}</span>
          <span>${esc(r.label)}</span>
        </div>`).join('')}</div>
      <form id="addRuleForm" class="ask-form" style="margin-top:8px;">
        <input name="label" required placeholder="Add a new QA rule for Chief...">
        <select name="severity" style="background:var(--raised);border:1px solid var(--border);color:var(--text);border-radius:10px;padding:8px;">
          <option value="warn">warn</option>
          <option value="blocker">blocker</option>
        </select>
        <button type="submit" class="btn-sm primary">+ Add Rule</button>
      </form>`;
  }

  document.getElementById('brainRoot').innerHTML = `
    <div class="team-layout">
      <div class="orbit-stage" aria-label="6-agent team connected to Your Brain">
        <svg class="orbit-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <circle cx="50" cy="50" r="36" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="0.4" stroke-dasharray="2 2"/>
          <circle cx="50" cy="50" r="22" fill="none" stroke="rgba(75,116,255,0.22)" stroke-width="0.4"/>
          ${linesSvg}
        </svg>
        <div class="orbit-hub"><div><strong>Your Brain</strong><span>${esc((b.learned || []).length)} notes · ${(b.rules || []).length} rules</span></div></div>
        ${agents.map((ag, i) => {
          const [x, y] = coords[i] || [50, 50];
          return `<button type="button" class="orbit-node ${ag.id === activeAgent.id ? 'active' : ''}" data-agent="${esc(ag.id)}" style="left:${x}%;top:${y}%;">${esc(ag.name)}</button>`;
        }).join('')}
      </div>

      <article class="card">
        <div class="card-tag ${esc(activeAgent.accent || 'blue')}">${esc(activeAgent.name.toUpperCase())} · SPECIALIST AGENT</div>
        <h2>${esc(activeAgent.role)}</h2>
        <ul class="clean-list">${(activeAgent.owns || []).map((o) => `<li>${esc(o)}</li>`).join('')}</ul>
        <div class="list-row" style="margin-top:4px;">
          <span class="mono muted" style="font-size:11px;">EXAMPLE PROMPT</span>
          <span style="font-style:italic;">"${esc(activeAgent.prompt_example)}"</span>
        </div>
        ${copyBlock('agentCli', `CLI Engine (${activeAgent.script})`, `python3 ${activeAgent.script} --help`)}
      </article>
    </div>

    <article class="card">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">
        <h2 style="margin:0;">Shared Page Brain</h2>
        <div class="brain-subtabs">
          ${subtabs.map(([k, lbl]) => `<button type="button" class="chip" data-btab="${k}" aria-pressed="${activeBrainTab === k}">${lbl}</button>`).join('')}
        </div>
      </div>
      ${tabBody}
    </article>
  `;

  document.querySelectorAll('[data-agent]').forEach((btn) => btn.addEventListener('click', () => {
    activeAgentId = btn.dataset.agent; renderBrain();
  }));
  document.querySelectorAll('[data-btab]').forEach((btn) => btn.addEventListener('click', () => {
    activeBrainTab = btn.dataset.btab; renderBrain();
  }));
  document.getElementById('addLearnedForm')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const note = e.target.note.value.trim();
    if (!note) return;
    state.brain.learned.unshift({ date: todayISO(), source: 'dashboard', note });
    saveOverlay();
    renderBrain();
  });
  document.getElementById('addRuleForm')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const label = e.target.label.value.trim();
    if (!label) return;
    state.brain.rules.push({ id: `rule_${Date.now()}`, label, owner: 'Chief', severity: e.target.severity.value });
    saveOverlay();
    renderBrain();
  });
}

// ---------- 4. CAROUSELS (Live 4:5 editor + Canvas PNG + pure-JS ZIP download) ----------
function wrapCanvasText(ctx, text, maxWidth) {
  const words = (text || '').split(/\s+/);
  const lines = [];
  let line = '';
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line);
      line = w;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

async function renderSlidePngBytes(car, slide, total) {
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1350;
  const ctx = c.getContext('2d');
  const dark = car.theme === 'dark_terminal';
  const pal = dark
    ? { bg: '#0B0C10', surf: '#141722', text: '#F4F6FB', muted: '#9AA3B8', acc: '#4B74FF', border: '#262B3D' }
    : { bg: '#F2F0E6', surf: '#FFFFFF', text: '#171717', muted: '#5C594F', acc: '#D96B43', border: '#DDD8C8' };

  ctx.fillStyle = pal.bg;
  ctx.fillRect(0, 0, 1080, 1350);

  // Top kicker + count
  ctx.fillStyle = pal.acc;
  ctx.font = '700 24px ui-monospace, Menlo, monospace';
  ctx.fillText((slide.kicker || '').toUpperCase(), 82, 106);

  ctx.strokeStyle = pal.border;
  ctx.lineWidth = 2;
  drawRoundedRect(ctx, 900, 72, 98, 52, 26);
  ctx.stroke();
  ctx.fillStyle = pal.muted;
  ctx.textAlign = 'center';
  ctx.fillText(`${slide.index}/${total}`, 949, 106);
  ctx.textAlign = 'left';

  // Main card
  ctx.fillStyle = pal.surf;
  drawRoundedRect(ctx, 82, 162, 916, 1010, 36);
  ctx.fill();
  ctx.strokeStyle = pal.border;
  ctx.stroke();

  // Accent bar
  ctx.fillStyle = pal.acc;
  drawRoundedRect(ctx, 148, 360, 140, 8, 4);
  ctx.fill();

  // Headline
  ctx.fillStyle = pal.text;
  ctx.font = '800 68px Inter, -apple-system, Segoe UI, sans-serif';
  const hLines = wrapCanvasText(ctx, slide.headline, 780);
  let y = 468;
  for (const ln of hLines.slice(0, 5)) {
    ctx.fillText(ln, 148, y);
    y += 78;
  }

  // Body
  ctx.fillStyle = pal.muted;
  ctx.font = '500 36px Inter, -apple-system, Segoe UI, sans-serif';
  const bLines = wrapCanvasText(ctx, slide.body, 780);
  y += 30;
  for (const ln of bLines.slice(0, 6)) {
    ctx.fillText(ln, 148, y);
    y += 52;
  }

  // Footer
  ctx.font = '500 20px -apple-system, Segoe UI, sans-serif';
  ctx.fillStyle = pal.muted;
  ctx.fillText((car.source_credit || '').slice(0, 68), 82, 1266);
  ctx.textAlign = 'right';
  ctx.fillStyle = pal.acc;
  ctx.font = '700 24px ui-monospace, Menlo, monospace';
  ctx.fillText(slide.footer || `${slide.index}/${total}`, 998, 1266);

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
  activeCarouselId = car.id;
  if (activeSlideIdx >= car.slides.length) activeSlideIdx = 0;
  const sl = car.slides[activeSlideIdx];
  const fullCap = `${car.caption || ''}\n\n${(car.hashtags || []).join(' ')}`.trim();

  document.getElementById('carouselsRoot').innerHTML = `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">
      <div class="chip-row">
        ${list.map((c) => `<button type="button" class="chip" data-car="${esc(c.id)}" aria-pressed="${c.id === car.id}">${esc(c.id.toUpperCase())} · ${esc(c.title.slice(0, 28))}</button>`).join('')}
      </div>
      <div class="card-tags">
        <button type="button" class="btn-sm" id="btnToggleCarTheme">${car.theme === 'dark_terminal' ? 'Switch to Cream Editorial' : 'Switch to Dark Terminal'}</button>
        <button type="button" class="btn-sm primary" id="btnDownloadCarZip">↓ Download 6 PNGs + Caption ZIP</button>
        <button type="button" class="btn-sm" id="btnNewCar">+ New Deck</button>
      </div>
    </div>

    <div class="carousel-layout">
      <div>
        <div class="slide-stage ${esc(car.theme)}" id="slideStage">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span class="slide-kicker">${esc(sl.kicker)}</span>
            <span class="mono" style="font-size:11px;opacity:0.7;">${sl.index}/${car.slides.length}</span>
          </div>
          <div class="slide-inner">
            <div class="slide-bar"></div>
            <h3>${esc(sl.headline)}</h3>
            <p>${esc(sl.body)}</p>
          </div>
          <div class="slide-foot">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(car.source_credit || '')}</span>
            <span class="slide-kicker" style="flex:none;">${esc(sl.footer)}</span>
          </div>
        </div>
        <div class="slide-thumbs">
          ${car.slides.map((s, i) => `<button type="button" class="thumb-btn ${i === activeSlideIdx ? 'active' : ''}" data-sidx="${i}">${i + 1}/${car.slides.length}</button>`).join('')}
        </div>
      </div>

      <div class="form-stack">
        <article class="card">
          <div class="card-tag blue">EDIT SLIDE ${sl.index} OF ${car.slides.length}</div>
          <label class="field"><span>Kicker / Eyebrow</span><input id="slKicker" value="${esc(sl.kicker)}"></label>
          <label class="field"><span>Headline</span><textarea id="slHeadline">${esc(sl.headline)}</textarea></label>
          <label class="field"><span>Body Copy</span><textarea id="slBody">${esc(sl.body)}</textarea></label>
          <div class="two-col">
            <label class="field"><span>Footer Label</span><input id="slFooter" value="${esc(sl.footer)}"></label>
            <label class="field"><span>Source Credit</span><input id="carCredit" value="${esc(car.source_credit || '')}"></label>
          </div>
          <label class="field"><span>Instagram Caption</span><textarea id="carCaption">${esc(car.caption || '')}</textarea></label>
          <div class="form-actions">
            <span id="zipStatus" class="muted mono" style="font-size:11.5px;align-self:center;"></span>
            <button type="button" class="btn-sm emerald" id="btnSaveSlide">Save Slide Edits</button>
          </div>
        </article>
        ${copyBlock('carCapCopy', 'Ready IG Caption + Hashtags', fullCap)}
        ${copyBlock('carCliCopy', 'Playwright HQ Render CLI', `python3 scripts/carousel.py render ${car.id} --theme ${car.theme} --out exports/${car.id}`)}
      </div>
    </div>
  `;

  document.querySelectorAll('[data-car]').forEach((b) => b.addEventListener('click', () => {
    activeCarouselId = b.dataset.car; activeSlideIdx = 0; renderCarousels();
  }));
  document.querySelectorAll('[data-sidx]').forEach((b) => b.addEventListener('click', () => {
    activeSlideIdx = Number(b.dataset.sidx); renderCarousels();
  }));
  document.getElementById('btnToggleCarTheme').addEventListener('click', () => {
    car.theme = car.theme === 'dark_terminal' ? 'cream_editorial' : 'dark_terminal';
    saveOverlay(); renderCarousels();
  });
  document.getElementById('btnNewCar').addEventListener('click', () => document.getElementById('newCarouselDialog').showModal());
  document.getElementById('btnSaveSlide').addEventListener('click', () => {
    sl.kicker = document.getElementById('slKicker').value;
    sl.headline = document.getElementById('slHeadline').value;
    sl.body = document.getElementById('slBody').value;
    sl.footer = document.getElementById('slFooter').value;
    car.source_credit = document.getElementById('carCredit').value;
    car.caption = document.getElementById('carCaption').value;
    saveOverlay(); renderCarousels();
  });
  document.getElementById('btnDownloadCarZip').addEventListener('click', async () => {
    const st = document.getElementById('zipStatus');
    st.textContent = 'Rendering 1080×1350 PNGs…';
    const enc = new TextEncoder();
    const files = [];
    for (const s of car.slides) {
      const bytes = await renderSlidePngBytes(car, s, car.slides.length);
      files.push({ name: `slide_${String(s.index).padStart(2, '0')}.png`, data: bytes });
    }
    files.push({ name: 'caption.txt', data: enc.encode(fullCap + '\n') });
    files.push({ name: 'credits.txt', data: enc.encode((car.source_credit || 'Original content') + '\n') });
    const zipBlob = buildZipBlob(files);
    downloadBlob(zipBlob, `${car.id}_${car.theme}.zip`);
    st.textContent = `Downloaded ${car.id}_${car.theme}.zip (${Math.round(zipBlob.size / 1024)} KB)`;
  });
}

document.getElementById('newCarouselForm').addEventListener('submit', (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const title = String(fd.get('title')).trim();
  const id = `cr${String((state.carousels.carousels || []).length + 1).padStart(3, '0')}`;
  state.carousels.carousels.unshift({
    id, title,
    theme: String(fd.get('theme')),
    aspect: '4:5', width: 1080, height: 1350, stage: 'DRAFT',
    source_credit: String(fd.get('credit')).trim(),
    caption: `${title}\n\nSwipe through all 6 slides for the breakdown.\n\nSave this post if useful 👇`,
    hashtags: ['#TechIndia', '#AIWorkflow', '#CreatorStudio'],
    slides: [
      { index: 1, kicker: 'HOOK', headline: title, body: 'Swipe karo — crisp 6-slide breakdown bina fluff ke.', footer: 'Swipe 1/6 →' },
      { index: 2, kicker: 'THE PROBLEM', headline: 'Most people get this wrong.', body: 'Replace with the sharp pain point or misconception.', footer: '2/6' },
      { index: 3, kicker: 'THE SHIFT', headline: 'Concrete proof / number here.', body: 'Add real stats, benchmarks, or verified dates.', footer: '3/6' },
      { index: 4, kicker: 'HOW IT WORKS', headline: 'Simple 3-step execution.', body: 'Keep each point scannable on mobile.', footer: '4/6' },
      { index: 5, kicker: 'THE CATCH', headline: 'Honest trade-off nobody shares.', body: 'State cost, limit, or risk plainly.', footer: '5/6' },
      { index: 6, kicker: 'CTA', headline: 'Save & drop your take below.', body: 'Single clear trigger: Comment keyword or Save.', footer: '6/6' },
    ],
  });
  activeCarouselId = id; activeSlideIdx = 0;
  saveOverlay();
  document.getElementById('newCarouselDialog').close();
  e.target.reset();
  renderCarousels();
  renderBoard();
});

// ---------- 5. CLIPPING & AUTO-EDIT ----------
function parseTs(s) {
  const parts = s.trim().replace(',', '.').split(':').map(Number);
  return parts.length === 3 ? parts[0] * 3600 + parts[1] * 60 + parts[2] : parts[0] * 60 + parts[1];
}

function fmtTs(sec) {
  const t = Math.max(0, Math.round(sec));
  const m = Math.floor(t / 60), s = t % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

function parseTranscriptText(raw) {
  const t = raw.trim();
  if (!t) return [];
  if (t.startsWith('{') || t.startsWith('[')) {
    const j = JSON.parse(t);
    const segs = Array.isArray(j) ? j : (j.segments || []);
    return segs.filter((s) => (s.text || '').trim()).map((s) => [Number(s.start), Number(s.end), s.text.trim()]);
  }
  const cues = [];
  let cur = null;
  for (const line of t.split(/\r?\n/)) {
    const m = line.match(/(\d[\d:.,]+)\s*-->\s*(\d[\d:.,]+)/);
    if (m) {
      cur = [parseTs(m[1]), parseTs(m[2]), []];
      cues.push(cur);
    } else if (cur && line.trim() && !/^\d+$/.test(line.trim())) {
      cur[2].push(line.trim());
    }
  }
  return cues.filter((c) => c[2].length).map(([a, b, arr]) => [a, b, arr.join(' ')]);
}

function scoreClipCandidates(cues) {
  const hookRe = /\b(secret|mistake|truth|stop|never|problem|catch|reality|why|how|money|salary|ai|agent|rupee|free|zero|band|galti|sach|bill|double|triple|fail|rule)\b/gi;
  const numRe = /(?:[₹$€]\s?\d[\d,.]*|\d[\d,.]*(?:%|x|×|cr|lakh|k|m|b)?)/gi;
  const cands = [];
  for (let i = 0; i < cues.length; i++) {
    const start = cues[i][0];
    const parts = [];
    for (let j = i; j < cues.length; j++) {
      const end = cues[j][1];
      parts.push(cues[j][2]);
      const dur = end - start;
      if (dur < 20) continue;
      if (dur > 58) break;
      const text = parts.join(' ');
      const words = text.split(/\s+/).length;
      if (words < 20) continue;
      let score = 0;
      const reasons = [];
      const wps = words / Math.max(1, dur);
      if (wps >= 2.0 && wps <= 3.4) { score += 22; reasons.push(`pace ${wps.toFixed(1)} wps`); }
      const nums = text.match(numRe) || [];
      if (nums.length) { score += Math.min(28, nums.length * 10); reasons.push(`numbers (${[...new Set(nums)].slice(0, 2).join(', ')})`); }
      const hooks = new Set((text.match(hookRe) || []).map((x) => x.toLowerCase()));
      if (hooks.size) { score += Math.min(28, hooks.size * 7); reasons.push('hook words'); }
      const first = text.split('.')[0].slice(0, 110);
      if (/\?|\b(but|par|stop|never)\b/i.test(first)) { score += 18; reasons.push('strong opener'); }
      cands.push({ start, end, dur: Math.round(dur * 10) / 10, score: Math.min(99, score), reasons, preview: text.slice(0, 140) });
    }
  }
  cands.sort((a, b) => b.score - a.score);
  const picked = [];
  for (const c of cands) {
    if (picked.some((p) => !(c.end <= p.start || c.start >= p.end))) continue;
    picked.push(c);
    if (picked.length >= 4) break;
  }
  return picked;
}

function renderClipping() {
  const eps = state.pipeline.episodes || [];
  const refs = state.registry.references || [];
  document.getElementById('clippingRoot').innerHTML = `
    <div class="grid-2">
      <article class="card">
        <div class="card-tag blue">SNIP · AUTO-EDIT &amp; FACELESS TIMELINE</div>
        <h2>4-Track Auto-Edit Planner</h2>
        <div class="timeline" aria-label="Auto-edit 4-track timeline preview">
          <div class="playhead" aria-hidden="true"></div>
          <div class="track"><span class="mono">VIDEO</span><div class="track-bar"><span class="seg vid" style="left:1%;width:32%"></span><span class="seg vid" style="left:35%;width:27%"></span><span class="seg vid" style="left:64%;width:34%"></span></div></div>
          <div class="track"><span class="mono">CAPTIONS</span><div class="track-bar"><span class="seg cap" style="left:2%;width:22%"></span><span class="seg cap" style="left:26%;width:18%"></span><span class="seg cap" style="left:46%;width:24%"></span><span class="seg cap" style="left:72%;width:25%"></span></div></div>
          <div class="track"><span class="mono">MUSIC</span><div class="track-bar"><span class="seg mus" style="left:0%;width:99%"></span></div></div>
          <div class="track"><span class="mono">ZOOMS</span><div class="track-bar"><span class="seg zoom" style="left:18%;width:10%"></span><span class="seg zoom" style="left:55%;width:12%"></span><span class="seg zoom" style="left:82%;width:11%"></span></div></div>
        </div>
        <div class="two-col">
          <label class="field"><span>Episode</span><select id="aeEp">${eps.map((e) => `<option value="${esc(e.id)}">${esc(e.id.toUpperCase())} · ${esc(e.title.slice(0, 26))}</option>`).join('')}</select></label>
          <label class="field"><span>Mode</span><select id="aeMode"><option value="talking-head">Talking-Head Raw Take</option><option value="faceless">Faceless B-Roll Reel</option></select></label>
        </div>
        <label class="field"><span>Style Reference</span><select id="aeRef">${refs.map((r) => `<option value="${esc(r.id)}">${esc(r.id)} — ${esc(r.name)}</option>`).join('')}</select></label>
        <div id="aeCmdWrap"></div>
      </article>

      <article class="card">
        <div class="card-tag coral">SNIP · PODCAST / LONG-VIDEO CLIPPER</div>
        <h2>Find Viral 25–58s Cuts</h2>
        <p class="muted" style="margin:0;font-size:12.5px;">Paste an <code>.srt</code>, <code>.vtt</code>, or Whisper <code>.json</code> transcript below (or upload a file) to score punchy vertical clips directly in your browser.</p>
        <label class="field"><span>Upload transcript file (optional)</span><input id="clipFile" type="file" accept=".srt,.vtt,.json,.txt"></label>
        <label class="field"><span>Transcript text</span><textarea id="clipText" style="min-height:110px;" placeholder="00:00:00,000 --> 00:00:08,000&#10;Why do 90% of creators waste 4 hours editing one 30-second reel?"></textarea></label>
        <div class="card-tags">
          <button type="button" class="btn-sm primary" id="btnScoreClips">Find Viral Clips</button>
          <button type="button" class="btn-sm ghost" id="btnLoadSampleSrt">Load Sample SRT</button>
        </div>
        <div id="clipResults" class="list-items"></div>
      </article>
    </div>

    <article class="card">
      <div class="card-tag slate">RECENT AUTO-EDIT JOBS</div>
      <div class="list-items">
        ${(state.clip_queue.auto_edit_jobs || []).map((j) => `
          <div class="list-row" style="grid-template-columns:auto 1fr auto;gap:10px;align-items:center;">
            <span class="card-tag emerald">${esc(j.status)}</span>
            <div><strong>${esc(j.episode_ref.toUpperCase())}</strong> · <code>${esc(j.reference)}</code> · ${esc(j.raw_removed)} → ${esc(j.final_duration)}</div>
            <span class="mono muted" style="font-size:11.5px;">${esc(j.output_file || '')}</span>
          </div>`).join('')}
      </div>
    </article>
  `;

  function updateAeCmd() {
    const epId = document.getElementById('aeEp').value;
    const mode = document.getElementById('aeMode').value;
    const cmd = mode === 'talking-head'
      ? `python3 scripts/drive_sync.py check\npython3 scripts/auto_edit.py plan ${epId} --mode talking-head --input raw.mp4\npython3 scripts/auto_edit.py silence-cut raw.mp4 --out exports/${epId}_cut.mp4`
      : `python3 scripts/auto_edit.py plan ${epId} --mode faceless --write-manifest exports/${epId}_manifest.json\npython3 scripts/fetch_broll.py contact-sheet broll/ --out /tmp/broll_qa.jpg`;
    document.getElementById('aeCmdWrap').innerHTML = copyBlock('aeCmdOut', 'Generated Snip Pipeline Commands', cmd);
  }
  updateAeCmd();
  document.getElementById('aeEp').addEventListener('change', updateAeCmd);
  document.getElementById('aeMode').addEventListener('change', updateAeCmd);
  document.getElementById('aeRef').addEventListener('change', updateAeCmd);

  document.getElementById('clipFile').addEventListener('change', async (e) => {
    const f = e.target.files?.[0];
    if (f) document.getElementById('clipText').value = await f.text();
  });
  document.getElementById('btnLoadSampleSrt').addEventListener('click', () => {
    document.getElementById('clipText').value = `1\n00:00:00,000 --> 00:00:09,000\nWhy do 90% of Indian devs waste 4 hours editing a single 30-second reel when AI handles silence cuts for ₹0?\n\n2\n00:00:09,000 --> 00:00:22,000\nBut the real catch is nobody checks their GPU bill or retention drop at 3 seconds. Stop guessing and audit your own hook first.\n\n3\n00:00:22,000 --> 00:00:34,000\nTriple your output by cutting dead air, saving source credits, and testing 2 hooks per script. Never ship slop.`;
  });
  document.getElementById('btnScoreClips').addEventListener('click', () => {
    const wrap = document.getElementById('clipResults');
    try {
      const cues = parseTranscriptText(document.getElementById('clipText').value);
      const clips = scoreClipCandidates(cues);
      if (!clips.length) {
        wrap.innerHTML = `<div class="empty-box">Need at least 20s and 20 words of transcript cues to score a clip.</div>`;
        return;
      }
      wrap.innerHTML = clips.map((c, i) => `
        <div class="list-row">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong>Clip ${i + 1} · ${fmtTs(c.start)}–${fmtTs(c.end)} (${c.dur}s)</strong>
            <span class="card-tag emerald tnum">SCORE ${c.score}</span>
          </div>
          <div class="muted" style="font-size:12px;">${esc(c.reasons.join(' · '))}</div>
          <div style="font-size:12.5px;">"${esc(c.preview)}…"</div>
          <code style="font-size:11px;">ffmpeg -ss ${c.start.toFixed(1)} -t ${c.dur.toFixed(1)} -i podcast.mp4 -vf "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920" clip_${i + 1}.mp4</code>
        </div>`).join('');
    } catch (err) {
      wrap.innerHTML = `<div class="empty-box">Could not parse transcript: ${esc(err.message)}</div>`;
    }
  });
}

// ---------- 6. PERFORMANCE (48h Metrics + Kestrel + Title Linter) ----------
function lintYtTitle(title, thumb) {
  const t = title.trim();
  const issues = [], good = [];
  if (!t) return { issues: ['Enter a YouTube title to lint.'], good: [] };
  if (t.length > 100) issues.push(`${t.length} chars — over YouTube 100-char limit`);
  else if (t.length > 60) issues.push(`${t.length} chars — desktop cuts near 60`);
  else good.push(`${t.length} chars (fits desktop cut)`);
  if (t.length > 40) issues.push(`Mobile cuts around "${t.slice(0, 40).trim()}…"`);
  const words = (t.toLowerCase().match(/[a-z0-9']+/g) || []);
  const vague = words.filter((w) => TITLE_VAGUE.has(w));
  if (vague.length) issues.push(`Vague hype word(s): ${[...new Set(vague)].join(', ')}`);
  if (/(?:[₹$€]\s?\d|\d+(?:%|x|×|cr|l|k|m)?)/i.test(t)) good.push('Contains a concrete figure / date');
  else issues.push('Missing concrete number, ₹/$ price, or date');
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
      <div>
        <h2 style="margin:0;">48h Performance &amp; Outlier Radar</h2>
        <div class="muted" style="font-size:13px;">Real entries only — zero fabricated views. Best slot: <strong class="mono">${esc(state.autopilot.best_time)} IST</strong></div>
      </div>
      <button type="button" class="btn-sm primary" id="btnOpenMetricDlg">+ Log 48h Metrics</button>
    </div>

    ${rows.length ? `
      <article class="card">
        <div class="card-tag teal">VIEWS BY LOGGED POST</div>
        <div class="bar-chart">
          ${rows.map((r) => {
            const pct = Math.max(6, Math.round((Number(r.views || 0) / maxViews) * 100));
            return `<div class="bar-col"><span class="bar-val">${esc(r.views || 0)}</span><div class="bar-fill" style="height:${pct}%"></div><span class="bar-lbl">${esc(r.episode_id)}</span></div>`;
          }).join('')}
        </div>
        <div class="grid-2" style="margin-top:8px;">
          ${rows.map((r) => `
            <div class="list-row">
              <strong>${esc(r.episode_id.toUpperCase())} · ${esc(r.platform)} (${esc(r.date || '')})</strong>
              <div class="ep-meta tnum"><span>Views: <b>${esc(r.views ?? 0)}</b></span><span>Hold 3s: <b>${esc(r.hold_3s)}%</b></span><span>AVD: <b>${esc(r.avg_pct)}%</b></span><span>Saves: <b>${esc(r.saves)}</b></span><span>Shares: <b>${esc(r.shares)}</b></span></div>
            </div>`).join('')}
        </div>
      </article>` : `
      <div class="empty-box">No 48h metrics logged yet. Once you publish <strong>ep001</strong>, click <strong>+ Log 48h Metrics</strong> above to track 3s hold %, avg % viewed, saves, and shares — and automatically feed lessons into the Brain.</div>`}

    <div class="grid-2">
      <article class="card">
        <div class="card-tag slate">KESTREL · OUTLIER RADAR</div>
        <h2>Researched Leads</h2>
        <div class="list-items">
          ${outliers.map((o) => `
            <div class="list-row">
              <div style="display:flex;justify-content:space-between;gap:8px;">
                <strong>${esc(o.topic)}</strong>
                <span class="card-tag blue">${esc(o.status)}</span>
              </div>
              <div class="muted" style="font-size:12px;">${esc(o.source)} · ${esc(o.date)} · Hook: ${esc(o.hook_formula)}</div>
              <a href="${esc(o.url)}" target="_blank" rel="noopener" style="font-size:12px;color:var(--blue-soft);">Open source ↗</a>
            </div>`).join('')}
        </div>
        ${copyBlock('swipeCli', 'Scan Competitor Outliers (yt-dlp + swipe.py)', 'python3 scripts/swipe.py channel_dump.json --min 2.0 --top 10')}
      </article>

      <article class="card">
        <div class="card-tag amber">QUILL · LIVE TITLE + THUMB LINTER</div>
        <h2>Test Before Publishing</h2>
        <label class="field"><span>YouTube Shorts Title</span><input id="lintTitle" value="Meesho Runs 65% of Tech Pods With AI Agents (The Catch) #Shorts"></label>
        <label class="field"><span>Thumbnail Overlay Text</span><input id="lintThumb" value="1 DEV = FULL POD?"></label>
        <div id="lintOut" class="list-items"></div>
      </article>
    </div>
  `;

  document.getElementById('btnOpenMetricDlg').addEventListener('click', () => {
    const sel = document.getElementById('metricEpSelect');
    sel.innerHTML = (state.pipeline.episodes || []).map((e) => `<option value="${esc(e.id)}">${esc(e.id.toUpperCase())} — ${esc(e.title.slice(0, 32))}</option>`).join('');
    document.querySelector('#metricForm input[name="date"]').value = todayISO();
    document.getElementById('metricDialog').showModal();
  });

  function updateLint() {
    const res = lintYtTitle(document.getElementById('lintTitle').value, document.getElementById('lintThumb').value);
    document.getElementById('lintOut').innerHTML =
      res.good.map((g) => `<div class="qa-item"><span class="qa-icon pass">✓</span><span>${esc(g)}</span></div>`).join('') +
      res.issues.map((i) => `<div class="qa-item"><span class="qa-icon warn">!</span><span>${esc(i)}</span></div>`).join('');
  }
  updateLint();
  document.getElementById('lintTitle').addEventListener('input', updateLint);
  document.getElementById('lintThumb').addEventListener('input', updateLint);
}

document.getElementById('metricForm').addEventListener('submit', (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const epId = String(fd.get('episode_id'));
  const entry = {
    episode_id: epId,
    platform: String(fd.get('platform')),
    views: Number(fd.get('views')),
    hold_3s: Number(fd.get('hold_3s')),
    avg_pct: Number(fd.get('avg_pct')),
    saves: Number(fd.get('saves')),
    shares: Number(fd.get('shares')),
    date: String(fd.get('date')),
  };
  state.analytics_log.entries.push(entry);
  const ep = (state.pipeline.episodes || []).find((x) => x.id === epId);
  if (ep) { ep.stage = 'POSTED'; ep.metrics = entry; }
  const lesson = String(fd.get('lesson') || '').trim();
  if (lesson) state.brain.learned.unshift({ date: entry.date, source: epId, note: lesson });
  saveOverlay();
  document.getElementById('metricDialog').close();
  renderPerformance();
  renderBoard();
  renderBrain();
});

// ---------- 7. PING (Auto-DM & Comment Reply Studio) ----------
function matchPingComment(text) {
  const low = text.toLowerCase();
  for (const t of state.ping.triggers || []) {
    if (!t.active) continue;
    const terms = [t.keyword, ...(t.aliases || [])];
    for (const term of terms) {
      const clean = term.trim().toLowerCase();
      if (clean && new RegExp(`\\b${clean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(low)) {
        const list = t.public_replies || ['Sent you a DM!'];
        return {
          keyword: t.keyword,
          matched: clean,
          public_reply: list[Math.floor(Math.random() * list.length)],
          dm_message: t.dm_message,
        };
      }
    }
  }
  return null;
}

function renderPing() {
  const trigs = state.ping.triggers || [];
  document.getElementById('pingRoot').innerHTML = `
    <div class="grid-2">
      <article class="card">
        <div class="card-tag teal">PING · LIVE TRIGGER TESTER</div>
        <h2>Simulate an Instagram Comment</h2>
        <form id="pingTestForm" class="ask-form">
          <input id="pingCommentInput" value="Bhai SETUP bhejo" placeholder="Type a comment like 'Send MEESHO link'">
          <button type="submit" class="btn-sm primary">Test Match</button>
        </form>
        <div id="pingTestOut" class="list-items"></div>
      </article>

      <article class="card">
        <div class="card-tag blue">ADD KEYWORD TRIGGER</div>
        <h2>New Auto-DM Rule</h2>
        <form id="pingAddForm" class="form-stack">
          <div class="two-col">
            <label class="field"><span>Keyword</span><input name="keyword" required placeholder="e.g. PROMPTS"></label>
            <label class="field"><span>Target Link</span><input name="link" required placeholder="https://..."></label>
          </div>
          <label class="field"><span>DM Message</span><textarea name="dm" required placeholder="Hey! Yeh raha link..."></textarea></label>
          <div class="form-actions"><button type="submit" class="btn-sm emerald">+ Add Trigger</button></div>
        </form>
      </article>
    </div>

    <div class="grid-2">
      ${trigs.map((t, idx) => `
        <article class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span class="card-tag ${t.active ? 'emerald' : 'slate'}">${esc(t.keyword)}</span>
            <label class="switch-label"><input type="checkbox" switch data-trig="${idx}" ${t.active ? 'checked' : ''}><span class="muted" style="font-size:11.5px;">${t.active ? 'Active' : 'Paused'}</span></label>
          </div>
          <div class="muted" style="font-size:12px;">Aliases: ${esc((t.aliases || []).join(', ') || 'none')}</div>
          <div class="list-row"><span class="mono muted" style="font-size:10.5px;">PUBLIC REPLY VARIANTS</span><span>${esc((t.public_replies || []).join('  |  '))}</span></div>
          <div class="list-row"><span class="mono muted" style="font-size:10.5px;">DM PAYLOAD</span><span style="white-space:pre-line;">${esc(t.dm_message)}</span></div>
        </article>`).join('')}
    </div>
  `;

  function runPingTest() {
    const val = document.getElementById('pingCommentInput').value;
    const hit = matchPingComment(val);
    const out = document.getElementById('pingTestOut');
    if (!hit) {
      out.innerHTML = `<div class="empty-box">No active keyword matched "${esc(val)}". Try SETUP, MEESHO, or GUIDE.</div>`;
      return;
    }
    const api = JSON.stringify({
      comment_reply: { message: hit.public_reply },
      private_reply: { recipient: { comment_id: '{comment-id}' }, message: { text: hit.dm_message } },
    }, null, 2);
    out.innerHTML = `
      <div class="list-row"><span class="card-tag emerald">MATCHED: ${esc(hit.keyword)}</span><span>Public reply: <strong>"${esc(hit.public_reply)}"</strong></span></div>
      ${copyBlock('pingApiJson', 'Meta Graph API v21 Dry-Run Payload', api)}`;
  }
  runPingTest();
  document.getElementById('pingTestForm').addEventListener('submit', (e) => { e.preventDefault(); runPingTest(); });
  document.querySelectorAll('[data-trig]').forEach((chk) => chk.addEventListener('change', () => {
    state.ping.triggers[Number(chk.dataset.trig)].active = chk.checked;
    saveOverlay(); renderPing();
  }));
  document.getElementById('pingAddForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const kw = String(fd.get('keyword')).trim().toUpperCase();
    state.ping.triggers.push({
      id: `trig_${Date.now()}`, keyword: kw, aliases: [], active: true,
      public_replies: [`Bhej diya DM mein! Check karo (${kw})`, `Sent — check your DMs!`],
      dm_message: String(fd.get('dm')).trim(),
      link: String(fd.get('link')).trim(),
    });
    saveOverlay(); renderPing();
  });
}

// ---------- 8. REFERENCES ----------
function renderReferences() {
  document.getElementById('refGrid').innerHTML = (state.registry.references || []).map((r) => `
    <article class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span class="card-tag ${r.default ? 'emerald' : 'blue'}">${r.default ? 'DEFAULT · ACTIVE' : 'ACTIVE'}</span>
        <span class="mono muted" style="font-size:11.5px;">${esc(r.resolution)} · ${esc(r.fps)}fps</span>
      </div>
      <h2>${esc(r.name)}</h2>
      ${r.preview_sheet ? `<img class="ref-img" src="${esc(r.preview_sheet)}" alt="${esc(r.name)} contact sheet preview" loading="lazy">` : ''}
      <div class="muted" style="font-size:12.5px;">Source: <a href="${esc(r.source_url)}" target="_blank" rel="noopener" style="color:var(--blue-soft);">${esc(r.source_creator)} ↗</a></div>
      <div style="font-size:12.5px;"><strong>Best for:</strong> ${esc((r.best_for || []).join(', '))}</div>
      <div class="muted" style="font-size:12px;">Safe zone: ${esc(r.safe_zone_note || '')}</div>
    </article>`).join('');
}

// ---------- 9. SETUP EXPORTS ----------
function renderExportButtons() {
  const names = ['pipeline', 'brain', 'autopilot', 'carousels', 'ping', 'analytics_log'];
  const wrap = document.getElementById('exportButtons');
  wrap.innerHTML = names.map((n) => `<button type="button" class="btn-sm" data-exp="${n}">↓ ${n}.json</button>`).join('');
  wrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    const n = b.dataset.exp;
    downloadBlob(new Blob([JSON.stringify(state[n], null, 2) + '\n'], { type: 'application/json' }), `${n}.json`);
  }));
}

document.getElementById('btnExportBundle').addEventListener('click', () => {
  const enc = new TextEncoder();
  const names = ['pipeline', 'brain', 'autopilot', 'carousels', 'ping', 'analytics_log'];
  const files = names.map((n) => ({ name: `data/${n}.json`, data: enc.encode(JSON.stringify(state[n], null, 2) + '\n') }));
  downloadBlob(buildZipBlob(files), `creator-studio-state-${todayISO()}.zip`);
});

document.getElementById('btnResetLocal').addEventListener('click', () => {
  localStorage.removeItem(STORAGE_KEY);
  state = deepClone(baseState);
  dirtyCount = 0;
  renderAll();
});

function renderAll() {
  renderSyncBanner();
  renderTopBar();
  renderBoard();
  renderAutopilot();
  renderBrain();
  renderCarousels();
  renderClipping();
  renderPerformance();
  renderPing();
  renderReferences();
  renderExportButtons();
}

async function init() {
  const savedTheme = localStorage.getItem(THEME_KEY);
  if (savedTheme) applyTheme(savedTheme);

  const loaded = await Promise.all(
    DATA_FILES.map((k) => fetch(`data/${k}.json`).then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status} for data/${k}.json`);
      return r.json();
    }))
  );
  DATA_FILES.forEach((k, i) => { baseState[k] = loaded[i]; });
  state = deepClone(baseState);

  const overlay = loadOverlay();
  if (overlay) {
    ['pipeline', 'analytics_log', 'brain', 'autopilot', 'carousels', 'ping', 'clip_queue'].forEach((k) => {
      if (overlay[k]) state[k] = overlay[k];
    });
    dirtyCount = overlay.dirtyCount || 0;
  }
  renderAll();
}

init().catch((err) => {
  document.getElementById('boardColumns').innerHTML =
    `<div class="empty-box" style="grid-column:1/-1;">Failed to load Creator Studio OS JSON: ${esc(err.message)}</div>`;
});
