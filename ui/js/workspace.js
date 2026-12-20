'use strict';
/* Workspace: transcript editor, audio player, and the assistant panel (summary, chapters, translate, create, ask). */

const W = {
  id: null, item: null, segs: [], speakers: {}, view: '', // view '' = original, else translation code
  dirty: false, saving: false, saveTimer: null, undo: [], redo: [], snapTimer: null,
  tab: 'summary', pane: 't', follow: true, showSpk: false, activeIdx: -1,
  find: { open: false, q: '', r: '', cs: false, matches: [], cur: -1 }, busy: {}, kind: 'caption', chat: [], chatBusy: false,
  dur: 0,
};
const audio = () => $('#audio');
const TABS = [['summary', 'list'], ['simple', 'wand'], ['points', 'bolt'], ['chapters', 'clock'], ['translate', 'globe'], ['listen', 'headphones'], ['create', 'sparkles'], ['ask', 'chat']];
const KINDS = [['caption', 'megaphone'], ['thread', 'thread'], ['blog', 'book'], ['notes', 'doc'], ['quiz', 'quiz'], ['script', 'clapper']];

/* ----- data helpers ----- */
const clone = (x) => JSON.parse(JSON.stringify(x));
const viewSegs = () => (W.view && W.item.ai.translations[W.view]) ? W.item.ai.translations[W.view] : W.segs;
const readOnly = () => !!W.view;
const spkName = (k) => W.speakers[k] || k;

Views.item = {
  async show(id) {
    if (W.id && W.id !== id) await flushSave();
    const root = $('#view-item');
    if (W.id !== id || !W.item) {
      root.innerHTML = `<div class="page"><div class="skel" style="height:200px"></div></div>`;
      const it = await api.library_get(id);
      if (!it) { root.innerHTML = `<div class="page"><div class="empty">${mascot()}<h3>${esc(t('ws.missing'))}</h3><a class="btn primary" href="#/library">${esc(t('ws.back'))}</a></div></div>`; W.id = null; return; }
      Object.assign(W, { id, item: it, segs: it.segments.map((s) => ({ ...s })), speakers: { ...(it.speakers || {}) }, view: '', dirty: false, undo: [], redo: [],
        tab: 'summary', pane: 't', activeIdx: -1, find: { open: false, q: '', r: '', cs: false, matches: [], cur: -1 }, chat: it.ai.chat || [], busy: {}, dur: it.duration || 0 });
      W.showSpk = W.segs.some((s) => s.speaker);
      setupAudio();
    }
    build();
  },
  leave() { flushSave(); const a = audio(); if (a && !a.paused) a.pause(); },
};
window.addEventListener('beforeunload', () => { flushSave(); });

function build() {
  const it = W.item, root = $('#view-item');
  const src = it.url ? `<a href="#" id="wsSrc" class="badge">${ic(platformIcon(it.platform))}${esc(t('plat.' + it.platform))}</a>` : `<span class="badge">${ic('file')}${esc(t('plat.file'))}</span>`;
  root.innerHTML = `<div class="ws" data-pane="${W.pane}">
    <div class="ws-head">
      <button class="btn icon ghost" id="wsBack" aria-label="${esc(t('ws.back'))}" title="${esc(t('ws.back'))}">${ic('left', 'flip')}</button>
      <div class="grow" style="min-width:0"><div class="ws-title"><span id="wsTitle" contenteditable="plaintext-only" spellcheck="false" role="textbox" aria-label="${esc(t('lib.rename'))}">${esc(it.title)}</span></div>
        <div class="ws-meta">${src}${it.uploader ? `<span class="badge">${esc(it.uploader)}</span>` : ''}${it.duration ? `<span class="badge">${ic('clock')}${fmtDur(it.duration)}</span>` : ''}${it.language ? `<span class="badge">${ic('globe')}${esc(langName(it.language))}</span>` : ''}${methodLabel(it.method) ? `<span class="badge ok">${esc(methodLabel(it.method))}</span>` : ''}<span class="badge" id="wsWords"></span></div></div>
      <div class="ws-actions"><button class="btn" id="wsCopy">${ic('copy')}${esc(t('common.copy'))}${ic('down')}</button><button class="btn primary" id="wsExport">${ic('download')}${esc(t('ws.export'))}${ic('down')}</button><button class="btn icon" id="wsMore" aria-label="${esc(t('lib.more'))}">${ic('more')}</button></div>
    </div>
    <div class="ws-switch"><div class="seg" role="tablist"><button data-p="t" class="${W.pane === 't' ? 'on' : ''}">${esc(t('ws.pane.t'))}</button><button data-p="a" class="${W.pane === 'a' ? 'on' : ''}">${esc(t('ws.pane.a'))}</button></div></div>
    <div class="ws-body">
      <section class="tpane" aria-label="${esc(t('ws.pane.t'))}"><div class="ttool" id="wsTool"></div><div id="wsFind"></div><div class="rows" id="wsRows" tabindex="-1"></div></section>
      <aside class="rpane" aria-label="${esc(t('ws.pane.a'))}"><div class="tabs" id="wsTabs" role="tablist"></div><div class="panel" id="wsPanel"></div></aside>
    </div>
    <div class="player" id="wsPlayer"></div></div>`;
  $('#wsBack').onclick = () => go('#/library');
  $('#wsSrc') && ($('#wsSrc').onclick = (e) => { e.preventDefault(); api.open_url(it.url); });
  $$('.ws-switch [data-p]').forEach((b) => { b.onclick = () => { W.pane = b.dataset.p; $('.ws').dataset.pane = W.pane; $$('.ws-switch [data-p]').forEach((x) => x.classList.toggle('on', x === b)); }; });
  const ti = $('#wsTitle');
  ti.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); ti.blur(); } };
  ti.onblur = async () => { const v = ti.textContent.trim(); if (v && v !== it.title) { await api.library_rename(it.id, v); it.title = v; toast(t('toast.renamed'), { kind: 'ok' }); } else ti.textContent = it.title; };
  $('#wsCopy').onclick = (e) => copyMenu(e.currentTarget);
  $('#wsExport').onclick = (e) => exportMenu(e.currentTarget);
  $('#wsMore').onclick = (e) => showMenu(e.currentTarget, [
    { label: t(it.starred ? 'lib.unstar' : 'lib.star'), icon: 'star', onClick: async () => { it.starred = !it.starred; await api.library_star(it.id, it.starred); toast(t(it.starred ? 'lib.starred.on' : 'lib.starred.off'), { kind: 'ok' }); } },
    ...(readOnly() ? [] : [{ label: t('ws.fillers'), icon: 'wand', onClick: removeFillers }]),
    { label: t('lib.reveal'), icon: 'folder', onClick: () => api.reveal(it.id) },
    ...(it.url ? [{ label: t('ws.opensrc'), icon: 'external', onClick: () => api.open_url(it.url) }] : []),
    { hr: true }, { label: t('lib.delete'), icon: 'trash', onClick: () => deleteItem(it.id, it.title) }]);
  renderTool(); renderFind(); renderRows(); renderTabs(); renderPanel(); renderPlayer(); updateWords();
}
function updateWords() {
  const n = viewSegs().reduce((a, s) => a + (s.text.trim() ? s.text.trim().split(/\s+/).length : 0), 0);
  const el = $('#wsWords'); if (el) el.textContent = t('lib.words', { n: n.toLocaleString(S.lang) });
}

