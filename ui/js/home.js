'use strict';
/* Home: paste a link, choose options, watch the queue. */

const H = { draft: { links: [], files: [] }, opts: null, moreOpen: false, clipSeen: '', built: false, recent: [], libCount: null, sig: '' };

function homeOpts() {
  if (!H.opts) {
    const s = S.settings;
    H.opts = { lang: s.default_language || 'auto', quality: s.quality || 'balanced', source: s.source || 'smart',
      extras: { ...(s.extras || {}) }, translate_to: s.translate_to || '', keep_audio: s.keep_audio !== false, reply_language: s.reply_language || '',
      speakers: +s.detect_speakers_default || 0, clean_audio: !!s.clean_audio };
  }
  return H.opts;
}
function resetHomeOpts() { H.opts = null; }

Views.home = {
  show() { this.build(); refreshRecent(); checkClipboard(); },
  build() {
    const root = $('#view-home');
    const keep = $('#linkIn') ? $('#linkIn').value : '';
    const o = homeOpts();
    root.innerHTML = `<div class="page">
      <div id="homeBanners"></div>
      <div class="hero"><div><h1>${esc(t('home.title1'))}<br><em>${esc(t('home.title2'))}</em></h1><p>${esc(t('home.sub'))}</p></div>${mascot()}</div>
      <div id="clipBanner"></div>
      <div class="linkbox" id="linkbox">
        ${ic('link')}
        <input id="linkIn" placeholder="${esc(t('home.placeholder'))}" autocomplete="off" spellcheck="false" aria-label="${esc(t('home.placeholder'))}">
        <button class="btn ghost" id="pasteBtn" title="${esc(t('home.paste'))}">${ic('paste')}<span>${esc(t('home.paste'))}</span></button>
        <button class="btn primary lg" id="goBtn">${ic('sparkles')}<span id="goLbl">${esc(t('home.go'))}</span></button>
        <div class="drafts" id="drafts"></div>
      </div>
      <div class="subline"><button class="btn sm" id="fileBtn">${ic('file')}${esc(t('home.openfile'))}</button><button class="btn sm" id="folderBtn">${ic('folder')}${esc(t('home.openfolder'))}</button><button class="btn sm" id="phoneBtn">${ic('wifi')}${esc(t('home.phone'))}</button><button class="btn sm" id="recBtn" style="display:none">${ic('mic')}${esc(t('home.record'))}</button><span class="faint">${esc(t('home.drop'))}</span></div>
      <div class="optbar" id="optbar"></div>
      <div id="more"></div>
      <div id="queueWrap"></div>
      <div id="recentWrap"></div>
      <div id="howWrap"></div></div>`;
    $('#linkIn').value = keep;
    $('#goBtn').onclick = startFromHome;
    $('#pasteBtn').onclick = pasteFromClipboard;
    $('#fileBtn').onclick = async () => { const f = await api.pick_files(); if (f && f.length) addFiles(f); };
    $('#folderBtn').onclick = async () => { const f = await api.pick_media_folder(); if (f && f.length) addFiles(f); else if (f) toast(t('home.folder.empty'), { kind: 'info' }); };
    $('#phoneBtn').onclick = openPhone;
    $('#recBtn').onclick = openRecorder;
    loadRecorderInfo().then((r) => { const b = $('#recBtn'); if (b && r.supported) b.style.display = ''; });
    $('#linkIn').addEventListener('keydown', (e) => { if (e.key === 'Enter') startFromHome(); });
    $('#linkIn').addEventListener('paste', onLinkPaste);
    $('#linkIn').addEventListener('input', renderGoLabel);
    renderDrafts(); renderOpts(); renderMore(); renderQueue(true); renderRecent(); renderHomeBanners();
    H.built = true;
  },
};

