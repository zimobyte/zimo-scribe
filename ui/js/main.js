'use strict';
/* Start-up, polling loop, global shortcuts. */

let _pollTimer = null, _polling = false, _prevJobs = {}, _prevDl = '';

function renderChrome() {
  applyStaticI18n();
  const v = $('#verline'); if (v) v.textContent = 'v' + ((S.boot && S.boot.version) || '') + (S.demo && !/[?&]shots/.test(location.search) ? ' · demo' : '');
  renderNavCount(); updatePill();
}
async function pollNow() { clearTimeout(_pollTimer); await pollOnce(); schedulePoll(); }
function schedulePoll() {
  clearTimeout(_pollTimer);
  const active = (S.jobs || []).some((j) => ['queued', 'running'].includes(j.state)) || (S.modelDl && S.modelDl.state === 'running') || (S.updateTask && S.updateTask.state === 'running') || (S.voiceTask && S.voiceTask.state === 'running');
  const wait = document.hidden ? (active ? 4000 : 6000) : active ? 600 : (_calm ? 3500 : 2000);
  _pollTimer = setTimeout(async () => { await pollOnce(); schedulePoll(); }, wait);
}
/* Calm mode: when the window is hidden, unfocused or untouched for a minute, every animation is paused so the app costs ~0% CPU/GPU. */
let _calm = false, _calmTimer = null;
function setCalm(on) {
  if (on === _calm) return; _calm = on;
  document.documentElement.classList.toggle('calm', on);
  if (!on) pollNow();
}
function wakeCalm() {
  clearTimeout(_calmTimer);
  if (!document.hidden && document.hasFocus()) setCalm(false);
  _calmTimer = setTimeout(() => setCalm(true), 60000);
}
function initCalm() {
  ['pointermove', 'keydown', 'pointerdown', 'wheel', 'touchstart'].forEach((ev) => addEventListener(ev, wakeCalm, { passive: true }));
  addEventListener('focus', wakeCalm); addEventListener('blur', () => setCalm(true));
  document.addEventListener('visibilitychange', () => { if (document.hidden) setCalm(true); else wakeCalm(); });
  wakeCalm();
}
async function pollOnce() {
  if (_polling) return; _polling = true;
  try {
    const p = await api.poll();
    S.jobs = p.jobs || []; S.modelDl = p.model_dl || {}; S.update = p.update || {}; S.updateTask = p.update_task || {}; S.voiceTask = p.voice_task || {};
    // finished jobs -> toast + refresh library bits
    S.jobs.forEach((j) => {
      const was = _prevJobs[j.id];
      if (was && was !== 'done' && j.state === 'done') {
        toast(t('toast.ready', { title: j.title }), { kind: 'ok', ms: 8000, action: j.item_id ? { label: t('job.open'), fn: () => go('#/item/' + encodeURIComponent(j.item_id)) } : null });
        S.libCount = (S.libCount || 0) + 1; renderNavCount(); if (S.view === 'home') refreshRecent();
      }
      _prevJobs[j.id] = j.state;
    });
    // model download finished -> refresh model list
    const dlSig = (S.modelDl.state || '') + ':' + (S.modelDl.quality || '');
    if (dlSig !== _prevDl) { if (_prevDl.startsWith('running') && S.modelDl.state === 'done') { S.models = await api.models_status(); toast(t('toast.model.ready'), { kind: 'ok' }); } _prevDl = dlSig; }
    if (S.modelDl.state === 'running' || dlSig !== _prevDl) { /* progress drawn below */ }
    if (S.view === 'home') { renderQueue(false); renderOpts(); renderHomeBanners(); }
    if (S.view === 'settings') Views.settings.refresh();
    if (p.dropped && p.dropped.length) addFiles(p.dropped);
    if (p.opened) { toast(t('home.opened', { n: p.opened }), { kind: 'ok' }); if (S.view !== 'home') go('#/home'); }
    onUpdateState(); if (typeof onVoiceTask === 'function') onVoiceTask();
  } catch (e) { /* backend busy; try again */ }
  _polling = false;
}