/* ----- copy / export ----- */
function copyMenu(anchor) {
  const lang = W.view;
  showMenu(anchor, [
    { label: t('ws.copy.plain'), icon: 'text', onClick: async () => { await flushSave(); copyText(await api.text_for_copy(W.id, { lang, timestamps: false, speakers: true })); } },
    { label: t('ws.copy.ts'), icon: 'clock', onClick: async () => { await flushSave(); copyText(await api.text_for_copy(W.id, { lang, timestamps: true, speakers: true })); } },
    ...(W.item.ai.summary ? [{ label: t('ws.copy.summary'), icon: 'list', onClick: () => copyText(W.item.ai.summary) }] : []),
  ]);
}
function exportMenu(anchor) {
  const lang = W.view;
  const f = (fmt, label, sub, extra) => ({ label, sub, icon: fmt === 'docx' ? 'doc' : 'file', onClick: async () => {
    await flushSave();
    const r = await api.export_file(W.id, fmt, { lang, timestamps: S.settings.show_timestamps !== false, speakers: true, hide: !!W.hide, ...(extra || {}) });
    if (r.ok) toast(t('ws.exported', { name: r.path.split(/[\\/]/).pop() }), { kind: 'ok', action: { label: t('ws.show'), fn: () => (r.saved_as ? api.reveal_path(r.path) : api.reveal(W.id)) } });
    else toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' });
  } });
  const trs = Object.keys((W.item.ai && W.item.ai.translations) || {}).filter((c) => c !== lang);
  const bi = trs.length
    ? trs.slice(0, 4).flatMap((c) => ['srt', 'vtt'].map((fmt) => f(fmt, t('exp.bi', { fmt: fmt.toUpperCase(), lang: langName(c) }), '+', { bilingual: c })))
    : [{ label: t('exp.bi.none'), icon: 'globe', onClick: () => toast(t('exp.bi.hint'), { kind: 'info' }) }];
  showMenu(anchor, [f('txt', t('fmt.txt'), '.txt'), f('docx', t('fmt.docx'), '.docx'), f('md', t('fmt.md'), '.md'), { hr: true },
    f('html', t('fmt.html'), '.html'), f('csv', t('fmt.csv'), '.csv'), { hr: true },
    f('srt', t('fmt.srt'), '.srt'), f('vtt', t('fmt.vtt'), '.vtt'), f('json', t('fmt.json'), '.json'),
    { hr: true }, { header: t('exp.more') }, ...bi,
    { label: t('exp.hide'), icon: 'shield', on: !!W.hide, onClick: () => { W.hide = !W.hide; toast(t(W.hide ? 'exp.hide.on' : 'exp.hide.off'), { kind: 'info' }); exportMenu(anchor); } },
    { hr: true }, { header: t('exp.edit') },
    { label: t('exp.cleanup'), icon: 'headphones', onClick: () => runCleanup({ silence: true, fillers: true }, false) },
    ...(sourceIsVideo() ? [{ label: t('exp.cleanup.video'), icon: 'file', onClick: () => runCleanup({ silence: true, fillers: true }, true) }] : []),
    { label: t('exp.burn'), icon: 'file', onClick: () => runBurn() },
    { hr: true }, { label: t('ws.audio.save'), icon: 'headphones', onClick: () => { if (W.item.has_audio) { api.reveal(W.id); toast(t('ws.audio.where'), { kind: 'info' }); } else toast(t('ws.audio.none'), { kind: 'info' }); } }]);
}

/* ----- clean up / cut the recording, captions on video ----- */
function sourceIsVideo() { const src = String((W.item && W.item.meta && W.item.meta.source) || ''); return /\.(mp4|mkv|mov|webm|avi|m4v|wmv|flv|mpg|mpeg|ts)$/i.test(src); }
function segsForApi() { return (W.segs || []).map((s) => ({ start: s.start, end: s.end, text: s.text, w: s.w || undefined })); }
async function runCleanup(opts, video) {
  if (!video && !W.item.has_audio) { toast(t('ws.audio.none'), { kind: 'info' }); return; }
  await flushSave();
  toast(t('ws.cleanup.busy'), { kind: 'info' });
  const r = await api.cleanup_export(W.id, segsForApi(), { ...opts, video: !!video });
  if (r.ok) toast(t('ws.cleanup.done', { n: r.saved_seconds }), { kind: 'ok', action: { label: t('ws.show'), fn: () => api.reveal_path(r.path) } });
  else toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' });
}
async function runBurn() {
  await flushSave();
  let r = await api.burn_export(W.id, segsForApi(), '', {});
  if (r.need_video) {
    toast(t('ws.burn.need'), { kind: 'info' });
    const f = await api.pick_video_file(); if (!f) return;
    toast(t('ws.cleanup.busy'), { kind: 'info' });
    r = await api.burn_export(W.id, segsForApi(), f, {});
  }
  if (r.ok) toast(t('ws.burn.done'), { kind: 'ok', action: { label: t('ws.show'), fn: () => api.reveal_path(r.path) } });
  else toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' });
}

/* ----- audio clip from the selected lines (right-click) ----- */
function rowIndexOf(node) { const el = node && (node.nodeType === 1 ? node : node.parentElement); const r = el && el.closest ? el.closest('.srow') : null; return r ? +r.dataset.i : -1; }
function clipMenu(e) {
  const row = e.target.closest && e.target.closest('.srow'); if (!row || readOnly()) return;
  e.preventDefault();
  const sel = window.getSelection(); let a = +row.dataset.i, b = a;
  if (sel && !sel.isCollapsed) { const x = rowIndexOf(sel.anchorNode), y = rowIndexOf(sel.focusNode); if (x >= 0 && y >= 0) { a = Math.min(x, y); b = Math.max(x, y); } }
  const segs = viewSegs(); if (!segs[a] || !segs[b]) return;
  const anchor = document.createElement('span'); anchor.style.cssText = `position:fixed;left:${e.clientX}px;top:${e.clientY}px;width:1px;height:1px`; document.body.appendChild(anchor);
  showMenu(anchor, [{ label: t('ws.cut.sel', { n: b - a + 1 }), icon: 'trash', onClick: () => runCleanup({ silence: false, fillers: false, remove: { start: segs[a].start, end: segs[b].end } }, false) },
    { label: t(a === b ? 'ws.clip.line' : 'ws.clip.sel', { n: b - a + 1 }), icon: 'headphones', onClick: async () => {
    if (!W.item.has_audio) { toast(t('ws.audio.none'), { kind: 'info' }); return; }
    await flushSave();
    const r = await api.clip_export(W.id, segs[a].start, segs[b].end);
    if (r.ok) toast(t('ws.clip.done'), { kind: 'ok', action: { label: t('ws.show'), fn: () => api.reveal_path(r.path) } });
    else toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' });
  } }]);
  setTimeout(() => anchor.remove(), 0);
}

/* ----- save / undo ----- */
function setState(kind) {
  const el = $('#wsState'); if (!el) return;
  el.className = 'state ' + kind; el.innerHTML = kind === 'saved' ? `${ic('check')}${esc(t('ws.saved'))}` : kind === 'dirty' ? `${esc(t('ws.unsaved'))}` : kind === 'saving' ? `${ic('refresh', 'spin')}${esc(t('ws.saving'))}` : '';
}
function markDirty() {
  if (readOnly()) return;
  W.dirty = true; setState('dirty');
  clearTimeout(W.saveTimer); W.saveTimer = setTimeout(flushSave, 1200);
}
async function flushSave() {
  clearTimeout(W.saveTimer);
  if (!W.dirty || !W.id || W.saving) return;
  W.saving = true; setState('saving');
  try {
    const segs = W.segs.map((s) => ({ start: s.start, end: s.end, text: s.text.replace(/\s+/g, ' ').trim(), speaker: s.speaker || null, w: s.w || undefined }));
    await api.save_segments(W.id, segs, W.speakers); W.dirty = false; setState('saved');
  } catch (e) { setState('dirty'); toast(t('ws.savefail'), { kind: 'bad' }); }
  W.saving = false;
  if (W.dirty) W.saveTimer = setTimeout(flushSave, 400);
}
function snapshot() {
  if (readOnly()) return;
  const cur = JSON.stringify({ s: W.segs, k: W.speakers });
  if (W.undo.length && W.undo[W.undo.length - 1] === cur) return;
  W.undo.push(cur); let tot = W.undo.reduce((n, x) => n + x.length, 0); while (W.undo.length > 80 || (tot > 3e7 && W.undo.length > 5)) { tot -= W.undo.shift().length; } W.redo = []; syncUndoBtns();
}
function snapSoon() { if (!W.snapTimer) { snapshot(); } clearTimeout(W.snapTimer); W.snapTimer = setTimeout(() => { W.snapTimer = null; }, 900); }
function applySnap(str) { const o = JSON.parse(str); W.segs = o.s; W.speakers = o.k; renderRows(); markDirty(); updateWords(); renderFind(); syncUndoBtns(); }
function doUndo() {
  if (!W.undo.length) return;
  const cur = JSON.stringify({ s: W.segs, k: W.speakers });
  let prev = W.undo.pop(); if (prev === cur && W.undo.length) prev = W.undo.pop();
  W.redo.push(cur); applySnap(prev);
}
function doRedo() { if (!W.redo.length) return; W.undo.push(JSON.stringify({ s: W.segs, k: W.speakers })); applySnap(W.redo.pop()); }
function syncUndoBtns() { const u = $('#wsUndo'), r = $('#wsRedo'); if (u) u.disabled = !W.undo.length; if (r) r.disabled = !W.redo.length; }

