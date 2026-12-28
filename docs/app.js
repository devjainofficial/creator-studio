// Creator Studio Live Dashboard (ES Module, zero external deps)
const STAGES = ['ALL', 'IDEA', 'SCRIPTED', 'RECORDED', 'EDITED', 'READY', 'POSTED'];
const STAGE_COLOR = {
  IDEA: 'cyan', SCRIPTED: 'amber', RECORDED: 'amber', EDITED: 'cyan', READY: 'mint', POSTED: 'mint',
};

let pipeline = null;
let registry = null;
let analytics = null;
let activeStage = 'ALL';
let teleTimer = null;
let lastCopyMessage = '';
const copyTimers = new WeakMap();

function esc(s = '') {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// ---------- Copy button (Invoker Commands + CommandEvent & legacyCopy fallbacks) ----------
function legacyCopy(text) {
  const prev = document.activeElement;
  const field = Object.assign(document.createElement('textarea'), { value: text });
  field.setAttribute('readonly', '');
  field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
  document.body.append(field);
  field.select();
  try {
    return document.execCommand('copy');
  } finally {
    field.remove();
    prev?.focus({ preventScroll: true });
  }
}

function reportCopy(button, ok) {
  const tip = button.nextElementSibling;
  clearTimeout(copyTimers.get(button));
  button.removeAttribute('data-copied');
  button.removeAttribute('data-failed');
  let msg = ok ? 'Copied' : 'Copy failed';
  if (msg === lastCopyMessage) msg += '\u00A0'; // ensure VoiceOver re-announces repeats
  lastCopyMessage = msg;
  tip.textContent = '';
  void button.offsetWidth;
  button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
  requestAnimationFrame(() => { tip.textContent = msg; });
  copyTimers.set(button, setTimeout(() => {
    button.removeAttribute('data-copied');
    button.removeAttribute('data-failed');
    tip.textContent = '';
  }, 2000));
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

// ---------- Tabs with hidden="until-found" + beforematch sync ----------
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
const epDialog = document.getElementById('epDialog');
if (!('closedBy' in HTMLDialogElement.prototype)) {
  epDialog.addEventListener('click', (ev) => {
    if (ev.target !== epDialog) return;
    const r = epDialog.getBoundingClientRect();
    const inside = r.top <= ev.clientY && ev.clientY <= r.bottom && r.left <= ev.clientX && ev.clientX <= r.right;
    if (!inside) epDialog.close();
  });
}
epDialog.addEventListener('close', () => {
  if (teleTimer) { clearInterval(teleTimer); teleTimer = null; }
});

// ---------- Renderers ----------
function renderHeaderAndStats() {
  const links = pipeline.channel.drive_links || {};
  const map = [
    ['inbox', '↑ Raw Inbox'], ['exports', '↓ Exports'],
    ['scripts', '✎ Scripts'], ['references', '★ Style Refs'],
  ];
  document.getElementById('driveLinks').innerHTML = map
    .filter(([k]) => links[k])
    .map(([k, lbl]) => `<a class="link-pill" href="${esc(links[k])}" target="_blank" rel="noopener">${lbl}</a>`)
    .join('');

  const eps = pipeline.episodes || [];
  const readyCount = eps.filter((e) => e.stage === 'READY').length;
  const postedCount = eps.filter((e) => e.stage === 'POSTED').length;
  const refCount = (registry.references || []).filter((r) => r.active).length;

  document.getElementById('statsRow').innerHTML = `
    <div class="stat-card"><div class="lbl">Episodes</div><div class="val">${eps.length}</div></div>
    <div class="stat-card accent"><div class="lbl">Ready to Post</div><div class="val">${readyCount}</div></div>
    <div class="stat-card"><div class="lbl">Posted</div><div class="val">${postedCount}</div></div>
    <div class="stat-card warn"><div class="lbl">Active Styles</div><div class="val">${refCount}</div></div>
    <div class="stat-card"><div class="lbl">Updated</div><div class="val mono" style="font-size:18px;padding-top:8px;">${esc(pipeline.updated_at || '-')}</div></div>
  `;
}

function renderFilters() {
  const wrap = document.getElementById('stageFilters');
  wrap.innerHTML = STAGES.map((st) => `
    <button type="button" class="chip" data-stage="${st}" aria-pressed="${st === activeStage}">${st}</button>
  `).join('');
  wrap.querySelectorAll('button').forEach((b) => {
    b.addEventListener('click', () => {
      activeStage = b.dataset.stage;
      renderFilters();
      renderEpisodes();
    });
  });
}

function copyBlock(id, label, text) {
  return `
    <div class="copy-block">
      <div class="copy-head">
        <span class="mono">${esc(label)}</span>
        <span class="copy">
          <button type="button" class="copy-button" command="--copy" commandfor="${id}" aria-label="Copy ${esc(label)}">Copy</button>
          <span class="tip" role="status"></span>
        </span>
      </div>
      <pre><code id="${id}">${esc(text)}</code></pre>
    </div>`;
}

function openEpisode(ep) {
  document.getElementById('dlgMeta').textContent = `${ep.id.toUpperCase()} · ${ep.pillar} · ${ep.stage} · ${ep.reference}`;
  document.getElementById('dlgTitle').textContent = ep.title;

  const igText = `${ep.instagram?.caption || ''}\n\n${(ep.instagram?.hashtags || []).join(' ')}`.trim();
  const ytTags = (ep.youtube?.tags || []).join(', ');
  const linesHtml = (ep.script || []).map((ln) => `
    <div class="tele-line">
      <div class="tele-time">${esc(ln.t)}</div>
      <div class="tele-spoken">${esc(ln.line)}</div>
      <div class="tele-cue">Visual: ${esc(ln.cue)}</div>
    </div>`).join('');

  const hooksHtml = (ep.hooks || []).map((h) => `<li>${esc(h)}</li>`).join('');

  document.getElementById('dlgBody').innerHTML = `
    <section>
      <div class="tele-controls">
        <strong style="font-size:14px;">Mobile Teleprompter</strong>
        <button type="button" class="chip" id="telePlay">▶ Auto-Scroll</button>
        <label class="muted" style="font-size:12px;">Speed <input id="teleSpeed" type="range" min="1" max="5" value="2"></label>
      </div>
      <div class="tele-box" id="teleBox">${linesHtml}</div>
    </section>

    <section>
      <h3 style="margin:0 0 8px;font-size:15px;">Hook Variants</h3>
      <ul class="hooks-list">${hooksHtml}</ul>
    </section>

    <section>
      <h3 style="margin:0 0 10px;font-size:15px;">1-Tap Publishing Package</h3>
      <div class="pkg-grid">
        ${copyBlock('igCap', 'Instagram Caption + Hashtags', igText)}
        ${copyBlock('ytTitle', 'YouTube Shorts Title', ep.youtube?.title || '')}
        ${copyBlock('ytDesc', 'YouTube Description', ep.youtube?.description || '')}
        ${copyBlock('ytTags', 'YouTube Tags', ytTags)}
        ${copyBlock('ytPin', 'Pinned Debate Comment', ep.youtube?.pinned_comment || '')}
      </div>
    </section>
  `;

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

  epDialog.showModal();
}

function renderEpisodes() {
  const grid = document.getElementById('episodeGrid');
  const list = (pipeline.episodes || []).filter((e) => activeStage === 'ALL' || e.stage === activeStage);
  if (!list.length) {
    grid.innerHTML = `<div class="empty-box" style="grid-column:1/-1;">No episodes in <strong>${esc(activeStage)}</strong> yet. Ask in chat to research a topic and script your next Reel.</div>`;
    return;
  }
  grid.innerHTML = list.map((ep) => `
    <article class="card ep-card ${ep.stage === 'READY' ? 'ep-ready' : ''}" data-id="${esc(ep.id)}">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <span class="card-tag ${STAGE_COLOR[ep.stage] || 'cyan'}">${esc(ep.stage)}</span>
        <span class="mono muted" style="font-size:11.5px;">${esc(ep.id.toUpperCase())}</span>
      </div>
      <h2>${esc(ep.title)}</h2>
      <div class="ep-meta">
        <span>${esc(ep.pillar)}</span>
        <span>· ${esc(ep.duration || 'TBD')}</span>
        <span>· <code>${esc(ep.reference)}</code></span>
      </div>
      ${ep.raw_removed ? `<div class="muted" style="font-size:12.5px;">Cut: ${esc(ep.raw_removed)}</div>` : ''}
      <button type="button" class="btn-open">Open Teleprompter &amp; Copy Pack →</button>
    </article>`).join('');

  grid.querySelectorAll('.ep-card').forEach((card) => {
    const ep = list.find((e) => e.id === card.dataset.id);
    card.addEventListener('click', () => openEpisode(ep));
  });
}

function renderReferences() {
  const grid = document.getElementById('refGrid');
  grid.innerHTML = (registry.references || []).map((r) => `
    <article class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span class="card-tag ${r.default ? 'mint' : 'cyan'}">${r.default ? 'DEFAULT · ACTIVE' : 'ACTIVE'}</span>
        <span class="mono muted" style="font-size:11.5px;">${esc(r.resolution)} · ${esc(r.fps)}fps</span>
      </div>
      <h2>${esc(r.name)}</h2>
      ${r.preview_sheet ? `<img class="ref-img" src="${esc(r.preview_sheet)}" alt="${esc(r.name)} contact sheet preview" loading="lazy">` : ''}
      <div class="muted" style="font-size:13px;">Source: <a href="${esc(r.source_url)}" target="_blank" rel="noopener" style="color:var(--cyan);">${esc(r.source_creator)} ↗</a></div>
      <div style="font-size:12.5px;"><strong>Best for:</strong> ${esc((r.best_for || []).join(', '))}</div>
      <div class="muted" style="font-size:12px;">Safe zone: ${esc(r.safe_zone_note || '')}</div>
    </article>`).join('');
}

function renderAnalytics() {
  const wrap = document.getElementById('analyticsWrap');
  const rows = analytics.entries || [];
  if (!rows.length) {
    wrap.innerHTML = `<div class="empty-box">No 48h metrics logged yet. Once you post <strong>ep001</strong>, drop your 3s hold %, avg % viewed, saves, and shares in chat!</div>`;
    return;
  }
  wrap.innerHTML = `<div class="kanban-grid">${rows.map((r) => `
    <article class="card">
      <div class="card-tag cyan">${esc(r.platform)}</div>
      <h2>${esc(r.episode_id)}</h2>
      <div class="ep-meta"><span>Hold: <b>${esc(r.hold_3s)}%</b></span><span>AVD: <b>${esc(r.avg_pct)}%</b></span><span>Saves: <b>${esc(r.saves)}</b></span><span>Shares: <b>${esc(r.shares)}</b></span></div>
    </article>`).join('')}</div>`;
}

async function init() {
  const [p, r, a] = await Promise.all([
    fetch('data/pipeline.json').then((x) => x.json()),
    fetch('data/registry.json').then((x) => x.json()),
    fetch('data/analytics_log.json').then((x) => x.json()),
  ]);
  pipeline = p; registry = r; analytics = a;
  renderHeaderAndStats();
  renderFilters();
  renderEpisodes();
  renderReferences();
  renderAnalytics();
}

init().catch((err) => {
  document.getElementById('episodeGrid').innerHTML = `<div class="empty-box">Failed to load studio JSON: ${esc(err.message)}</div>`;
});