/* ----- drafts (links/files waiting to start) ----- */
function renderDrafts() {
  const box = $('#drafts'); if (!box) return;
  const items = [
    ...H.draft.links.map((u, i) => ({ k: 'l', i, label: u.replace(/^https?:\/\/(www\.)?/, ''), icon: 'link' })),
    ...H.draft.files.map((p, i) => ({ k: 'f', i, label: p.split(/[\\/]/).pop(), icon: 'file' })),
  ];
  box.innerHTML = items.map((d) => `<span class="draft">${ic(d.icon)}<span class="ellipsis" style="max-width:340px">${esc(d.label)}</span><button data-dk="${d.k}" data-di="${d.i}" aria-label="${esc(t('common.remove'))}">${ic('x')}</button></span>`).join('');
  box.style.display = items.length ? '' : 'none';
  $$('button', box).forEach((b) => { b.onclick = () => { (b.dataset.dk === 'l' ? H.draft.links : H.draft.files).splice(+b.dataset.di, 1); renderDrafts(); }; });
  renderGoLabel();
}
function renderGoLabel() {
  const l = $('#goLbl'); if (!l) return;
  const n = H.draft.links.length + H.draft.files.length + (($('#linkIn') && $('#linkIn').value.trim()) ? 1 : 0);
  l.textContent = n > 1 ? t('home.go.n', { n }) : t('home.go');
}
function addLinks(urls) {
  urls.forEach((u) => { if (!H.draft.links.includes(u)) H.draft.links.push(u); });
  renderDrafts();
}
function addFiles(paths) {
  paths.forEach((p) => { if (!H.draft.files.includes(p)) H.draft.files.push(p); });
  renderDrafts(); if (S.view !== 'home') go('#/home');
  toast(t('home.files.ready', { n: paths.length }), { kind: 'info' });
}
function extractUrls(text) {
  const m = (text || '').match(/https?:\/\/[^\s<>"']+/gi) || [];
  return Array.from(new Set(m.map((u) => u.replace(/[.,;)\]}»”’]+$/, ''))));
}
function onLinkPaste(e) {
  const text = (e.clipboardData || window.clipboardData).getData('text');
  const urls = extractUrls(text);
  if (urls.length > 1) { e.preventDefault(); addLinks(urls); $('#linkIn').value = ''; }
  setTimeout(renderGoLabel, 0);
}
async function pasteFromClipboard() {
  let text = '';
  try { text = await api.clipboard_text(); } catch (e) { /* ignore */ }
  if (!text) { try { text = await navigator.clipboard.readText(); } catch (e) { /* ignore */ } }
  const urls = extractUrls(text);
  if (!urls.length) { toast(t('home.noclip'), { kind: 'info' }); return; }
  if (urls.length === 1 && !H.draft.links.length) { $('#linkIn').value = urls[0]; renderGoLabel(); $('#linkIn').focus(); } else addLinks(urls);
}

/* ----- clipboard banner ----- */
async function checkClipboard() {
  if (S.view !== 'home' || !S.settings.clipboard_watch) return;
  let u = '';
  try { u = await api.clipboard_url(); } catch (e) { return; }
  const box = $('#clipBanner'); if (!box) return;
  if (!u || u === H.clipSeen || H.draft.links.includes(u) || $('#linkIn').value.trim() === u) { if (!u) box.innerHTML = ''; return; }
  box.innerHTML = `<div class="banner info">${ic('paste')}<div class="grow ellipsis"><b>${esc(t('home.clip.found'))}</b> <span class="muted">${esc(u.replace(/^https?:\/\//, ''))}</span></div>
    <button class="btn sm primary" id="clipUse">${esc(t('home.clip.use'))}</button><button class="btn sm icon ghost" id="clipNo" aria-label="${esc(t('common.close'))}">${ic('x')}</button></div>`;
  $('#clipUse').onclick = () => { H.clipSeen = u; box.innerHTML = ''; $('#linkIn').value = u; renderGoLabel(); $('#linkIn').focus(); };
  $('#clipNo').onclick = () => { H.clipSeen = u; box.innerHTML = ''; };
}
window.addEventListener('focus', () => setTimeout(checkClipboard, 150));