/* ----- toolbar ----- */
function renderTool() {
  const bar = $('#wsTool'); if (!bar) return;
  const tr = Object.keys(W.item.ai.translations || {});
  bar.innerHTML = `
    <button class="btn sm icon" id="wsUndo" aria-label="${esc(t('ws.undo'))}" title="${esc(t('ws.undo'))} (Ctrl+Z)">${ic('undo', 'flip')}</button>
    <button class="btn sm icon" id="wsRedo" aria-label="${esc(t('ws.redo'))}" title="${esc(t('ws.redo'))} (Ctrl+Y)">${ic('redo', 'flip')}</button><span class="sep"></span>
    <button class="btn sm ${W.find.open ? 'primary' : ''}" id="wsFindBtn" title="Ctrl+F">${ic('search')}${esc(t('ws.find'))}</button>
    <button class="btn sm ${W.showSpk ? 'primary' : ''}" id="wsSpk">${ic('users')}${esc(t('ws.speakers'))}${ic('down')}</button>
    <button class="btn sm" id="wsReview" style="display:none" title="${esc(t('ws.review.d'))} (F8)">${ic('alert')}<span id="wsReviewN"></span></button>
    <button class="btn sm" id="wsClean" ${readOnly() ? 'disabled' : ''} title="${esc(t('ws.clean.d'))}">${ic('wand')}${esc(t('ws.clean'))}</button>
    ${tr.length ? `<button class="btn sm" id="wsLang">${ic('globe')}${esc(W.view ? langName(W.view) : t('ws.original'))}${ic('down')}</button>` : ''}
    <span class="sep"></span>
    <button class="btn sm icon" id="wsFsDn" aria-label="${esc(t('ws.smaller'))}" title="${esc(t('ws.smaller'))}">A<small style="font-size:11px">−</small></button>
    <button class="btn sm icon" id="wsFsUp" aria-label="${esc(t('ws.larger'))}" title="${esc(t('ws.larger'))}">A<small style="font-size:11px">+</small></button>
    <button class="btn sm icon ${S.settings.show_timestamps !== false ? 'primary' : ''}" id="wsTs" aria-label="${esc(t('ws.ts'))}" title="${esc(t('ws.ts'))}">${ic('clock')}</button>
    <button class="btn sm icon ${W.follow ? 'primary' : ''}" id="wsFollow" aria-label="${esc(t('ws.follow'))}" title="${esc(t('ws.follow'))}">${ic('eye')}</button>
    <span class="state" id="wsState"></span>`;
  setState(W.dirty ? 'dirty' : 'saved'); syncUndoBtns();
  $('#wsReview').onclick = () => reviewNext(1);
  paintUnsure();
  $('#wsUndo').onclick = doUndo; $('#wsRedo').onclick = doRedo;
  $('#wsFindBtn').onclick = () => toggleFind();
  $('#wsSpk').onclick = (e) => showMenu(e.currentTarget, [
    { label: t('ws.spk.show'), icon: 'users', on: W.showSpk, onClick: () => { W.showSpk = !W.showSpk; renderTool(); renderRows(); } },
    { label: t('ws.detect'), sub: t('ws.detect.d'), icon: 'sparkles', onClick: detectSpeakersDialog },
    { label: t('ws.spk.rename'), icon: 'edit', onClick: renameSpeakers }]);
  $('#wsClean').onclick = cleanUp;
  const lb = $('#wsLang'); if (lb) lb.onclick = (e) => showMenu(e.currentTarget, [{ label: t('ws.original'), on: !W.view, onClick: () => setView('') }, ...tr.map((c) => ({ label: langName(c), sub: nativeName(c), on: W.view === c, onClick: () => setView(c) }))]);
  $("#wsFsDn").onclick = () => fontSize(-1); $("#wsFsUp").onclick = () => fontSize(1);
  $('#wsTs').onclick = () => { saveSettings({ show_timestamps: S.settings.show_timestamps === false }); renderTool(); renderRows(); };
  $('#wsFollow').onclick = () => { W.follow = !W.follow; renderTool(); };
}
function setView(code) { flushSave(); W.view = code; W.find.matches = []; renderTool(); renderRows(); renderFind(); updateWords(); }
function fontSize(d) { const n = Math.max(12, Math.min(24, (S.settings.font_size || 15) + d)); saveSettings({ font_size: n }); }
async function removeFillers() {
  const r = await api.tidy_fillers(W.segs, W.item.language || '');
  if (!r.ok) { toast(t('ws.fillers.fail'), { kind: 'bad' }); return; }
  if (!r.removed) { toast(t('ws.fillers.none'), { kind: 'info' }); return; }
  snapshot(); W.segs = r.segments.map((s) => ({ ...s })); renderRows(); markDirty(); updateWords(); renderFind();
  toast(t('ws.fillers.done', { n: r.removed }), { kind: 'ok', action: { label: t('ws.undo'), fn: doUndo } });
}
async function cleanUp() {
  if (W.busy.clean) return;
  if (!(await confirmBox(t('ws.clean'), t('ws.clean.confirm'), t('ws.clean.go')))) return;
  W.busy.clean = true; const b = $('#wsClean'); b.innerHTML = `${ic('refresh', 'spin')}${esc(t('ws.working'))}`;
  const r = await api.ai_run(W.id, 'cleanup', { lang_name: langName(W.item.language) });
  W.busy.clean = false; renderTool();
  if (r.ok) { snapshot(); W.segs = r.segments.map((s) => ({ ...s })); renderRows(); markDirty(); updateWords(); toast(t('ws.clean.done'), { kind: 'ok', action: { label: t('ws.undo'), fn: doUndo } }); }
  else showAiError(r.error);
}
function showAiError(err) {
  openModal({ title: tOr('err.' + err.code + '.title', err.title), body: errorBox(err).replace(/<h4>.*?<\/h4>/, ''), foot: [{ label: t('common.close'), kind: 'primary' }] });
}

