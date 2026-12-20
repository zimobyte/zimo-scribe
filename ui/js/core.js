'use strict';
/* Zimo Scribe interface: shared helpers (i18n, bridge, toasts, modals, menus, markdown). No frameworks. */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ic = (n, cls = '') => `<svg class="ico ${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const debounce = (fn, ms) => { let h; return (...a) => { clearTimeout(h); h = setTimeout(() => fn(...a), ms); }; };

/* ---------- state ---------- */
const S = {
  boot: null, settings: {}, jobs: [], modelDl: {}, update: {}, updateTask: {}, voiceTask: {}, voiceOpts: null, ai: [], models: [],
  view: 'home', demo: false, lang: 'en',
};
const Views = {};

/* ---------- i18n ---------- */
window.I18N = window.I18N || {};
const RTL = new Set(['fa', 'ar', 'he', 'ur']);
function t(key, vars) {
  const d = I18N[S.lang] || {};
  let s = d[key];
  if (s === undefined) s = (I18N.en || {})[key];
  if (s === undefined) return key;
  return vars ? s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] ?? m)) : s;
}
function tOr(key, fallback, vars) {
  const has = (I18N[S.lang] && I18N[S.lang][key] !== undefined) || (I18N.en && I18N.en[key] !== undefined);
  return has ? t(key, vars) : fallback;
}
function setLang(code) {
  S.lang = I18N[code] ? code : 'en';
  document.documentElement.lang = S.lang;
  document.documentElement.dir = RTL.has(S.lang) ? 'rtl' : 'ltr';
  applyStaticI18n();
}
function applyStaticI18n() {
  $$('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  $$('[data-i18n-title]').forEach((el) => { el.title = t(el.dataset.i18nTitle); });
}
const UI_LANGS = () => [['en', 'English'], ['fa', 'فارسی']]; // Persian last on purpose

/* ---------- formatting ---------- */
function fmtDur(sec) {
  sec = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  const p = (n) => String(n).padStart(2, '0');
  return h ? `${h}:${p(m)}:${p(s)}` : `${m}:${p(s)}`;
}
function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d)) return '';
  try { return d.toLocaleDateString(S.lang, { month: 'short', day: 'numeric', year: 'numeric' }); } catch (e) { return iso.slice(0, 10); }
}
function fmtMB(bytes) { return bytes >= 1e9 ? (bytes / 1e9).toFixed(1) + ' GB' : Math.round(bytes / 1e6) + ' MB'; }
function tsToSec(ts) { return ts.split(':').reduce((a, p) => a * 60 + parseFloat(p), 0); }
function platformIcon(p) { return ({ youtube: 'youtube', instagram: 'camera', file: 'file' })[p] || 'video'; }
function langName(code) {
  const l = (window.LANGUAGES || []).find((x) => x.code === (code || '').split('-')[0].toLowerCase());
  return l ? l.name : (code || '');
}
function nativeName(code) {
  const l = (window.LANGUAGES || []).find((x) => x.code === code);
  return l ? l.native : code;
}

/* ---------- backend bridge ---------- */
let _backend = null;
const api = new Proxy({}, { get: (_, name) => (...a) => {
  if (!_backend) return Promise.reject(new Error('Backend not ready'));
  return Promise.resolve(_backend[name](...a));
} });
function waitForBackend() {
  return new Promise((resolve) => {
    const useDemo = () => { S.demo = true; _backend = window.DemoBackend; resolve(); };
    const real = () => { _backend = window.pywebview.api; resolve(); };
    if (location.search.includes('demo')) return useDemo();
    if (window.pywebview && window.pywebview.api && window.pywebview.api.bootstrap) return real();
    window.addEventListener('pywebviewready', real, { once: true });
    setTimeout(() => { if (!_backend && !(window.pywebview && window.pywebview.api)) useDemo(); }, 6000);
  });
}

/* ---------- theme ---------- */
const mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
function applyTheme() {
  const th = S.settings.theme || 'system';
  const resolved = th === 'system' ? (mq && mq.matches ? 'light' : 'dark') : th;
  document.documentElement.dataset.theme = resolved;
  document.documentElement.style.setProperty('--tfs', (S.settings.font_size || 15) + 'px');
}
if (mq && mq.addEventListener) mq.addEventListener('change', applyTheme);
async function saveSettings(patch) {
  const r = await api.settings_set(patch);
  if (r.ok) { S.settings = r.settings; if (r.out_dir) S.boot.out_dir = r.out_dir; applyTheme(); } else toast(r.error, { kind: 'bad' });
  return r;
}

/* ---------- toasts ---------- */
function toast(msg, o = {}) {
  const el = document.createElement('div');
  el.className = 'toast ' + (o.kind || 'info');
  el.innerHTML = `${ic(o.kind === 'ok' ? 'check' : o.kind === 'bad' ? 'alert' : 'info')}<div class="grow">${esc(msg)}</div>` +
    (o.action ? `<button class="btn sm primary">${esc(o.action.label)}</button>` : '');
  if (o.action) $('button', el).onclick = () => { o.action.fn(); el.remove(); };
  $('#toasts').appendChild(el);
  setTimeout(() => el.remove(), o.ms || (o.action ? 9000 : 4200));
}
async function copyText(text, msg) {
  try { await navigator.clipboard.writeText(text); } catch (e) {
    const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (e2) { /* ignore */ } ta.remove();
  }
  toast(msg || t('toast.copied'), { kind: 'ok' });
}

/* ---------- modal ---------- */
const modalStack = [];
function openModal(o) {
  const ov = document.createElement('div');
  ov.className = 'overlay';
  ov.innerHTML = `<div class="modal ${o.wide ? 'wide' : ''}" role="dialog" aria-modal="true">
    ${o.hero ? `<div class="mhero">${o.hero}</div>` : ''}
    <div class="modal-head"><h2>${esc(o.title || '')}</h2>${o.locked ? '' : `<button class="btn sm icon ghost" data-close aria-label="${esc(t('common.close'))}">${ic('x')}</button>`}</div>
    <div class="modal-body"></div>
    ${o.foot && o.foot.length ? '<div class="modal-foot"></div>' : ''}</div>`;
  const body = $('.modal-body', ov);
  if (typeof o.body === 'string') body.innerHTML = o.body; else if (o.body) body.appendChild(o.body);
  const m = { el: ov, body, close() { const i = modalStack.indexOf(m); if (i >= 0) modalStack.splice(i, 1); ov.remove(); if (o.onClose) o.onClose(); }, locked: !!o.locked };
  (o.foot || []).forEach((f) => {
    const b = document.createElement('button');
    b.className = 'btn ' + (f.kind || '') ; b.innerHTML = (f.icon ? ic(f.icon) : '') + esc(f.label);
    b.onclick = async () => { const keep = f.onClick ? await f.onClick(m, b) : false; if (!keep && !f.keep) m.close(); };
    $('.modal-foot', ov).appendChild(b); if (f.id) b.id = f.id;
  });
  const x = $('[data-close]', ov); if (x) x.onclick = () => m.close();
  ov.addEventListener('mousedown', (e) => { if (e.target === ov && !m.locked) m.close(); });
  $('#layer').appendChild(ov); modalStack.push(m);
  const first = $('input, textarea, .btn.primary', ov); if (first && o.focus !== false) setTimeout(() => first.focus(), 30);
  return m;
}
function confirmBox(title, text, okLabel, danger) {
  return new Promise((resolve) => {
    let done = false;
    const m = openModal({ title, body: `<p class="muted">${esc(text)}</p>`, onClose: () => { if (!done) resolve(false); },
      foot: [{ label: t('common.cancel'), kind: 'ghost' }, { label: okLabel || t('common.ok'), kind: danger ? 'danger' : 'primary', onClick: () => { done = true; resolve(true); } }] });
    return m;
  });
}
function promptBox(title, value, okLabel) {
  return new Promise((resolve) => {
    let done = false;
    const m = openModal({ title, body: `<input class="input" id="pbIn" value="${esc(value || '')}">`, onClose: () => { if (!done) resolve(null); },
      foot: [{ label: t('common.cancel'), kind: 'ghost' }, { label: okLabel || t('common.save'), kind: 'primary', onClick: () => { done = true; resolve($('#pbIn').value); } }] });
    $('#pbIn', m.el).addEventListener('keydown', (e) => { if (e.key === 'Enter') { done = true; resolve($('#pbIn').value); m.close(); } });
  });
}

/* ---------- menus ---------- */
let _menu = null;
function closeMenu() { if (_menu) { _menu.remove(); _menu = null; document.removeEventListener('mousedown', _menuOutside, true); document.removeEventListener('keydown', _menuKey, true); } }
function _menuOutside(e) { if (_menu && !_menu.contains(e.target)) closeMenu(); }
function _menuKey(e) { if (e.key === 'Escape') { closeMenu(); e.stopPropagation(); } }
function showMenu(anchor, items, o = {}) {
  closeMenu();
  const m = document.createElement('div'); m.className = 'menu'; m.setAttribute('role', 'menu');
  const render = (filter) => {
    $$('.mi', m).forEach((n) => n.remove());
    items.forEach((it) => {
      if (filter && (it.hr || it.header || !(it.label + ' ' + (it.sub || '') + ' ' + (it.keywords || '')).toLowerCase().includes(filter))) return;
      let n;
      if (it.hr) n = document.createElement('hr');
      else if (it.header) { n = document.createElement('div'); n.className = 'mh'; n.textContent = it.header; }
      else {
        n = document.createElement('button'); n.type = 'button';
        n.className = it.on ? 'on' : '';
        n.innerHTML = (it.icon ? ic(it.icon) : '') + `<span class="ellipsis">${esc(it.label)}</span>` + (it.sub ? `<span class="sub">${esc(it.sub)}</span>` : '') + (it.on ? ic('check') : '');
        n.onclick = () => { if (!it.keep) closeMenu(); if (it.onClick) it.onClick(); };
      }
      n.classList.add('mi'); m.appendChild(n);
    });
  };
  if (o.search) {
    const inp = document.createElement('input'); inp.placeholder = o.search; inp.setAttribute('aria-label', o.search);
    inp.oninput = () => render(inp.value.trim().toLowerCase());
    inp.onkeydown = (e) => { if (e.key === 'Enter') { const f = $('button.mi', m); if (f) f.click(); } };
    m.appendChild(inp);
  }
  render('');
  document.body.appendChild(m); _menu = m;
  const r = anchor.getBoundingClientRect(), mw = Math.min(320, Math.max(m.offsetWidth, o.minWidth || 0, 190));
  const rtl = document.documentElement.dir === 'rtl';
  let left = rtl ? r.right - mw : r.left;
  left = Math.max(8, Math.min(left, innerWidth - mw - 8));
  let top = r.bottom + 6;
  if (top + m.offsetHeight > innerHeight - 8) top = Math.max(8, r.top - m.offsetHeight - 6);
  Object.assign(m.style, { left: left + 'px', top: top + 'px', minWidth: mw + 'px' });
  setTimeout(() => { document.addEventListener('mousedown', _menuOutside, true); document.addEventListener('keydown', _menuKey, true); }, 0);
  const inp = $('input', m); if (inp) inp.focus();
  return m;
}
function pickLanguage(anchor, o) {
  const recent = (S.settings.recent_languages || []).filter((c) => (window.LANGUAGES || []).some((l) => l.code === c)).slice(0, 4);
  const mk = (l) => ({ label: l.name, sub: l.native !== l.name ? l.native : '', on: o.value === l.code, keywords: l.code + ' ' + l.native, onClick: () => o.onPick(l.code) });
  const items = [];
  if (o.allowAuto) items.push({ label: o.autoLabel || t('lang.auto'), on: !o.value || o.value === 'auto', onClick: () => o.onPick(o.autoValue ?? 'auto') });
  if (o.allowNone) items.push({ label: t('lang.none'), on: !o.value, onClick: () => o.onPick('') });
  if (recent.length) { items.push({ header: t('lang.recent') }); recent.forEach((c) => { const l = LANGUAGES.find((x) => x.code === c); if (l) items.push(mk(l)); }); }
  items.push({ header: t('lang.all') });
  (window.LANGUAGES || []).forEach((l) => items.push(mk(l)));
  return showMenu(anchor, items, { search: t('lang.search'), minWidth: 250 });
}
async function rememberLanguage(code) {
  if (!code || code === 'auto') return;
  const r = [code, ...(S.settings.recent_languages || []).filter((c) => c !== code)].slice(0, 6);
  S.settings.recent_languages = r; api.settings_set({ recent_languages: r });
}

/* ---------- markdown (safe: escapes first) ---------- */
function md(src) {
  const lines = esc(src || '').split(/\r?\n/);
  const out = []; let list = null;
  const inline = (s) => s
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[\s(])\*(?!\s)(.+?)\*(?=[\s).,;:!?]|$)/g, '$1<em>$2</em>')
    .replace(/\[((?:\d{1,2}:)?\d{1,2}:\d{2})\]/g, (m, ts) => `<button class="tsx" data-seek="${tsToSec(ts)}" title="${esc(t('ws.jump'))}">${ts}</button>`);
  const close = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (const raw of lines) {
    const l = raw.trimEnd(); let m;
    if (!l.trim()) { close(); continue; }
    if ((m = l.match(/^#{1,3}\s+(.*)$/))) { close(); out.push(`<h3>${inline(m[1])}</h3>`); continue; }
    if ((m = l.match(/^\s*[-*•]\s+(.*)$/))) { if (list !== 'ul') { close(); out.push('<ul>'); list = 'ul'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    if ((m = l.match(/^\s*\d+[.)]\s+(.*)$/))) { if (list !== 'ol') { close(); out.push('<ol>'); list = 'ol'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    close(); out.push(`<p>${inline(l)}</p>`);
  }
  close(); return out.join('');
}

/* ---------- mascot ---------- */
let _mid = 0;
function mascot(cls = 'mascot') {
  const id = 'm' + (++_mid);
  return `<svg class="${cls}" viewBox="0 0 200 200" role="img" aria-label="Zimo Scribe">
  <defs>
    <linearGradient id="${id}h" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#7c3aed"/></linearGradient>
    <linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#dfe4ff"/></linearGradient>
    <linearGradient id="${id}e" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#67e8f9"/></linearGradient>
    <filter id="${id}g" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  </defs>
  <ellipse cx="100" cy="188" rx="48" ry="6" fill="#000" opacity=".22"/>
  <rect x="68" y="148" width="64" height="36" rx="16" fill="url(#${id}b)"/>
  <g fill="url(#${id}e)" opacity=".95"><rect x="86" y="160" width="5" height="10" rx="2.5"/><rect x="96" y="156" width="5" height="18" rx="2.5"/><rect x="106" y="161" width="5" height="8" rx="2.5"/></g>
  <path d="M70 60 L61 27 L92 52 Z" fill="url(#${id}h)"/><path d="M130 60 L139 27 L108 52 Z" fill="url(#${id}h)"/>
  <rect x="26" y="90" width="17" height="34" rx="8" fill="url(#${id}h)"/><rect x="157" y="90" width="17" height="34" rx="8" fill="url(#${id}h)"/>
  <rect x="38" y="50" width="124" height="102" rx="44" fill="url(#${id}b)"/>
  <rect x="54" y="74" width="92" height="56" rx="26" fill="#0b1030"/>
  <rect x="55" y="75" width="90" height="54" rx="25" fill="none" stroke="#8b5cf6" stroke-opacity=".5"/>
  <g filter="url(#${id}g)"><rect x="76" y="90" width="13" height="22" rx="6.5" fill="url(#${id}e)"/><rect x="111" y="90" width="13" height="22" rx="6.5" fill="url(#${id}e)"/>
  <path d="M92 118 Q100 125 108 118" fill="none" stroke="#22d3ee" stroke-width="3.4" stroke-linecap="round"/></g>
  <g fill="none" stroke="#22d3ee" stroke-width="3" stroke-linecap="round" opacity=".85"><path d="M182 96q6 11 0 22"/><path d="M190 88q11 19 0 38" opacity=".55"/></g>