/* ----- options ----- */
function qualityInfo(q) { return (S.models || []).find((m) => m.key === q) || { mb: 0, ready: false }; }
function renderOpts() {
  const bar = $('#optbar'); if (!bar) return;
  const o = homeOpts(), qi = qualityInfo(o.quality), dl = S.modelDl || {};
  const dling = dl.state === 'running' && dl.quality === o.quality;
  const note = qi.ready ? `<span class="modelnote ready">${ic('check')}${esc(t('home.model.ready'))}</span>`
    : dling ? `<span class="modelnote">${ic('download')}${esc(t('home.model.dl', { pct: dl.pct || 0 }))}</span>`
      : `<button class="modelnote" id="mdlBtn" title="${esc(t('home.model.tip'))}">${ic('download')}${esc(t('home.model.once', { mb: qi.mb }))}</button>`;
  const ex = ['summary', 'simple', 'points', 'chapters'];
  bar.innerHTML = `
    <div class="optgroup"><button class="chip" id="langBtn">${ic('globe')}<span>${esc(o.lang === 'auto' ? t('lang.auto') : langName(o.lang))}</span>${ic('down')}</button></div>
    <div class="optgroup"><div class="seg" role="group" aria-label="${esc(t('opt.quality'))}">${['fast', 'balanced', 'best'].map((q) => `<button data-q="${q}" class="${o.quality === q ? 'on' : ''}">${esc(t('q.' + q))}</button>`).join('')}</div>${note}</div>
    <div class="optgroup"><span class="optlabel">${esc(t('opt.ai'))}</span>${ex.map((k) => `<button class="chip ${o.extras[k] ? 'on' : ''}" data-ex="${k}">${ic(({ summary: 'list', simple: 'wand', points: 'bolt', chapters: 'clock' })[k])}${esc(t('ex.' + k))}</button>`).join('')}</div>
    <button class="chip ${H.moreOpen ? 'on' : ''}" id="moreBtn">${ic('sliders')}${esc(t('opt.more'))}${ic(H.moreOpen ? 'up' : 'down')}</button>`;
  $('#langBtn').onclick = (e) => pickLanguage(e.currentTarget, { value: o.lang, allowAuto: true, onPick: (c) => { o.lang = c; rememberLanguage(c); renderOpts(); } });
  $$('[data-q]', bar).forEach((b) => { b.onclick = () => { o.quality = b.dataset.q; renderOpts(); }; });
  $$('[data-ex]', bar).forEach((b) => { b.onclick = () => { o.extras[b.dataset.ex] = !o.extras[b.dataset.ex]; renderOpts(); }; });
  $('#moreBtn').onclick = () => { H.moreOpen = !H.moreOpen; renderOpts(); renderMore(); };
  const mb = $('#mdlBtn'); if (mb) mb.onclick = () => { api.model_download(o.quality); toast(t('home.model.started'), { kind: 'info' }); };
}
function renderMore() {
  const box = $('#more'); if (!box) return;
  if (!H.moreOpen) { box.innerHTML = ''; return; }
  const o = homeOpts();
  box.innerHTML = `<div class="more">
    <div class="fld"><span>${esc(t('opt.source'))}</span><div class="srcopts">${['smart', 'captions', 'whisper'].map((k) => `<button class="srcopt ${o.source === k ? 'on' : ''}" data-src="${k}"><span>${ic(({ smart: 'sparkles', captions: 'cc', whisper: 'mic' })[k])}</span><span><b>${esc(t('src.' + k))}</b><small>${esc(t('src.' + k + '.d'))}</small></span></button>`).join('')}</div></div>
    <div class="fld"><span>${esc(t('opt.translate'))}</span><button class="btn" id="trBtn" style="justify-content:space-between">${ic('globe')}<span class="grow" style="text-align:start">${esc(o.translate_to ? langName(o.translate_to) : t('lang.none'))}</span>${ic('down')}</button>
      <span class="faint" style="font-weight:400">${esc(t('opt.translate.d'))}</span>
      <span style="margin-top:6px">${esc(t('opt.reply'))}</span><button class="btn" id="rlBtn" style="justify-content:space-between">${ic('chat')}<span class="grow" style="text-align:start">${esc(o.reply_language ? langName(o.reply_language) : t('lang.same'))}</span>${ic('down')}</button></div>
    <div class="fld"><span>${esc(t('opt.audio'))}</span><label style="display:flex;gap:12px;align-items:center;font-weight:400"><span class="switch"><input type="checkbox" id="kaSw" ${o.keep_audio ? 'checked' : ''}><i></i></span><span>${esc(t('opt.audio.d'))}</span></label>
      <span style="margin-top:6px">${esc(t('opt.clean'))}</span><label style="display:flex;gap:12px;align-items:center;font-weight:400"><span class="switch"><input type="checkbox" id="ccSw" ${o.clean_audio ? 'checked' : ''}><i></i></span><span>${esc(t('opt.clean.d'))}</span></label></div>
    <div class="fld" style="grid-column:1/-1"><span>${esc(t('opt.speakers'))}</span><div class="seg" id="spkSeg" role="group" aria-label="${esc(t('opt.speakers'))}">${[[0, t('spk.off')], [1, t('spk.auto')], [2, t('spk.n', { n: 2 })], [3, t('spk.n', { n: 3 })], [4, t('spk.n', { n: 4 })], [5, t('spk.n', { n: 5 })], [6, t('spk.n', { n: 6 })]].map(([v, l]) => `<button data-sp="${v}" class="${(o.speakers || 0) === v ? 'on' : ''}">${esc(l)}</button>`).join('')}</div><span class="faint" style="font-weight:400">${esc(t('opt.speakers.d'))}</span></div></div>`;
  $$('[data-src]', box).forEach((b) => { b.onclick = () => { o.source = b.dataset.src; renderMore(); }; });
  $('#trBtn').onclick = (e) => pickLanguage(e.currentTarget, { value: o.translate_to, allowNone: true, onPick: (c) => { o.translate_to = c; rememberLanguage(c); renderMore(); } });
  $('#rlBtn').onclick = (e) => pickLanguage(e.currentTarget, { value: o.reply_language, autoLabel: t('lang.same'), allowAuto: true, autoValue: '', onPick: (c) => { o.reply_language = c; renderMore(); } });
  $('#kaSw').onchange = (e) => { o.keep_audio = e.target.checked; };
  $('#ccSw').onchange = (e) => { o.clean_audio = e.target.checked; };
  $$('[data-sp]', box).forEach((b) => { b.onclick = () => { o.speakers = +b.dataset.sp; renderMore(); }; });
}
function renderHomeBanners() {
  const box = $('#homeBanners'); if (!box) return;
  const u = S.update || {};
  if (u.locked) box.innerHTML = `<div class="banner bad">${ic('lock')}<div class="grow"><b>${esc(t('home.locked.t'))}</b><div class="muted">${esc(t('home.locked.d'))}</div></div><button class="btn sm primary" id="lockUpd">${esc(t('upd.now'))}</button></div>`;
  else if (u.required && u.days_left != null) box.innerHTML = `<div class="banner warn">${ic('clock')}<div class="grow"><b>${esc(t('home.grace.t', { n: u.days_left }))}</b></div><button class="btn sm primary" id="lockUpd">${esc(t('upd.now'))}</button></div>`;
  else box.innerHTML = '';
  const b = $('#lockUpd'); if (b) b.onclick = () => showUpdateDialog(true);
}