/* ----- rows ----- */
function renderRows() {
  const box = $('#wsRows'); if (!box) return;
  const segs = viewSegs(), ro = readOnly(), showTs = S.settings.show_timestamps !== false;
  const useSpk = W.showSpk && !ro;
  setTimeout(paintUnsure, 0);
  box.innerHTML = segs.map((s, i) => `<div class="srow ${useSpk ? 'has-spk' : ''} ${ro ? 'ro' : ''}" data-i="${i}">
    ${showTs ? `<button class="ts" tabindex="-1" data-t="${s.start}" aria-label="${esc(t('ws.jump'))} ${fmtDur(s.start)}">${fmtDur(s.start)}</button>` : '<span></span>'}
    ${useSpk ? `<button class="spk" data-spk="${i}" title="${esc(t('ws.spk.set'))}">${esc(s.speaker ? spkName(s.speaker) : '—')}</button>` : ''}
    <div class="txt" ${ro ? '' : 'contenteditable="plaintext-only"'} spellcheck="false" dir="auto" data-i="${i}" ${(!ro && wordsOf(s)) ? `title="${esc(t('ws.wordtip'))}"` : ''} role="textbox" aria-label="${esc(t('ws.line', { n: i + 1 }))}">${esc(s.text)}</div></div>`).join('') || `<div class="empty"><h3>${esc(t('ws.noText'))}</h3></div>`;
  $$('.ts', box).forEach((b) => { b.onclick = () => seek(+b.dataset.t, true); });
  $$('.spk', box).forEach((b) => { b.onclick = () => speakerMenu(b, +b.dataset.spk); });
  if (!ro) $$('.txt', box).forEach(bindRow);
  box.oncontextmenu = clipMenu;
  W.activeIdx = -1; highlightActive(); paintFind();
}
function bindRow(el) {
  const i = +el.dataset.i;
  el.addEventListener('input', () => { snapSoon(); W.segs[+el.dataset.i].text = el.textContent; markDirty(); updateWords(); clearTimeout(W._us); W._us = setTimeout(paintUnsure, 350); if (W.find.open && W.find.q) { computeFind(false); paintFind(); } });
  el.addEventListener('keydown', (e) => {
    const idx = +el.dataset.i;
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); splitRow(idx, caretOffset(el)); }
    else if (e.key === 'Backspace' && caretOffset(el) === 0 && window.getSelection().isCollapsed && idx > 0) { e.preventDefault(); mergeRow(idx); }
    else if (e.key === 'ArrowDown' && atEdge(el, false)) { const n = $(`.txt[data-i="${idx + 1}"]`); if (n) { e.preventDefault(); n.focus(); placeCaret(n, 0); } }
    else if (e.key === 'ArrowUp' && atEdge(el, true)) { const n = $(`.txt[data-i="${idx - 1}"]`); if (n) { e.preventDefault(); n.focus(); placeCaret(n, n.textContent.length); } }
  });
  el.addEventListener('paste', (e) => { e.preventDefault(); const tx = (e.clipboardData || window.clipboardData).getData('text').replace(/\s*\n\s*/g, ' '); document.execCommand('insertText', false, tx); });
}
function caretOffset(el) {
  const s = window.getSelection(); if (!s.rangeCount) return 0;
  const r = s.getRangeAt(0).cloneRange(); r.selectNodeContents(el); r.setEnd(s.getRangeAt(0).startContainer, s.getRangeAt(0).startOffset); return r.toString().length;
}
function placeCaret(el, off) {
  const n = el.firstChild; const r = document.createRange(); const s = window.getSelection();
  if (n) { r.setStart(n, Math.min(off, n.textContent.length)); } else r.setStart(el, 0);
  r.collapse(true); s.removeAllRanges(); s.addRange(r);
}
function atEdge(el, top) {
  const s = window.getSelection(); if (!s.rangeCount || !s.isCollapsed) return false;
  const rect = s.getRangeAt(0).getClientRects()[0]; if (!rect) return true;
  const b = el.getBoundingClientRect(), lh = parseFloat(getComputedStyle(el).lineHeight) || 24;
  return top ? rect.top - b.top < lh * 0.8 : b.bottom - rect.bottom < lh * 0.8;
}
function splitRow(i, off) {
  snapshot();
  const s = W.segs[i], text = s.text, a = text.slice(0, off).trimEnd(), b = text.slice(off).trimStart();
  if (!a || !b) { if (!b) { /* at end: add empty row below */ } }
  const ratio = text.length ? off / text.length : 0.5, mid = +(s.start + (s.end - s.start) * ratio).toFixed(2);
  const sp = splitWords(s, a, b);
  W.segs.splice(i, 1, { ...s, text: a, end: sp ? sp.a[sp.a.length - 1][1] : mid, w: sp ? sp.a : undefined }, { ...s, start: sp ? sp.b[0][0] : mid, text: b, w: sp ? sp.b : undefined });
  renderRows(); markDirty(); const n = $(`.txt[data-i="${i + 1}"]`); if (n) { n.focus(); placeCaret(n, 0); } updateWords();
}
function mergeRow(i) {
  snapshot();
  const p = W.segs[i - 1], c = W.segs[i], pl = p.text.length;
  W.segs.splice(i - 1, 2, { ...p, text: (p.text + ' ' + c.text).trim(), end: Math.max(p.end, c.end), w: (wordsOf(p) && wordsOf(c)) ? p.w.concat(c.w) : undefined });
  renderRows(); markDirty(); const n = $(`.txt[data-i="${i - 1}"]`); if (n) { n.focus(); placeCaret(n, pl + 1); } updateWords();
}
function speakerMenu(anchor, i) {
  const keys = Array.from(new Set(['S1', 'S2', ...Object.keys(W.speakers), ...W.segs.map((s) => s.speaker).filter(Boolean)]));
  const set = (k, from) => { snapshot(); for (let j = i; j < (from ? W.segs.length : i + 1); j++) W.segs[j].speaker = k; renderRows(); markDirty(); };
  const items = [
    ...keys.map((k) => ({ label: spkName(k), on: W.segs[i].speaker === k, onClick: () => set(k, false) })),
    { label: t('ws.spk.new'), icon: 'plus', onClick: async () => { const n = await promptBox(t('ws.spk.new'), ''); if (n && n.trim()) { const k = 'S' + (Object.keys(W.speakers).length + 3); snapshot(); W.speakers[k] = n.trim(); set(k, false); } } },
    { hr: true },
    { label: t('ws.spk.following'), icon: 'down', onClick: async () => { const k = W.segs[i].speaker || keys[0]; set(k, true); } },
    { label: t('ws.spk.rename'), icon: 'edit', onClick: renameSpeakers },
    { label: t('ws.spk.clear'), icon: 'x', onClick: () => { snapshot(); W.segs[i].speaker = null; renderRows(); markDirty(); } },
  ];
  showMenu(anchor, items);
}
async function detectSpeakersDialog() {
  if (readOnly()) { toast(t('ws.ro'), { kind: 'info' }); return; }
  if (!W.item.has_audio) { openModal({ title: t('err.speakers_audio.title'), body: errorBox({ code: 'speakers_audio' }).replace(/<h4>.*?<\/h4>/, ''), foot: [{ label: t('common.close'), kind: 'primary' }] }); return; }
  let n = 0;
  const st = await api.speakers_status();
  const body = document.createElement('div');
  const draw = () => {
    body.innerHTML = `<p class="muted" style="margin-top:0">${esc(t('ws.detect.note'))}</p><b>${esc(t('ws.detect.how'))}</b>
      <div class="seg" id="dsSeg" style="margin:10px 0 4px;flex-wrap:wrap">${[[0, t('spk.auto')], ...[2, 3, 4, 5, 6, 8].map((k) => [k, String(k)])].map(([v, l]) => `<button data-n="${v}" class="${n === v ? 'on' : ''}">${esc(l)}</button>`).join('')}</div>
      ${st.models ? '' : `<p class="faint">${ic('download')} ${esc(t('ws.detect.dl', { mb: st.mb }))}</p>`}<div id="dsErr"></div>`;
    $$('[data-n]', body).forEach((b) => { b.onclick = () => { n = +b.dataset.n; draw(); }; });
  };
  draw();
  openModal({ title: t('ws.detect.title'), body, foot: [{ label: t('common.cancel'), kind: 'ghost' }, { label: t('ws.detect.go'), icon: 'sparkles', kind: 'primary', keep: true, onClick: async (m, btn) => {
    await flushSave(); btn.disabled = true; btn.innerHTML = ic('refresh', 'spin') + esc(st.models ? t('ws.detect.busy') : t('ws.detect.dl', { mb: st.mb }));
    const r = await api.detect_speakers(W.id, n, '');
    if (!r.ok) { btn.disabled = false; btn.innerHTML = ic('sparkles') + esc(t('ws.detect.go')); $('#dsErr', body).innerHTML = errorBox(r.error); return true; }
    m.close();
    if (!r.count) { toast(t('ws.detect.nochange'), { kind: 'info' }); return false; }
    snapshot(); W.segs = r.segments.map((x) => ({ ...x })); W.speakers = { ...r.speakers }; W.showSpk = true;
    renderTool(); renderRows(); markDirty(); updateWords();
    toast(r.count === 1 ? t('ws.detect.one') : t('ws.detect.done', { n: r.count }), { kind: 'ok' });
    return false;
  } }] });
}
async function renameSpeakers() {
  const keys = Array.from(new Set([...Object.keys(W.speakers), ...W.segs.map((s) => s.speaker).filter(Boolean)]));
  if (!keys.length) { toast(t('ws.spk.none'), { kind: 'info' }); return; }
  const body = document.createElement('div');
  body.innerHTML = keys.map((k) => `<label class="fld" style="display:grid;gap:5px;margin-bottom:10px"><span class="faint">${esc(k)}</span><input class="input" data-k="${esc(k)}" value="${esc(spkName(k))}"></label>`).join('');
  openModal({ title: t('ws.spk.rename'), body, foot: [{ label: t('common.cancel'), kind: 'ghost' }, { label: t('common.save'), kind: 'primary', onClick: () => {
    snapshot(); $$('input', body).forEach((i) => { const v = i.value.trim(); if (v && v !== i.dataset.k) W.speakers[i.dataset.k] = v; else if (!v || v === i.dataset.k) delete W.speakers[i.dataset.k]; });
    renderRows(); markDirty(); } }] });
}

