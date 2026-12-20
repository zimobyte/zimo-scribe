'use strict';
/* Library: every transcript you made, searchable by title and by what was said. */

const L = { q: '', sort: 'newest', starred: false, items: [], loaded: false };

function methodLabel(m) { return m === 'captions' ? t('lib.m.captions') : m === 'whisper' ? t('lib.m.whisper') : ''; }

function libCard(it, actions = true) {
  const thumb = it.thumb_url ? `style="background-image:url('${esc(it.thumb_url)}')"` : '';
  const extras = (it.extras || []).filter((k) => ['summary', 'simple', 'points', 'chapters', 'posts', 'translation'].includes(k));
  return `<article class="lcard" tabindex="0" role="link" data-open="${esc(it.id)}" aria-label="${esc(it.title)}">
    <div class="lthumb" ${thumb}>${it.thumb_url ? '' : ic(platformIcon(it.platform))}${it.duration ? `<span class="dur">${fmtDur(it.duration)}</span>` : ''}</div>
    <div class="lbody"><h3 class="clamp2">${esc(it.title)}</h3>
      <div class="lmeta"><span>${esc(fmtDate(it.created))}</span>${it.language ? `<span>${esc(langName(it.language))}</span>` : ''}${methodLabel(it.method) ? `<span>${esc(methodLabel(it.method))}</span>` : ''}${it.words ? `<span>${esc(t('lib.words', { n: it.words.toLocaleString(S.lang) }))}</span>` : ''}</div>
      ${it.snippet ? `<div class="lsnip">${highlightSnippet(it.snippet)}</div>` : ''}
      ${extras.length ? `<div class="lmeta" style="margin-top:6px">${extras.map((k) => `<span class="badge">${esc(t('lib.has.' + k))}</span>`).join('')}</div>` : ''}</div>
    ${actions ? `<button class="lstar ${it.starred ? 'on' : ''}" data-lstar="${esc(it.id)}" aria-pressed="${it.starred ? 'true' : 'false'}" aria-label="${esc(t(it.starred ? 'lib.unstar' : 'lib.star'))}" title="${esc(t(it.starred ? 'lib.unstar' : 'lib.star'))}">${ic('star')}</button>` : ''}
    ${actions ? `<div class="lact"><button class="btn sm icon" data-lmenu="${esc(it.id)}" aria-label="${esc(t('lib.more'))}">${ic('more')}</button></div>` : ''}
  </article>`;
}
function highlightSnippet(s) {
  const q = (L.q || '').trim();
  let h = esc(s);
  if (q) { const re = new RegExp('(' + esc(q).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'); h = h.replace(re, '<mark>$1</mark>'); }
  return h;
}
function bindLibCards(root) {
  $$('.lcard', root).forEach((c) => {
    const id = c.dataset.open;
    c.onclick = (e) => { if (e.target.closest('[data-lmenu], [data-lstar]')) return; go('#/item/' + encodeURIComponent(id)); };
    c.onkeydown = (e) => { if (e.key === 'Enter' && e.target === c) go('#/item/' + encodeURIComponent(id)); };
  });
  $$('[data-lstar]', root).forEach((b) => { b.onclick = async (e) => { e.stopPropagation(); const on = !b.classList.contains('on'); await api.library_star(b.dataset.lstar, on); const it = L.items.find((x) => x.id === b.dataset.lstar); if (it) it.starred = on; if (L.starred && !on) loadLibrary(); else { b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); } }; });
  $$('[data-lmenu]', root).forEach((b) => { b.onclick = (e) => { e.stopPropagation(); libMenu(b, b.dataset.lmenu); }; });
}
function libMenu(anchor, id) {
  const it = (L.items.find((x) => x.id === id)) || { id, title: '' };
  showMenu(anchor, [
    { label: t('lib.open'), icon: 'right', onClick: () => go('#/item/' + encodeURIComponent(id)) },
    { label: t('lib.rename'), icon: 'edit', onClick: async () => { const n = await promptBox(t('lib.rename'), it.title); if (n && n.trim()) { await api.library_rename(id, n.trim()); loadLibrary(); } } },
    { label: t(it.starred ? 'lib.unstar' : 'lib.star'), icon: 'star', onClick: async () => { await api.library_star(id, !it.starred); loadLibrary(); } },
    { label: t('lib.reveal'), icon: 'folder', onClick: () => api.reveal(id) },
    { hr: true },
    { label: t('lib.delete'), icon: 'trash', onClick: () => deleteItem(id, it.title) },
  ]);
}
function zipMenu(anchor) {
  if (!L.items.length) { toast(t('lib.zip.none'), { kind: 'info' }); return; }
  const go1 = (fmt) => async () => {
    const r = await api.library_export_zip(L.items.map((i) => i.id), fmt, '');
    if (r.ok) toast(t('lib.zip.done', { n: r.count }), { kind: 'ok', action: { label: t('ws.show'), fn: () => api.reveal_path(r.path) } });
    else if (!r.cancelled) toast(tOr('err.' + (r.error && r.error.code) + '.title', (r.error && r.error.title) || ''), { kind: 'bad' });
  };
  showMenu(anchor, [{ header: t('lib.zip.head', { n: L.items.length }) },
    ...[['txt', 'fmt.txt'], ['docx', 'fmt.docx'], ['md', 'fmt.md'], ['html', 'fmt.html'], ['csv', 'fmt.csv'], ['srt', 'fmt.srt'], ['vtt', 'fmt.vtt'], ['json', 'fmt.json']].map(([f, k]) => ({ label: t(k), sub: '.' + f, icon: 'file', onClick: go1(f) }))]);
}
async function deleteItem(id, title) {
  if (!(await confirmBox(t('lib.delete.t'), t('lib.delete.d', { title }), t('lib.delete'), true))) return false;
  await api.library_delete(id); toast(t('lib.deleted'), { kind: 'ok' });
  if (S.view === 'library') loadLibrary(); else if (S.view === 'item') go('#/library');
  return true;
}

async function loadLibrary() {
  try { L.items = await api.library_list(L.q, L.sort, L.starred); } catch (e) { L.items = []; }
  L.loaded = true; S.libCount = L.q ? S.libCount : L.items.length; renderNavCount();
  renderLibGrid();
}
function renderNavCount() {
  const b = $('#navCount'); if (!b) return;
  const n = S.libCount || 0; b.textContent = n; b.classList.toggle('hidden', !n);
}
function renderLibGrid() {
  const box = $('#libGrid'); if (!box) return;
  if (!L.items.length) {
    box.innerHTML = (L.q || L.starred) ? `<div class="empty">${mascot()}<h3>${esc(L.starred && !L.q ? t('lib.nostar') : t('lib.nomatch'))}</h3><p>${esc(L.starred && !L.q ? t('lib.nostar.d') : t('lib.nomatch.d'))}</p></div>`
      : `<div class="empty">${mascot()}<h3>${esc(t('lib.empty'))}</h3><p>${esc(t('lib.empty.d'))}</p><a class="btn primary" href="#/home">${ic('plus')}${esc(t('lib.new'))}</a></div>`;
    $('#libCount').textContent = ''; return;
  }
  $('#libCount').textContent = t('lib.count', { n: L.items.length });
  box.innerHTML = `<div class="lib-grid">${L.items.map((i) => libCard(i, true)).join('')}</div>`;
  bindLibCards(box);
}

Views.library = {
  show() {
    const root = $('#view-library');
    root.innerHTML = `<div class="page">
      <div class="page-head"><h1>${esc(t('nav.library'))}</h1><span class="faint" id="libCount"></span><span class="grow"></span>
        <button class="btn" id="zipAll" ${''}>${ic('download')}${esc(t('lib.zip'))}${ic('down')}</button><button class="btn" id="importSub">${ic('file')}${esc(t('lib.import'))}</button><button class="btn" id="openFolder">${ic('folder')}${esc(t('lib.folder'))}</button><a class="btn primary" href="#/home">${ic('plus')}${esc(t('lib.new'))}</a></div>
      <div class="toolbar"><label class="searchbox">${ic('search')}<input class="input" id="libQ" type="search" placeholder="${esc(t('lib.search'))}" aria-label="${esc(t('lib.search'))}" value="${esc(L.q)}"></label>
        <button class="chipbtn ${L.starred ? 'on' : ''}" id="libStar" aria-pressed="${L.starred}">${ic('star')}${esc(t('lib.starred'))}</button>
        <select class="select" id="libSort" aria-label="${esc(t('lib.sort'))}">${['newest', 'title', 'duration'].map((k) => `<option value="${k}" ${L.sort === k ? 'selected' : ''}>${esc(t('lib.sort.' + k))}</option>`).join('')}</select></div>
      <div id="libGrid">${L.loaded ? '' : '<div class="skel" style="height:120px"></div>'}</div></div>`;
    $('#importSub').onclick = async () => {
      const f = await api.pick_subtitle_file(); if (!f) return;
      const r = await api.import_subtitles(f);
      if (r.ok) { toast(t('lib.import.done', { title: r.title }), { kind: 'ok' }); go('#/item/' + r.id); }
      else toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' });
    };
    $('#libQ').oninput = debounce((e) => { L.q = e.target.value; loadLibrary(); }, 180);
    $('#libSort').onchange = (e) => { L.sort = e.target.value; loadLibrary(); };
    $('#openFolder').onclick = () => api.open_output_folder();
    $('#libStar').onclick = (e) => { L.starred = !L.starred; e.currentTarget.classList.toggle('on', L.starred); e.currentTarget.setAttribute('aria-pressed', String(L.starred)); loadLibrary(); };
    $('#zipAll').onclick = (e) => zipMenu(e.currentTarget);
    if (L.loaded) renderLibGrid();
    loadLibrary();
  },
};