/* ----- start ----- */
async function startFromHome() {
  const inp = $('#linkIn');
  const typed = extractUrls(inp.value);
  if (inp.value.trim() && !typed.length) { toast(t('home.badlink'), { kind: 'bad' }); inp.focus(); return; }
  const links = Array.from(new Set([...H.draft.links, ...typed]));
  const files = [...H.draft.files];
  if (!links.length && !files.length) { toast(t('home.nothing'), { kind: 'info' }); inp.focus(); return; }
  const o = homeOpts();
  const options = { lang: o.lang, quality: o.quality, source: o.source, extras: o.extras, translate_to: o.translate_to, keep_audio: o.keep_audio, reply_language: o.reply_language, speakers: o.speakers || 0, clean_audio: !!o.clean_audio };
  let items = links.map((u) => ({ url: u }));
  if (links.length === 1 && /[?&]list=|\/playlist\b/.test(links[0])) {
    const r = await withBusy(t('home.checking'), () => api.inspect_link(links[0]));
    if (r.ok && r.kind === 'playlist' && r.items.length > 1) {
      const pick = await playlistDialog(r, /[?&]v=|youtu\.be\//.test(links[0]) ? links[0] : null);
      if (!pick) return;
      items = pick;
    }
  }
  let n = 0;
  if (items.length) {
    const r = await api.enqueue_links(items, options);
    if (!r.ok) { if (r.error.code === 'update_required') showUpdateDialog(true); else toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' }); if (!files.length) return; } else n += r.ids.length;
  }
  if (files.length) { const r = await api.enqueue_paths(files, options); if (r.ok) n += r.ids.length; }
  if (!n) return;
  H.draft = { links: [], files: [] }; inp.value = ''; renderDrafts();
  const sv = { quality: o.quality, default_language: o.lang, source: o.source, extras: o.extras, translate_to: o.translate_to, keep_audio: o.keep_audio, reply_language: o.reply_language };
  S.settings = { ...S.settings, ...sv }; api.settings_set(sv);
  toast(t('home.added', { n }), { kind: 'ok' });
  pollNow();
}
async function withBusy(label, fn) {
  const b = $('#goBtn'), old = b.innerHTML; b.disabled = true; b.innerHTML = `${ic('refresh', 'spin')}<span>${esc(label)}</span>`;
  try { return await fn(); } finally { b.disabled = false; b.innerHTML = old; }
}
function playlistDialog(info, singleUrl) {
  return new Promise((resolve) => {
    let done = false; const sel = new Set(info.items.map((_, i) => i));
    const body = document.createElement('div');
    const draw = () => {
      body.innerHTML = `${singleUrl ? `<div class="banner info">${ic('info')}<div class="grow">${esc(t('pl.single.q'))}</div><button class="btn sm" id="plOne">${esc(t('pl.single.a'))}</button></div>` : ''}
        <div class="row" style="display:flex;gap:10px;align-items:center;margin-bottom:10px"><b class="grow">${esc(info.title)}</b><button class="btn sm" id="plAll">${esc(t('pl.all'))}</button><button class="btn sm ghost" id="plNone">${esc(t('pl.none'))}</button></div>
        <div style="max-height:340px;overflow:auto;border:1px solid var(--line);border-radius:12px">${info.items.map((it, i) => `<label style="display:flex;gap:11px;align-items:center;padding:9px 12px;border-bottom:1px solid var(--line)"><span class="switch" style="transform:scale(.8)"><input type="checkbox" data-pi="${i}" ${sel.has(i) ? 'checked' : ''}><i></i></span><span class="grow ellipsis">${esc(it.title)}</span><span class="faint">${it.duration ? fmtDur(it.duration) : ''}</span></label>`).join('')}</div>`;
      $$('[data-pi]', body).forEach((c) => { c.onchange = () => { c.checked ? sel.add(+c.dataset.pi) : sel.delete(+c.dataset.pi); upd(); }; });
      $('#plAll', body).onclick = () => { info.items.forEach((_, i) => sel.add(i)); draw(); upd(); };
      $('#plNone', body).onclick = () => { sel.clear(); draw(); upd(); };
      const one = $('#plOne', body); if (one) one.onclick = () => { done = true; resolve([{ url: singleUrl }]); m.close(); };
    };
    const upd = () => { const b = $('#plGo', m.el); if (b) { b.lastChild.textContent = t('pl.add', { n: sel.size }); b.disabled = !sel.size; } };
    const m = openModal({ title: t('pl.title', { n: info.items.length }), body, wide: true, onClose: () => { if (!done) resolve(null); },
      foot: [{ label: t('common.cancel'), kind: 'ghost' }, { id: 'plGo', label: t('pl.add', { n: sel.size }), icon: 'plus', kind: 'primary', onClick: () => { done = true; resolve(info.items.filter((_, i) => sel.has(i))); } }] });
    draw();
  });
}

/* ----- queue ----- */
function phaseText(j) {
  const k = 'phase.' + j.phase;
  return tOr(k, j.message || '', { detail: j.detail || '' });
}
function jobCard(j) {
  const running = j.state === 'running', queued = j.state === 'queued', done = j.state === 'done', err = j.state === 'error', canc = j.state === 'cancelled';
  const thumb = j.thumb_url ? `style="background-image:url('${esc(j.thumb_url)}')"` : '';
  const steps = (j.steps || []).map((s) => `<div class="step ${s.state}" style="--p:${s.pct}%"><i></i><span>${esc(t('step.' + s.id))}</span></div>`).join('');
  const indet = running && j.pct < 2;
  const sub = [`<span>${ic(platformIcon(j.platform))} ${esc(t('plat.' + j.platform))}</span>`, j.duration ? `<span>${fmtDur(j.duration)}</span>` : '', j.engine && running ? `<span>${esc(j.engine)}</span>` : '', j.device === 'cuda' && running ? `<span>${ic('bolt')} ${esc(t('job.gpu'))}</span>` : ''].filter(Boolean).join('');
  let right = '';
  if (running || queued) right = `<button class="btn sm ghost" data-jact="cancel" data-job="${esc(j.id)}">${esc(t('common.cancel'))}</button>`;
  if (j.ready && j.item_id && !err) right = `<button class="btn sm primary" data-jact="open" data-item="${esc(j.item_id)}">${ic('right', 'flip')}${esc(t('job.open'))}</button>` + right;
  if (err || canc) right = `<button class="btn sm primary" data-jact="retry" data-job="${esc(j.id)}">${ic('refresh')}${esc(t('err.retry'))}</button><button class="btn sm icon ghost" data-jact="remove" data-job="${esc(j.id)}" aria-label="${esc(t('common.remove'))}">${ic('x')}</button>`;
  if (done) right += `<button class="btn sm icon ghost" data-jact="remove" data-job="${esc(j.id)}" aria-label="${esc(t('common.remove'))}">${ic('x')}</button>`;
  const status = queued ? t('phase.queued') : running ? phaseText(j) : done ? t('phase.done') : canc ? t('phase.cancelled') : '';
  const warn = done ? (j.warnings || []).map((w) => `<div class="warnbox">${ic('alert')}<span class="grow">${esc(tOr('err.' + w.code + '.title', w.title))}${w.task ? ' · ' + esc(t('ex.' + w.task, {})) : ''}</span>${(w.actions || []).includes('settings:ai') ? `<button class="btn sm" data-eact="settings:ai">${esc(t('err.open.ai'))}</button>` : ''}</div>`).join('') : '';
  return `<div class="job ${j.state}" data-jid="${esc(j.id)}">
    <div class="job-top"><div class="jthumb" ${thumb}>${j.thumb_url ? '' : ic(platformIcon(j.platform))}</div>
      <div class="grow"><div class="job-title ellipsis">${esc(j.title)}</div><div class="job-sub">${sub}</div></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end">${right}</div></div>
    ${(running || queued) ? `<div class="steps">${steps}</div><div class="progress ${running ? 'live' : ''} ${indet ? 'indet' : ''}"><i style="width:${j.pct}%"></i></div>
      <div class="job-msg"><span>${esc(status)}</span><span>${j.eta ? esc(t('job.eta', { time: fmtDur(j.eta) })) : ''} ${running ? j.pct + '%' : ''}</span></div>
      ${running && j.preview ? `<div class="livetxt" dir="auto"><b>${ic('mic')}${esc(t('job.live'))}</b><span>${esc(j.preview)}</span></div>` : ''}` : ''}
    ${done ? `<div class="job-msg"><span style="color:var(--ok)">${ic('check')} ${esc(status)}</span></div>` : ''}
    ${err && j.error ? errorBox(j.error, j.id) : ''}${warn}</div>`;
}
function renderQueue(force) {
  const box = $('#queueWrap'); if (!box) return;
  const jobs = S.jobs || [];
  const sig = JSON.stringify(jobs) + S.lang;
  if (!force && sig === H.sig) return;
  H.sig = sig;
  if (!jobs.length) { box.innerHTML = ''; renderHow(); return; }
  const finished = jobs.filter((j) => ['done', 'error', 'cancelled'].includes(j.state)).length;
  box.innerHTML = `<div class="section-title">${esc(t('queue.title'))}<span class="count">${jobs.length}</span><span class="grow"></span>${finished ? `<button class="btn sm ghost" id="clearFin">${esc(t('queue.clear'))}</button>` : ''}</div><div class="jobs">${jobs.slice().reverse().map(jobCard).join('')}</div>`;
  const cf = $('#clearFin'); if (cf) cf.onclick = async () => { await api.jobs_clear_finished(); pollNow(); };
  $$('[data-jact]', box).forEach((b) => { b.onclick = async () => {
    const a = b.dataset.jact;
    if (a === 'cancel') await api.job_cancel(b.dataset.job);
    else if (a === 'remove') await api.job_remove(b.dataset.job);
    else if (a === 'retry') { const r = await api.job_retry(b.dataset.job); if (!r.ok && r.error.code === 'update_required') showUpdateDialog(true); }
    else if (a === 'open') go('#/item/' + encodeURIComponent(b.dataset.item));
    pollNow();
  }; });
  renderHow();
}
async function refreshRecent() {
  try { const items = await api.library_list('', 'newest'); H.recent = items.slice(0, 6); H.libCount = items.length; S.libCount = items.length; } catch (e) { /* ignore */ }
  renderRecent(); renderHow();
}
function renderRecent() {
  const box = $('#recentWrap'); if (!box) return;
  if (!H.recent.length) { box.innerHTML = ''; return; }
  box.innerHTML = `<div class="section-title">${esc(t('home.recent'))}<span class="grow"></span><a href="#/library" class="btn sm ghost">${esc(t('home.all'))}${ic('right', 'flip')}</a></div><div class="recent-grid">${H.recent.map((it) => libCard(it, false)).join('')}</div>`;
  bindLibCards(box);
}
function renderHow() {
  const box = $('#howWrap'); if (!box) return;
  const empty = !(S.jobs || []).length && !H.recent.length;
  if (!empty) { box.innerHTML = ''; return; }
  box.innerHTML = `<div class="how">${[1, 2, 3].map((n) => `<div class="card"><div class="num">${n}</div><h3>${esc(t('how.' + n + '.t'))}</h3><p>${esc(t('how.' + n + '.d'))}</p></div>`).join('')}</div>
    <div class="trust">${['private', 'offline', 'noaccount', 'free'].map((k) => `<span>${ic('shield')}${esc(t('trust.' + k))}</span>`).join('')}</div>`;
}

/* ----- drag and drop (whole window) ----- */
(function dragDrop() {
  let depth = 0;
  const isFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).some((x) => x === 'Files' || x === 'text/uri-list' || x === 'text/plain');
  const show = () => { $('#drop').innerHTML = `<div class="dropzone"><div>${ic('upload', 'big')}<h2>${esc(t('drop.title'))}</h2><p class="muted">${esc(t('drop.sub'))}</p></div></div>`; };
  const hide = () => { depth = 0; $('#drop').innerHTML = ''; };
  window.addEventListener('dragenter', (e) => { if (!isFiles(e)) return; e.preventDefault(); if (++depth === 1) show(); });
  window.addEventListener('dragover', (e) => { if (isFiles(e)) e.preventDefault(); });
  window.addEventListener('dragleave', (e) => { if (!isFiles(e)) return; if (--depth <= 0) hide(); });
  window.addEventListener('drop', (e) => {
    if (!isFiles(e)) return; e.preventDefault(); hide();
    const files = Array.from(e.dataTransfer.files || []);
    if (files.length) { if (S.demo) addFiles(files.map((f) => f.name)); return; } // real app: Python receives full paths
    const urls = extractUrls(e.dataTransfer.getData('text/uri-list') + ' ' + e.dataTransfer.getData('text/plain'));
    if (urls.length) { if (S.view !== 'home') go('#/home'); addLinks(urls); }
  });
})();