/* ----- find / replace ----- */
function toggleFind(force) {
  if (readOnly()) { /* find works on translation too (read only) */ }
  W.find.open = force !== undefined ? force : !W.find.open;
  renderFind(); const b = $('#wsFindBtn'); if (b) b.classList.toggle('primary', W.find.open);
  if (W.find.open) { const i = $('#fq'); if (i) { i.focus(); i.select(); } } else { W.find.matches = []; paintFind(); }
}
function renderFind() {
  const box = $('#wsFind'); if (!box) return;
  if (!W.find.open) { box.innerHTML = ''; return; }
  const ro = readOnly();
  box.innerHTML = `<div class="findbar" role="search">
    <input class="input" id="fq" placeholder="${esc(t('ws.find.ph'))}" value="${esc(W.find.q)}" aria-label="${esc(t('ws.find.ph'))}">
    ${ro ? '' : `<input class="input" id="fr" placeholder="${esc(t('ws.replace.ph'))}" value="${esc(W.find.r)}" aria-label="${esc(t('ws.replace.ph'))}">`}
    <span class="count" id="fcount"></span>
    <button class="btn sm icon" id="fprev" aria-label="${esc(t('ws.find.prev'))}">${ic('up')}</button><button class="btn sm icon" id="fnext" aria-label="${esc(t('ws.find.next'))}">${ic('down')}</button>
    <button class="btn sm ${W.find.cs ? 'primary' : ''}" id="fcs" title="${esc(t('ws.find.case'))}">Aa</button>
    ${ro ? '' : `<button class="btn sm" id="frep">${esc(t('ws.replace'))}</button><button class="btn sm" id="frall">${esc(t('ws.replace.all'))}</button>`}
    <button class="btn sm icon ghost" id="fclose" aria-label="${esc(t('common.close'))}">${ic('x')}</button></div>`;
  $('#fq').oninput = (e) => { W.find.q = e.target.value; computeFind(true); paintFind(); };
  $('#fq').onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); stepFind(e.shiftKey ? -1 : 1); } };
  const fr = $('#fr'); if (fr) { fr.oninput = (e) => { W.find.r = e.target.value; }; fr.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); replaceOne(); } }; }
  $('#fprev').onclick = () => stepFind(-1); $('#fnext').onclick = () => stepFind(1);
  $('#fcs').onclick = () => { W.find.cs = !W.find.cs; renderFind(); computeFind(true); paintFind(); };
  const rp = $('#frep'); if (rp) { rp.onclick = replaceOne; $('#frall').onclick = replaceAll; }
  $('#fclose').onclick = () => toggleFind(false);
  computeFind(false); paintFind();
}
function computeFind(reset) {
  const f = W.find, q = f.cs ? f.q : f.q.toLowerCase();
  f.matches = [];
  if (q) viewSegs().forEach((s, i) => { const hay = f.cs ? s.text : s.text.toLowerCase(); let p = 0; while ((p = hay.indexOf(q, p)) >= 0) { f.matches.push({ i, a: p, b: p + q.length }); p += Math.max(q.length, 1); } });
  if (reset || f.cur >= f.matches.length) f.cur = f.matches.length ? 0 : -1;
  const c = $('#fcount'); if (c) c.textContent = f.q ? (f.matches.length ? t('ws.find.n', { a: f.cur + 1, b: f.matches.length }) : t('ws.find.none')) : '';
}
function paintFind() {
  if (!window.CSS || !CSS.highlights) return;
  CSS.highlights.delete('find'); CSS.highlights.delete('findcur');
  if (!W.find.open || !W.find.matches.length) return;
  const all = [], cur = [];
  W.find.matches.forEach((m, k) => {
    const el = $(`.txt[data-i="${m.i}"]`); const n = el && el.firstChild; if (!n || n.nodeType !== 3) return;
    const r = new Range(); try { r.setStart(n, m.a); r.setEnd(n, Math.min(m.b, n.length)); } catch (e) { return; }
    (k === W.find.cur ? cur : all).push(r);
  });
  if (all.length) CSS.highlights.set('find', new Highlight(...all));
  if (cur.length) CSS.highlights.set('findcur', new Highlight(...cur));
}
function stepFind(d) {
  const f = W.find; if (!f.matches.length) return;
  f.cur = (f.cur + d + f.matches.length) % f.matches.length; computeFind(false); paintFind();
  const el = $(`.txt[data-i="${f.matches[f.cur].i}"]`); if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
}
function replaceOne() {
  const f = W.find; if (!f.matches.length || readOnly()) return;
  const m = f.matches[f.cur], s = W.segs[m.i]; snapshot();
  s.text = s.text.slice(0, m.a) + f.r + s.text.slice(m.b);
  const el = $(`.txt[data-i="${m.i}"]`); if (el) el.textContent = s.text;
  markDirty(); computeFind(false); paintFind(); updateWords();
}
function replaceAll() {
  const f = W.find; if (!f.q || readOnly()) return; snapshot();
  const re = new RegExp(f.q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), f.cs ? 'g' : 'gi'); let n = 0;
  W.segs.forEach((s) => { s.text = s.text.replace(re, () => { n++; return f.r; }); });
  renderRows(); markDirty(); computeFind(true); paintFind(); updateWords(); toast(t('ws.replaced', { n }), { kind: 'ok' });
}