/* ----- global keys ----- */
document.addEventListener('keydown', (e) => {
  const mod = e.ctrlKey || e.metaKey, tag = (e.target.tagName || '').toLowerCase(), typing = tag === 'input' || tag === 'textarea' || e.target.isContentEditable;
  if (e.target && e.target.id === 'dictKey') return;             // the shortcut-capture box must receive every key itself
  if (e.key === 'Escape') { if (_menu) return; const top = modalStack[modalStack.length - 1]; if (top && !top.locked) { top.close(); e.preventDefault(); } return; }
  if (e.key === 'F1') { e.preventDefault(); showShortcuts(); return; }
  if (modalStack.length) return;
  if (mod && e.key === ',') { e.preventDefault(); go('#/settings'); }
  else if (mod && e.key.toLowerCase() === 'l' && !typing) { e.preventDefault(); go('#/library'); }
  else if (mod && e.key.toLowerCase() === 'n') { e.preventDefault(); go('#/home'); setTimeout(() => $('#linkIn') && $('#linkIn').focus(), 50); }
  else if (mod && e.key === 'Enter' && S.view === 'home') { e.preventDefault(); startFromHome(); }
  else if (mod && e.key.toLowerCase() === 'k') { e.preventDefault(); go('#/library'); setTimeout(() => $('#libQ') && $('#libQ').focus(), 60); }
});
document.addEventListener('paste', (e) => {
  if (S.view !== 'home' || modalStack.length) return;
  const tag = (e.target.tagName || '').toLowerCase(); if (tag === 'input' || tag === 'textarea' || e.target.isContentEditable) return;
  const urls = extractUrls((e.clipboardData || window.clipboardData).getData('text')); if (urls.length) { e.preventDefault(); addLinks(urls); }
});
// the browser must never navigate away when something is dropped outside our drop logic
window.addEventListener('dragover', (e) => e.preventDefault());
window.addEventListener('drop', (e) => e.preventDefault());
document.addEventListener('contextmenu', (e) => { if (!(e.target.closest('input, textarea, [contenteditable]'))) e.preventDefault(); });
// link clicks inside generated text never navigate the app window
document.addEventListener('click', (e) => { const a = e.target.closest('a[href^="http"]'); if (a) { e.preventDefault(); api.open_url(a.href); } });

/* remember window size */
window.addEventListener('resize', debounce(() => {
  if (S.demo || !_backendReady) return;
  api.window_state(window.outerWidth, window.outerHeight, window.screenX, window.screenY, window.outerWidth >= screen.availWidth - 2 && window.outerHeight >= screen.availHeight - 2);
}, 600));
let _backendReady = false;

async function boot() {
  await waitForBackend();
  let b;
  try { b = await api.bootstrap(); } catch (e) { document.body.innerHTML = `<div style="padding:40px;font:16px system-ui;color:#fff;background:#0b1030;height:100vh">Zimo Scribe could not start its engine.<pre>${esc(String(e))}</pre></div>`; return; }
  S.boot = b; S.settings = b.settings; S.models = b.models; S.ai = b.ai; S.update = b.update || {};
  setLang(S.settings.ui_language || 'en'); applyTheme(); renderChrome();
  _backendReady = true; initCalm();
  S.libCount = null; api.library_list('', 'newest').then((l) => { S.libCount = l.length; renderNavCount(); }).catch(() => {});
  await pollOnce(); schedulePoll();
  if (!location.hash || location.hash === '#') location.hash = '#/home'; else route();
  if (b.first_run) setTimeout(showWelcome, 250);
  document.documentElement.classList.add('ready');
  // the intro plays in the real app; in the demo/test pages it is skipped unless asked for with ?intro
  Intro.ready(S.settings.intro_anim !== false && (!S.demo || /[?&]intro/.test(location.search)));
}
boot();