</svg>`;
}

/* ---------- friendly errors ---------- */
function errorBox(err, jobId) {
  const k = 'err.' + err.code;
  const title = tOr(k + '.title', err.title), why = tOr(k + '.why', err.why), fix = tOr(k + '.fix', err.fix);
  const acts = (err.actions || []).map((a) => {
    if (a === 'retry') return jobId ? `<button class="btn sm primary" data-eact="retry" data-job="${esc(jobId)}">${ic('refresh')}${esc(t('err.retry'))}</button>` : '';
    if (a.startsWith('settings:')) return `<button class="btn sm" data-eact="${esc(a)}">${ic('sliders')}${esc(t('err.open.' + a.split(':')[1]))}</button>`;
    if (a === 'updates') return `<button class="btn sm" data-eact="updates">${ic('upcircle')}${esc(t('err.open.updates'))}</button>`;
    if (a === 'details') return `<button class="btn sm ghost" data-eact="details" data-details="${esc(err.details || '')}">${ic('copy')}${esc(t('err.details'))}</button>`;
    return '';
  }).join('');
  return `<div class="errbox"><h4>${esc(title)}</h4><p>${esc(why)}</p>${fix ? `<p class="muted">${esc(fix)}</p>` : ''}<div class="acts">${acts}</div></div>`;
}
document.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-eact]'); if (!b) return;
  const a = b.dataset.eact;
  if (a === 'retry') { const r = await api.job_retry(b.dataset.job); if (!r.ok && r.error) toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' }); }
  else if (a.startsWith('settings:')) go('#/settings/' + a.split(':')[1]);
  else if (a === 'updates') go('#/settings/updates');
  else if (a === 'details') {
    const text = b.dataset.details || '';
    openModal({ title: t('err.details'), body: `<div class="pre">${esc(text)}</div>`, foot: [{ label: t('common.copy'), icon: 'copy', kind: 'primary', keep: true, onClick: () => { copyText(text); return true; } }, { label: t('common.close'), kind: 'ghost' }] });
  }
});

/* ---------- routing ---------- */
function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }
function parseRoute() {
  const h = (location.hash || '#/home').replace(/^#\/?/, '').split('/');
  return { view: h[0] || 'home', param: h.slice(1).map(decodeURIComponent).join('/') };
}
function route() {
  closeMenu();
  const { view, param } = parseRoute();
  const name = Views[view] ? view : 'home';
  const prev = S.view;
  if (prev !== name && Views[prev] && Views[prev].leave) Views[prev].leave();
  S.view = name;
  $$('.view').forEach((v) => v.classList.toggle('active', v.id === 'view-' + name));
  $$('#nav a').forEach((a) => a.classList.toggle('active', a.dataset.nav === (name === 'item' ? 'library' : name)));
  if (Views[name] && Views[name].show) Views[name].show(param);
}
window.addEventListener('hashchange', route);