/* ----- audio / player ----- */
function setupAudio() {
  const a = audio(); a.pause();
  if (W.item.audio_url) { a.src = W.item.audio_url; a.load(); } else { a.removeAttribute('src'); a.load(); }
  a.playbackRate = 1;
}
function seek(sec, play) {
  const a = audio(); if (!W.item.audio_url) { toast(t('ws.audio.none'), { kind: 'info' }); return; }
  const go_ = () => { a.currentTime = Math.max(0, sec); if (play) a.play().catch(() => {}); };
  if (a.readyState >= 1) go_(); else { a.addEventListener('loadedmetadata', go_, { once: true }); a.load(); }
}
function renderPlayer() {
  const p = $('#wsPlayer'); if (!p) return;
  const has = !!W.item.audio_url; p.classList.toggle('off', !has);
  p.innerHTML = `<button class="btn sm icon ghost" id="pBack" aria-label="${esc(t('ws.back10'))}" title="${esc(t('ws.back10'))}">${ic('back10')}</button>
    <button class="playbtn" id="pPlay" aria-label="${esc(t('ws.play'))}">${ic('play')}</button>
    <button class="btn sm icon ghost" id="pFwd" aria-label="${esc(t('ws.fwd10'))}" title="${esc(t('ws.fwd10'))}">${ic('fwd10')}</button>
    <span class="t" id="pCur">0:00</span>
    <div class="scrub"><input type="range" id="pScrub" min="0" max="1000" value="0" step="1" aria-label="${esc(t('ws.seek'))}"><div class="ticks" id="pTicks"></div></div>
    <span class="t" id="pDur">${fmtDur(W.dur)}</span>
    <button class="chip" id="pRate" title="${esc(t('ws.speed'))}">1×</button>
    ${has ? '' : `<span class="faint">${esc(t('ws.audio.none'))}</span>`}`;
  const a = audio();
  $('#pPlay').onclick = () => { if (a.paused) a.play().catch(() => {}); else a.pause(); };
  $('#pBack').onclick = () => seek(a.currentTime - 10, false); $('#pFwd').onclick = () => seek(a.currentTime + 10, false);
  const sc = $('#pScrub'); sc.oninput = () => { const d = a.duration || W.dur || 1; a.currentTime = (sc.value / 1000) * d; };
  $('#pRate').onclick = (e) => showMenu(e.currentTarget, [0.75, 1, 1.25, 1.5, 1.75, 2].map((r) => ({ label: r + '×', on: a.playbackRate === r, onClick: () => { a.playbackRate = r; $('#pRate').textContent = r + '×'; } })));
  drawTicks();
}
function drawTicks() {
  const el = $('#pTicks'); if (!el) return; const d = W.dur || audio().duration || 0;
  const ch = W.item.ai.chapters || [];
  el.innerHTML = d ? ch.map((c) => `<i style="inset-inline-start:${Math.min(99.5, (c.t / d) * 100)}%"></i>`).join('') : '';
}
(function bindAudio() {
  const a = document.getElementById('audio'); if (!a) return;
  a.addEventListener('timeupdate', () => {
    const d = a.duration || W.dur || 0, sc = $('#pScrub'); if (!sc) return;
    if (document.activeElement !== sc) sc.value = d ? (a.currentTime / d) * 1000 : 0;
    sc.style.setProperty('--pp', d ? (a.currentTime / d) * 100 + '%' : '0%');
    const c = $('#pCur'); if (c) c.textContent = fmtDur(a.currentTime);
    highlightActive(); highlightChapter();
  });
  a.addEventListener('loadedmetadata', () => { if (isFinite(a.duration)) { W.dur = a.duration; const d = $('#pDur'); if (d) d.textContent = fmtDur(a.duration); drawTicks(); } });
  const sync = () => { const b = $('#pPlay'); if (b) { b.innerHTML = ic(a.paused ? 'play' : 'pause'); b.setAttribute('aria-label', t(a.paused ? 'ws.play' : 'ws.pause')); } };
  a.addEventListener('play', sync); a.addEventListener('pause', sync); a.addEventListener('ended', sync);
  a.addEventListener('error', () => { if (a.getAttribute('src')) toast(t('ws.audio.err'), { kind: 'bad' }); });
})();
function highlightActive() {
  if (S.view !== 'item' || !W.item) return;
  const segs = viewSegs(), a = audio(), tm = a.currentTime; let idx = -1;
  if (!a.paused || tm > 0) for (let i = 0; i < segs.length; i++) { if (tm >= segs[i].start && (i === segs.length - 1 || tm < segs[i + 1].start)) { idx = i; break; } }
  if (idx === W.activeIdx) return;
  const old = $(`.srow[data-i="${W.activeIdx}"]`); if (old) old.classList.remove('active');
  W.activeIdx = idx; if (!_wordRaf) _wordRaf = requestAnimationFrame(paintWord); const row = $(`.srow[data-i="${idx}"]`); if (!row) return;
  row.classList.add('active');
  if (W.follow && !a.paused && !row.contains(document.activeElement)) {
    const box = $('#wsRows'), r = row.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (r.top < b.top + 20 || r.bottom > b.bottom - 20) row.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
}
/* ----- review mode: words the speech model was unsure about ----- */
const UNSURE = 0.5;
function unsureWords() {
  const out = [];
  if (!W.item || W.view) return out;
  W.segs.forEach((s, i) => { const w = wordsOf(s); if (!w) return; const wo = wordOffsets(s); w.forEach((x, k) => { if (x.length > 3 && x[3] < UNSURE && wo[k] && /[\p{L}\p{N}]/u.test(x[2])) out.push({ i, k, off: wo[k], t: x[0] }); }); });
  return out;
}
function paintUnsure() {
  const list = unsureWords(), b = $('#wsReview');
  if (b) { b.style.display = list.length ? '' : 'none'; const n = $('#wsReviewN'); if (n) n.textContent = t('ws.review', { n: list.length }); }
  if (!('highlights' in CSS)) return;
  const ranges = [];
  for (const u of list) { const el = $(`.srow[data-i="${u.i}"] .txt`), node = el && el.firstChild; if (node && node.nodeType === 3 && node.length === W.segs[u.i].text.length) { const r = new Range(); r.setStart(node, u.off[0]); r.setEnd(node, u.off[1]); ranges.push(r); } }
  if (ranges.length) CSS.highlights.set('unsure', new Highlight(...ranges)); else CSS.highlights.delete('unsure');
}
let _rv = -1;
function reviewNext(dir) {
  const list = unsureWords(); if (!list.length) return;
  const a = audio(), tm = a ? a.currentTime : 0; let k;
  if (_rv >= 0 && _rv < list.length && Math.abs(list[_rv].t - tm) < 4) k = (_rv + dir + list.length) % list.length;
  else k = dir > 0 ? Math.max(0, list.findIndex((u) => u.t > tm + 0.05)) : Math.max(0, list.map((u) => u.t < tm - 0.05).lastIndexOf(true));
  _rv = k; const u = list[k], el = $(`.srow[data-i="${u.i}"] .txt`), node = el && el.firstChild;
  if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  if (node && node.nodeType === 3) { const r = document.createRange(); r.setStart(node, u.off[0]); r.setEnd(node, u.off[1]); const sl = getSelection(); sl.removeAllRanges(); sl.addRange(r); el.focus({ preventScroll: true }); getSelection().removeAllRanges(); getSelection().addRange(r); }
  if (W.item.audio_url) seek(Math.max(0, u.t - 1.2), true);
}

/* ----- word timing: follow the spoken word, jump to a clicked word ----- */
const squash = (x) => (x || '').replace(/\s+/g, '');
const WC = new WeakMap();      // per line: { text, ok, off } (kept outside the data so saves and undo stay small)
function wcache(s) {
  let c = WC.get(s);
  if (!c || c.text !== s.text) { c = { text: s.text, ok: Array.isArray(s.w) && s.w.length > 0 && squash(s.w.map((x) => x[2]).join('')) === squash(s.text), off: null }; WC.set(s, c); }
  return c;
}
function wordsOf(s) { return s && wcache(s).ok ? s.w : null; }
function wordOffsets(s) {      // [start,end] character positions of every word inside the line's text
  const c = wcache(s); if (c.off) return c.off;
  const out = []; let pos = 0;
  for (const w of s.w) { const i = s.text.indexOf(w[2], pos); if (i < 0) { out.push(null); continue; } out.push([i, i + w[2].length]); pos = i + w[2].length; }
  c.off = out; return out;
}
function splitWords(s, a, b) {
  const w = wordsOf(s); if (!w) return null;
  const na = a.split(/\s+/).filter(Boolean).length, nb = b.split(/\s+/).filter(Boolean).length;
  if (na + nb !== w.length || !na || !nb || s.text.split(/\s+/).filter(Boolean).length !== w.length) return null;
  return { a: w.slice(0, na), b: w.slice(na) };
}
let _wordRaf = 0;
function paintWord() {
  _wordRaf = 0;
  if (!('highlights' in CSS)) return;
  const a = audio(); if (S.view !== 'item' || !W.item || !a) return;
  const clear = () => CSS.highlights.delete('word');
  if (a.paused && !a.seeking) { /* keep the last word visible while paused */ }
  const tm = a.currentTime, segs = viewSegs(); const s = segs[W.activeIdx];
  const w = !W.view && s && wordsOf(s); if (!w) { clear(); } else {
    let k = -1; for (let i = 0; i < w.length; i++) { if (tm >= w[i][0] - 0.02) k = i; else break; }
    const off = k >= 0 && tm <= s.end + 0.6 ? wordOffsets(s)[k] : null, el = $(`.srow[data-i="${W.activeIdx}"] .txt`);
    const node = el && el.firstChild;
    if (off && node && node.nodeType === 3 && node.length === s.text.length) { const r = new Range(); r.setStart(node, off[0]); r.setEnd(node, off[1]); CSS.highlights.set('word', new Highlight(r)); } else clear();
  }
  if (!a.paused) _wordRaf = requestAnimationFrame(paintWord);
}
(function bindWords() {
  const a = document.getElementById('audio'); if (!a) return;
  const kick = () => { if (!_wordRaf) _wordRaf = requestAnimationFrame(paintWord); };
  a.addEventListener('play', kick); a.addEventListener('seeked', kick); a.addEventListener('pause', () => setTimeout(paintWord, 30));
  document.addEventListener('click', (e) => {            // click a word: jump there (Ctrl+click when the audio is not playing)
    const el = e.target.closest && e.target.closest('#wsRows .txt'); if (!el || !W.item || W.view) return;
    const sel = window.getSelection(); if (!sel.rangeCount || !sel.isCollapsed) return;
    if (!(e.ctrlKey || e.metaKey || !audio().paused)) return;
    const s = W.segs[+el.dataset.i]; if (!s || !wordsOf(s) || !W.item.audio_url) return;
    const off = caretOffset(el), wo = wordOffsets(s); let k = -1;
    for (let i = 0; i < wo.length; i++) { if (wo[i] && off >= wo[i][0] && off <= wo[i][1]) { k = i; break; } }
    if (k >= 0) { seek(s.w[k][0], true); }
  });
})();
function highlightChapter() {
  const ch = W.item && W.item.ai.chapters; if (!ch || !ch.length) return; const tm = audio().currentTime;
  let k = -1; ch.forEach((c, i) => { if (tm >= c.t) k = i; });
  $$('.chap').forEach((el, i) => el.classList.toggle('active', i === k));
}
document.addEventListener('click', (e) => { const b = e.target.closest('[data-seek]'); if (b) { seek(+b.dataset.seek, true); } });

/* ----- assistant panel ----- */
function renderTabs() {
  const box = $('#wsTabs'); if (!box) return; const ai = W.item.ai;
  const has = { summary: !!ai.summary, simple: !!ai.simple, points: !!ai.points, chapters: !!(ai.chapters && ai.chapters.length), translate: Object.keys(ai.translations || {}).length > 0, listen: Object.keys(W.item.voices || {}).length > 0, create: Object.keys(ai.posts || {}).length > 0, ask: W.chat.length > 0 };
  box.innerHTML = TABS.map(([k, i]) => `<button class="tab ${W.tab === k ? 'on' : ''}" role="tab" aria-selected="${W.tab === k}" data-tab="${k}">${ic(i)}${esc(t('tab.' + k))}${has[k] ? '<span class="dot"></span>' : ''}</button>`).join('');
  $$('.tab', box).forEach((b) => { b.onclick = () => { W.tab = b.dataset.tab; renderTabs(); renderPanel(); if (W.tab === 'listen') loadVoiceOpts(true); }; });
}
function genCard(k, icon, desc, extra = '') {
  const busy = W.busy[k];
  return `<div class="gen"><div class="gi">${ic(icon)}</div><h3>${esc(t('gen.' + k + '.t'))}</h3><p>${esc(desc || t('gen.' + k + '.d'))}</p>${extra}
    <button class="btn primary lg" data-run="${k}" ${busy ? 'disabled' : ''}>${busy ? ic('refresh', 'spin') + esc(t('ws.working')) : ic('sparkles') + esc(t('gen.go'))}</button><div id="genErr"></div></div>`;
}
function resultHead(k, text, regenLabel) {
  return `<div class="res-head"><b class="grow">${esc(t('tab.' + k))}</b><button class="btn sm" data-copy="${k}">${ic('copy')}${esc(t('common.copy'))}</button><button class="btn sm ghost" data-run="${k}" ${W.busy[k] ? 'disabled' : ''}>${W.busy[k] ? ic('refresh', 'spin') : ic('refresh')}${esc(regenLabel || t('gen.redo'))}</button></div>`;
}
function renderPanel() {
  const box = $('#wsPanel'); if (!box) return; const ai = W.item.ai, k = W.tab;
  box.classList.toggle('nopad', k === 'ask'); box.style.padding = k === 'ask' ? '0' : '';
  if (k === 'summary' || k === 'simple' || k === 'points') {
    box.innerHTML = ai[k] ? resultHead(k) + `<div class="md">${md(ai[k])}</div>` : genCard(k, ({ summary: 'list', simple: 'wand', points: 'bolt' })[k]);
  } else if (k === 'chapters') {
    const ch = ai.chapters || [];
    box.innerHTML = ch.length ? `<div class="res-head"><b class="grow">${esc(t('tab.chapters'))}</b><button class="btn sm" data-copy="chapters">${ic('copy')}${esc(t('ws.chap.copy'))}</button><button class="btn sm ghost" data-run="chapters" ${W.busy.chapters ? 'disabled' : ''}>${ic('refresh')}${esc(t('gen.redo'))}</button></div>
      <div class="chapters">${ch.map((c) => `<button class="chap" data-seek="${c.t}"><span class="tsx">${fmtDur(c.t)}</span><span class="grow">${esc(c.title)}</span></button>`).join('')}</div>` : genCard('chapters', 'clock');
    highlightChapter();
  } else if (k === 'translate') renderTranslate(box);
  else if (k === 'listen') renderListen(box);
  else if (k === 'create') renderCreate(box);
  else renderAsk(box);
  bindPanel(box);
}
function bindPanel(box) {
  $$('[data-run]', box).forEach((b) => { b.onclick = () => runTask(b.dataset.run); });
  $$('[data-copy]', box).forEach((b) => { b.onclick = () => {
    const k = b.dataset.copy, ai = W.item.ai;
    if (k === 'chapters') copyText((ai.chapters || []).map((c) => `${fmtDur(c.t).padStart(4, '0')} ${c.title}`).join('\n'));
    else if (k === 'create') copyText(ai.posts[W.kind] || ''); else copyText(ai[k] || '');
  }; });
}
async function runTask(k, opts = {}) {
  if (W.busy[k]) return; W.busy[k] = true; renderPanel();
  const kind = k === 'create' ? 'post' : k;
  const r = await api.ai_run(W.id, kind, k === 'create' ? { kind: W.kind } : opts);
  W.busy[k] = false;
  if (!r.ok) { renderPanel(); const g = $('#genErr') || $('#wsPanel'); const wrap = document.createElement('div'); wrap.innerHTML = errorBox(r.error); wrap.style.textAlign = 'start'; wrap.style.width = '100%'; g.prepend(wrap); return; }
  const ai = W.item.ai;
  if (k === 'chapters') ai.chapters = r.chapters; else if (k === 'create') ai.posts[W.kind] = r.text; else if (k === 'translate') { ai.translations[r.lang] = r.segments; }
  else ai[k] = r.text;
  renderTabs(); renderPanel(); drawTicks(); if (k === 'translate') renderTool();
}
function renderTranslate(box) {
  const tr = Object.keys(W.item.ai.translations || {}), pick = W.trTarget || (S.settings.translate_to || '');
  box.innerHTML = `<div class="res-head"><b class="grow">${esc(t('tab.translate'))}</b></div>
    <p class="muted" style="font-size:14px;margin-bottom:12px">${esc(t('gen.translate.d'))}</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px"><button class="btn grow" id="trPick" style="justify-content:space-between;min-width:180px">${ic('globe')}<span class="grow" style="text-align:start">${esc(pick ? langName(pick) : t('ws.tr.choose'))}</span>${ic('down')}</button>
      <button class="btn primary" id="trGo" ${(!pick || W.busy.translate) ? 'disabled' : ''}>${W.busy.translate ? ic('refresh', 'spin') + esc(t('ws.working')) : ic('sparkles') + esc(t('ws.tr.go'))}</button></div><div id="genErr"></div>
    ${tr.length ? `<div class="section-title" style="margin-top:6px">${esc(t('ws.tr.done'))}</div><div style="display:grid;gap:8px">${tr.map((c) => `<div class="card" style="display:flex;align-items:center;gap:10px;padding:10px 14px"><b class="grow">${esc(langName(c))} <span class="faint">${esc(nativeName(c))}</span></b>
      <button class="btn sm ${W.view === c ? 'primary' : ''}" data-view="${esc(c)}">${ic('eye')}${esc(W.view === c ? t('ws.tr.showing') : t('ws.tr.view'))}</button></div>`).join('')}</div>` : ''}`;
  $('#trPick').onclick = (e) => pickLanguage(e.currentTarget, { value: pick, onPick: (c) => { W.trTarget = c; rememberLanguage(c); renderPanel(); } });
  $('#trGo').onclick = async () => {
    const code = W.trTarget || S.settings.translate_to; if (!code || W.busy.translate) return;
    W.busy.translate = true; renderPanel();
    const r = await api.ai_run(W.id, 'translate', { lang: code, source_name: langName(W.item.language) });
    W.busy.translate = false;
    if (!r.ok) { renderPanel(); const wrap = document.createElement('div'); wrap.innerHTML = errorBox(r.error); $('#genErr').prepend(wrap); return; }
    W.item.ai.translations[code] = r.segments; W.view = code; renderTabs(); renderPanel(); renderTool(); renderRows(); updateWords();
  };
  $$('[data-view]', box).forEach((b) => { b.onclick = () => { setView(W.view === b.dataset.view ? '' : b.dataset.view); renderPanel(); }; });
}

/* ---------- Listen: a natural voice for the transcript, a translation or the summary ---------- */
function loadVoiceOpts(force) {
  if (S.voiceOpts && !force) return;
  api.voice_options().then((o) => { S.voiceOpts = o; if (W.tab === 'listen') renderPanel(); }).catch(() => {});
}
function listenSources() {
  const it = W.item, ai = it.ai, out = [{ id: 'original', label: t('ws.ls.src.original', { lang: langName(it.language) }) }];
  Object.keys(ai.translations || {}).forEach((c) => out.push({ id: 'translation:' + c, label: t('ws.ls.src.tr', { lang: langName(c) }) }));
  if (ai.summary) out.push({ id: 'summary', label: t('ws.ls.src.summary') });
  return out;
}
function voiceLabel(key) {
  const [src, voice] = [key.slice(0, key.lastIndexOf('-')), key.slice(key.lastIndexOf('-') + 1)];
  const what = src === 'original' ? t('ws.ls.src.original', { lang: langName(W.item.language) }) : src === 'summary' ? t('ws.ls.src.summary') : t('ws.ls.src.tr', { lang: langName(src.replace(/^translation-/, '')) });
  return `${what} · ${voice}`;
}
function renderListen(box) {
  W.voiceOpts = W.voiceOpts || { source: 'original', voice: 'Kore' };
  const o = W.voiceOpts, srcs = listenSources(); if (!srcs.some((x) => x.id === o.source)) o.source = 'original';
  const vo = S.voiceOpts || { voices: [], has_key: true }, vt = S.voiceTask || {}, mine = vt.item_id === W.id;
  const running = mine && vt.state === 'running', failed = mine && vt.state === 'error' && !W.voiceErrShown;
  const voices = W.item.voices || {}, keys = Object.keys(voices);
  const pct = running && vt.total ? Math.round(100 * vt.done / vt.total) : 0;
  box.innerHTML = `<div class="res-head"><b class="grow">${esc(t('tab.listen'))}</b></div>
    <p class="muted" style="font-size:14px;margin-bottom:12px">${esc(t('ws.ls.d'))}</p>
    ${vo.has_key ? '' : `<div class="banner info">${ic('key')}<div class="grow">${esc(t('ws.ls.nokey'))}</div><button class="btn sm" data-eact="settings:ai">${ic('sliders')}${esc(t('err.open.ai'))}</button></div>`}
    <div class="section-title">${esc(t('ws.ls.what'))}</div>
    <div class="vchips" id="lsSrc">${srcs.map((x) => `<button class="chip ${o.source === x.id ? 'on' : ''}" data-src="${esc(x.id)}">${esc(x.label)}</button>`).join('')}</div>
    <div class="section-title" style="margin-top:14px">${esc(t('ws.ls.voice'))}</div>
    <div class="vchips" id="lsVoice">${(vo.voices || []).map((v) => `<button class="chip ${o.voice === v.id ? 'on' : ''}" data-voice="${esc(v.id)}" title="${esc(t('ws.ls.vnote.' + v.id))}"><b>${esc(v.id)}</b><span class="faint">${esc(t('ws.ls.vnote.' + v.id))}</span></button>`).join('')}</div>
    <div style="margin-top:16px;display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button class="btn primary" id="lsGo" ${(running || !vo.has_key) ? 'disabled' : ''}>${running ? ic('refresh', 'spin') + esc(t('ws.ls.making')) : ic('headphones') + esc(t('ws.ls.make'))}</button>${running ? `<button class="btn ghost" id="lsStop">${esc(t('common.cancel'))}</button>` : ''}</div>
    ${running ? `<div style="margin-top:12px"><div class="progress live ${pct ? '' : 'indet'}"><i style="width:${pct}%"></i></div><div class="faint" style="margin-top:6px">${esc(t('ws.ls.part', { a: Math.min(vt.done + 1, vt.total || 1), b: vt.total || 1 }))}</div></div>` : ''}
    <p class="faint" style="font-size:12.5px;margin-top:10px">${esc(t('ws.ls.quota'))}</p><div id="genErr">${failed ? errorBox(vt.error || { code: 'ai_failed' }) : ''}</div>
    ${keys.length ? `<div class="section-title" style="margin-top:14px">${esc(t('ws.ls.done'))}</div><div style="display:grid;gap:10px">${keys.map((k) => `<div class="card voicecard"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><b class="grow">${esc(voiceLabel(k))}</b><button class="btn sm" data-vsave="${esc(k)}">${ic('download')}${esc(t('ws.ls.save'))}</button><button class="btn sm ghost icon" data-vdel="${esc(k)}" aria-label="${esc(t('common.delete'))}" title="${esc(t('common.delete'))}">${ic('trash')}</button></div><audio controls preload="none" src="${esc(voices[k])}" style="width:100%;margin-top:8px"></audio></div>`).join('')}</div>` : ''}`;
  $$('[data-src]', box).forEach((b) => { b.onclick = () => { o.source = b.dataset.src; renderListen(box); }; });
  $$('[data-voice]', box).forEach((b) => { b.onclick = () => { o.voice = b.dataset.voice; renderListen(box); }; });
  const go_ = $('#lsGo', box); if (go_) go_.onclick = async () => {
    W.voiceErrShown = true; const r = await api.voice_make(W.id, o.source, o.voice);
    if (!r.ok) { const g = $('#genErr', box); if (g) g.innerHTML = errorBox(r.error); return; }
    S.voiceTask = { state: 'running', item_id: W.id, key: r.key, done: 0, total: 0 }; W.voiceErrShown = false; renderListen(box); pollNow();
  };
  const st = $('#lsStop', box); if (st) st.onclick = () => api.voice_cancel();
  $$('[data-vsave]', box).forEach((b) => { b.onclick = async () => { const r = await api.voice_export(W.id, b.dataset.vsave); toast(r.ok ? t('ws.ls.saved') : t('ws.ls.savefail'), { kind: r.ok ? 'ok' : 'bad' }); }; });
  $$('[data-vdel]', box).forEach((b) => { b.onclick = async () => { await api.voice_delete(W.id, b.dataset.vdel); delete W.item.voices[b.dataset.vdel]; renderTabs(); renderListen(box); }; });
}
/* called from the polling loop */
async function onVoiceTask() {
  const vt = S.voiceTask || {}; if (S.view !== 'item' || !W || vt.item_id !== W.id) return;
  const sig = vt.state + ':' + vt.key + ':' + vt.done;
  if (W._voiceSig === sig) return; W._voiceSig = sig;
  if (vt.state === 'done') { const it = await api.library_get(W.id); if (it) { W.item.voices = it.voices || {}; renderTabs(); } W.voiceErrShown = false; }
  if (vt.state === 'error') W.voiceErrShown = false;
  if (W.tab === 'listen') renderPanel();
}
function renderCreate(box) {
  const posts = W.item.ai.posts || {}, txt = posts[W.kind];
  box.innerHTML = `<p class="muted" style="font-size:14px;margin-bottom:12px">${esc(t('gen.create.d'))}</p>
    <div class="kinds">${KINDS.map(([k, i]) => `<button class="kind ${W.kind === k ? 'on' : ''}" data-kind="${k}">${ic(i)}<b>${esc(t('kind.' + k))}</b><small>${esc(t('kind.' + k + '.d'))}</small>${posts[k] ? `<span class="tick">${ic('check')}</span>` : ''}</button>`).join('')}</div>
    ${txt ? resultHead('create', txt).replace(esc(t('tab.create')), esc(t('kind.' + W.kind))) + `<div class="md">${md(txt)}</div>` : `<div style="text-align:center"><button class="btn primary lg" data-run="create" ${W.busy.create ? 'disabled' : ''}>${W.busy.create ? ic('refresh', 'spin') + esc(t('ws.working')) : ic('sparkles') + esc(t('kind.make', { kind: t('kind.' + W.kind) }))}</button><div id="genErr"></div></div>`}`;
  $$('[data-kind]', box).forEach((b) => { b.onclick = () => { W.kind = b.dataset.kind; renderPanel(); }; });
}
function renderAsk(box) {
  const sug = [t('ask.s1'), t('ask.s2'), t('ask.s3')];
  box.innerHTML = `<div class="chat"><div class="msgs" id="msgs">${W.chat.length ? '' : `<div class="gen" style="padding:18px"><div class="gi">${ic('chat')}</div><h3>${esc(t('gen.ask.t'))}</h3><p>${esc(t('gen.ask.d'))}</p></div>`}${W.chat.map(msgHtml).join('')}${W.chatBusy ? `<div class="msg a typing">${ic('refresh', 'spin')} ${esc(t('ask.thinking'))}</div>` : ''}</div>
    ${W.chat.length ? '' : `<div class="suggest">${sug.map((s) => `<button class="chip" data-sug="${esc(s)}">${esc(s)}</button>`).join('')}</div>`}
    <form class="chat-in" id="askForm"><input class="input grow" id="askIn" placeholder="${esc(t('ask.ph'))}" autocomplete="off" aria-label="${esc(t('ask.ph'))}"><button class="btn primary icon" type="submit" aria-label="${esc(t('ask.send'))}" ${W.chatBusy ? 'disabled' : ''}>${ic('send', 'flip')}</button>
      ${W.chat.length ? `<button class="btn icon ghost" type="button" id="askClear" aria-label="${esc(t('ask.clear'))}" title="${esc(t('ask.clear'))}">${ic('trash')}</button>` : ''}</form></div>`;
  const m = $('#msgs'); m.scrollTop = m.scrollHeight;
  $('#askForm').onsubmit = (e) => { e.preventDefault(); const v = $('#askIn').value.trim(); if (v) ask(v); };
  $$('[data-sug]', box).forEach((b) => { b.onclick = () => ask(b.dataset.sug); });
  const c = $('#askClear'); if (c) c.onclick = async () => { await api.ai_chat_clear(W.id); W.chat = []; W.item.ai.chat = []; renderTabs(); renderPanel(); };
}
const msgHtml = (m) => m.role === 'user' ? `<div class="msg u">${esc(m.content)}</div>` : `<div class="msg a md">${md(m.content)}</div>`;
async function ask(q) {
  if (W.chatBusy) return; const hist = W.chat.slice(); W.chat.push({ role: 'user', content: q }); W.chatBusy = true; renderPanel();
  const r = await api.ai_ask(W.id, q, hist); W.chatBusy = false;
  if (r.ok) W.chat.push({ role: 'assistant', content: r.text });
  else { W.chat.push({ role: 'assistant', content: '**' + tOr('err.' + r.error.code + '.title', r.error.title) + '**\n' + tOr('err.' + r.error.code + '.fix', r.error.fix) }); }
  W.item.ai.chat = W.chat; renderTabs(); renderPanel();
}

/* ----- keyboard shortcuts (workspace) ----- */
document.addEventListener('keydown', (e) => {
  if (S.view !== 'item' || !W.item || modalStack.length) return;
  const mod = e.ctrlKey || e.metaKey, a = audio();
  if (mod && e.key.toLowerCase() === 'f') { e.preventDefault(); toggleFind(true); }
  else if (mod && e.key.toLowerCase() === 's') { e.preventDefault(); flushSave().then(() => toast(t('ws.saved'), { kind: 'ok' })); }
  else if (mod && e.key.toLowerCase() === 'z' && !e.shiftKey && e.target.closest && e.target.closest('#wsRows')) { e.preventDefault(); doUndo(); }
  else if (mod && (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z')) && e.target.closest && e.target.closest('#wsRows')) { e.preventDefault(); doRedo(); }
  else if (mod && e.code === 'Space') { e.preventDefault(); if (a.paused) a.play().catch(() => {}); else a.pause(); }
  else if (e.key === 'F8') { e.preventDefault(); reviewNext(e.shiftKey ? -1 : 1); }
  else if (mod && e.key === '[') { e.preventDefault(); seek(a.currentTime - 5, false); }
  else if (mod && e.key === ']') { e.preventDefault(); seek(a.currentTime + 5, false); }
  else if (e.key === 'Escape' && W.find.open) { toggleFind(false); }
});
