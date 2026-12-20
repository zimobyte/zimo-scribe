'use strict';
/* Settings: General, Transcription, AI, Network, Updates, About. */

const SECTIONS = [['general', 'sliders'], ['transcription', 'mic'], ['dictation', 'keyboard'], ['ai', 'sparkles'], ['network', 'wifi'], ['updates', 'upcircle'], ['about', 'info']];
const ST = { sec: 'general', aiModels: {} };

Views.settings = {
  show(param) {
    ST.sec = SECTIONS.some((s) => s[0] === param) ? param : (ST.sec || 'general');
    const root = $('#view-settings');
    root.innerHTML = `<div class="page"><div class="page-head"><h1>${esc(t('nav.settings'))}</h1></div>
      <div class="set-layout"><nav class="set-nav" aria-label="${esc(t('nav.settings'))}">${SECTIONS.map(([k, i]) => `<button data-sec="${k}" class="${ST.sec === k ? 'on' : ''}">${ic(i)}${esc(t('set.' + k))}${k === 'updates' && S.update && S.update.available ? '<b class="badge-dot" style="margin-inline-start:auto"></b>' : ''}</button>`).join('')}</nav>
      <div class="set-sec" id="setBody"></div></div></div>`;
    $$('[data-sec]', root).forEach((b) => { b.onclick = () => { ST.sec = b.dataset.sec; history.replaceState(null, '', '#/settings/' + ST.sec); $$('[data-sec]', root).forEach((x) => x.classList.toggle('on', x === b)); drawSection(); }; });
    drawSection();
  },
  refresh() { if (S.view === 'settings' && ['transcription', 'updates'].includes(ST.sec) && !document.activeElement.closest('#setBody input, #setBody textarea')) drawSection(); },
};
function drawSection() {
  const b = $('#setBody'); if (!b) return;
  const fn = { general: secGeneral, transcription: secTranscription, dictation: secDictation, ai: secAI, network: secNetwork, updates: secUpdates, about: secAbout }[ST.sec];
  b.innerHTML = ''; fn(b);
}
const row = (label, desc, ctl, full) => `<div class="srow2"><div class="lbl"><b>${esc(label)}</b>${desc ? `<span>${esc(desc)}</span>` : ''}</div><div class="ctl ${full ? 'full' : ''}">${ctl}</div></div>`;
const sw = (id, on) => `<label class="switch"><input type="checkbox" id="${id}" ${on ? 'checked' : ''}><i></i></label>`;
const segHtml = (id, opts, cur) => `<div class="seg" id="${id}" role="group">${opts.map(([v, l]) => `<button data-v="${esc(v)}" class="${cur === v ? 'on' : ''}">${esc(l)}</button>`).join('')}</div>`;
function bindSeg(id, fn) { $$('#' + id + ' [data-v]').forEach((b) => { b.onclick = () => { $$('#' + id + ' [data-v]').forEach((x) => x.classList.toggle('on', x === b)); fn(b.dataset.v); }; }); }
function bindSw(id, key, after) { const el = $('#' + id); if (el) el.onchange = async () => { await saveSettings({ [key]: el.checked }); if (after) after(el.checked); }; }
function card(title, desc, inner) { return `<section class="card set-card"><h3>${esc(title)}</h3>${desc ? `<p>${esc(desc)}</p>` : ''}${inner}</section>`; }

/* ---------- General ---------- */
function secGeneral(b) {
  const s = S.settings;
  b.innerHTML = card(t('set.look'), '', [
    row(t('set.lang'), t('set.lang.d'), `<select class="select" id="uiLang">${UI_LANGS().map(([c, n]) => `<option value="${c}" ${S.lang === c ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>`),
    row(t('set.theme'), '', segHtml('themeSeg', [['system', t('set.theme.system')], ['light', t('set.theme.light')], ['dark', t('set.theme.dark')]], s.theme || 'system')),
    row(t('set.fontsize'), t('set.fontsize.d'), `<input type="range" id="fs" min="12" max="24" step="1" value="${s.font_size || 15}" style="width:160px;accent-color:var(--b1)"><b id="fsv" style="min-width:34px;text-align:end">${s.font_size || 15}</b>`),
    row(t('set.ts'), t('set.ts.d'), sw('swTs', s.show_timestamps !== false)),
    row(t('set.intro'), t('set.intro.d'), sw('swIntro', s.intro_anim !== false)),
  ].join('')) + card(t('set.files'), '', [
    row(t('set.out'), S.boot.out_dir, `<button class="btn" id="outPick">${ic('folder')}${esc(t('set.out.change'))}</button><button class="btn ghost" id="outOpen">${esc(t('set.out.open'))}</button>`),
    row(t('set.keep'), t('set.keep.d'), sw('swKeep', s.keep_audio !== false)),
    row(t('set.exportask'), t('set.exportask.d'), sw('swExportAsk', s.export_ask_where !== false)),
    row(t('set.watch'), s.watch_folder ? s.watch_folder : t('set.watch.d'), `<button class="btn" id="watchPick">${ic('folder')}${esc(t('set.watch.pick'))}</button>`),
    row(t('set.watch.on'), t('set.watch.on.d'), sw('swWatch', !!s.watch_on)),
  ].join('')) + textCards() + card(t('set.behave'), '', [
    row(t('set.clip'), t('set.clip.d'), sw('swClip', s.clipboard_watch !== false)),
    row(t('set.alert'), t('set.alert.d'), sw('swAlert', s.alert_done !== false)),
  ].join('')) + card(t('set.bg'), t(S.boot.background ? 'set.bg.d' : 'set.bg.old'), [
    row(t('set.bg.run'), t('set.bg.run.d'), sw('swBg', !!s.run_in_background || !!s.dictation_on)),
    row(t('set.bg.start'), t('set.bg.start.d'), sw('swAutostart', !!s.start_with_windows)),
    row(t('set.bg.quit'), t('set.bg.quit.d'), `<button class="btn ghost" id="quitApp">${esc(t('set.bg.quitbtn'))}</button>`),
  ].join(''));
  $('#uiLang').onchange = async (e) => { await saveSettings({ ui_language: e.target.value }); setLang(e.target.value); Views.settings.show(ST.sec); renderChrome(); };
  bindSeg('themeSeg', (v) => saveSettings({ theme: v }));
  const fs = $('#fs'); fs.oninput = () => { $('#fsv').textContent = fs.value; document.documentElement.style.setProperty('--tfs', fs.value + 'px'); }; fs.onchange = () => saveSettings({ font_size: +fs.value });
  bindSw('swTs', 'show_timestamps'); bindSw('swIntro', 'intro_anim'); bindSw('swKeep', 'keep_audio', () => resetHomeOpts()); bindSw('swExportAsk', 'export_ask_where'); bindSw('swClip', 'clipboard_watch'); bindSw('swAlert', 'alert_done');
  $('#watchPick').onclick = async () => { const f = await api.pick_folder(); if (f) { const r = await saveSettings({ watch_folder: f }); if (r.ok) drawSection(); } };
  $('#swWatch').onchange = async (e) => { const r = await saveSettings({ watch_on: e.target.checked }); if (!r.ok) { e.target.checked = false; } else toast(t(e.target.checked ? 'set.watch.started' : 'set.watch.stopped'), { kind: 'ok' }); };
  $('#outPick').onclick = async () => { const f = await api.pick_folder(); if (f) { const r = await saveSettings({ output_dir: f }); if (r.ok) { toast(t('set.out.done'), { kind: 'ok' }); drawSection(); } } };
  $('#outOpen').onclick = () => api.open_output_folder();
  const bgSw = $('#swBg'); if (bgSw) { if (s.dictation_on || !S.boot.background) bgSw.disabled = true; bgSw.onchange = () => saveSettings({ run_in_background: bgSw.checked }); }
  const asSw = $('#swAutostart'); if (asSw && !S.boot.background) asSw.disabled = true;
  if (asSw) asSw.onchange = async () => { const r = await saveSettings({ start_with_windows: asSw.checked }); if (!r.ok) asSw.checked = false; };
  const qa = $('#quitApp'); if (qa) qa.onclick = () => api.quit_app();
  bindTextCards();
}

/* ---------- Transcription ---------- */
async function paintGpu() {
  const el = $('#gpuNote'); if (!el) return;
  let g = { cards: 0, using: false }; try { g = await api.gpu_status(); } catch (e) { /* ignore */ }
  const e2 = $('#gpuNote'); if (e2) e2.innerHTML = `${ic(g.cards ? 'bolt' : 'cpu')}<span>${esc(g.cards ? t('set.gpu.found') + (g.using ? ' · ' + t('job.gpu') : '') : t('set.gpu.none'))}</span>`;
}
function secTranscription(b) {
  const s = S.settings, dl = S.modelDl || {};
  b.innerHTML = card(t('set.defaults'), t('set.defaults.d'), [
    row(t('opt.lang'), t('set.lang.def.d'), `<button class="btn" id="defLang">${ic('globe')}${esc(s.default_language && s.default_language !== 'auto' ? langName(s.default_language) : t('lang.auto'))}${ic('down')}</button>`),
    row(t('opt.quality'), '', segHtml('qSeg', ['fast', 'balanced', 'best'].map((q) => [q, t('q.' + q)]), s.quality || 'balanced')),
    row(t('opt.source'), t('src.' + (s.source || 'smart') + '.d'), segHtml('srcSeg', ['smart', 'captions', 'whisper'].map((q) => [q, t('src.' + q)]), s.source || 'smart')),
    row(t('set.pe'), t('set.pe.d'), segHtml('peSeg', [['nava', t('set.pe.nava')], ['whisper', t('set.pe.whisper')]], s.persian_engine || 'nava')),
    row(t('set.eu'), t('set.eu.d'), segHtml('euSeg', [['parakeet', t('set.eu.parakeet')], ['whisper', t('set.eu.whisper')]], s.european_engine || 'parakeet')),
  ].join('')) + card(t('set.speed'), '', [
    row(t('set.gpu'), t('set.gpu.d'), segHtml('devSeg', [['auto', t('set.gpu.auto')], ['cpu', t('set.gpu.cpu')], ['cuda', t('set.gpu.cuda')]], s.device || 'auto')),
    `<div class="srow2"><div class="lbl"><span id="gpuNote" class="faint" style="display:flex;gap:7px;align-items:center">${ic('cpu')}…</span><span>${esc(t('set.gpu.help'))}</span></div></div>`,
    row(t('set.cpu'), t('set.cpu.d'), segHtml('cpuSeg', ['gentle', 'balanced', 'max'].map((q) => [q, t('set.cpu.' + q)]), s.cpu_use || 'balanced')),
    row(t('set.words'), t('set.words.d'), sw('swWords', s.word_timing !== false)),
    row(t('set.clean'), t('set.clean.d'), sw('swClean', !!s.clean_audio)),
  ].join('')) + card(t('set.speakers'), t('set.speakers.d'), [
    row(t('set.speakers.def'), t('set.speakers.def.d'), sw('swSpk', +s.detect_speakers_default > 0)),
    row(t('set.speakers.prefix'), t('set.speakers.prefix.d'), `<input class="input" id="spkPrefix" maxlength="24" value="${esc(s.speaker_prefix || 'Speaker')}" style="width:180px">`),
  ].join('')) + card(t('set.vocab'), t('set.vocab.d'), row(t('set.vocab.l'), '', `<textarea class="input" id="vocabIn" rows="3" maxlength="600" placeholder="${esc(t('set.vocab.ph'))}" spellcheck="false" style="width:100%;resize:vertical">${esc(s.vocab || '')}</textarea>`, true))
    + card(t('set.models'), t('set.models.d'), `<div>${(S.models || []).map((m) => {
    const active = dl.state === 'running' && dl.quality === m.key;
    return `<div class="modelrow"><div class="grow"><b>${esc(t('q.' + m.key))} <span class="faint" style="font-weight:400">· ${esc(t('model.' + m.key + '.d'))}</span></b><span class="faint">${m.mb} MB</span></div>
      ${m.ready ? `<span class="badge ok">${ic('check')}${esc(t('home.model.ready'))}</span><button class="btn sm ghost" data-mdel="${m.key}">${ic('trash')}${esc(t('common.delete'))}</button>`
        : active ? `<div style="min-width:160px;flex:1"><div class="progress live"><i style="width:${dl.pct || 0}%"></i></div><span class="faint">${dl.pct || 0}% · ${esc(dl.message || '')}</span></div><button class="btn sm" id="mcancel">${esc(t('common.cancel'))}</button>`
          : `<button class="btn sm primary" data-mdl="${m.key}">${ic('download')}${esc(t('set.models.get'))}</button>`}</div>`;
  }).join('')}${dl.state === 'error' ? `<div style="margin-top:10px">${errorBox(dl.error || { code: 'model_download' })}</div>` : ''}</div>`)
    + card(t('set.mirror'), t('set.mirror.d'), row(t('set.mirror.url'), '', `<input class="input" id="hfe" placeholder="https://hf-mirror.com" value="${esc(s.hf_endpoint || '')}" spellcheck="false" dir="ltr">`, true));
  $('#defLang').onclick = (e) => pickLanguage(e.currentTarget, { value: s.default_language, allowAuto: true, onPick: async (c) => { rememberLanguage(c); await saveSettings({ default_language: c }); resetHomeOpts(); drawSection(); } });
  bindSeg('devSeg', (v) => saveSettings({ device: v }).then(paintGpu)); paintGpu();
  bindSw('swWords', 'word_timing'); bindSw('swClean', 'clean_audio', () => resetHomeOpts());
  $('#swSpk').onchange = async (e) => { await saveSettings({ detect_speakers_default: e.target.checked ? 1 : 0 }); resetHomeOpts(); };
  $('#spkPrefix').onchange = (e) => saveSettings({ speaker_prefix: e.target.value });
  bindSeg('qSeg', (v) => { saveSettings({ quality: v }); resetHomeOpts(); }); bindSeg('peSeg', (v) => saveSettings({ persian_engine: v })); bindSeg('euSeg', (v) => saveSettings({ european_engine: v })); bindSeg('cpuSeg', (v) => saveSettings({ cpu_use: v })); bindSeg('srcSeg', (v) => { saveSettings({ source: v }); resetHomeOpts(); drawSection(); });
  $$('[data-mdl]', b).forEach((x) => { x.onclick = () => { api.model_download(x.dataset.mdl); toast(t('home.model.started'), { kind: 'info' }); pollNow(); }; });
  $$('[data-mdel]', b).forEach((x) => { x.onclick = async () => { if (await confirmBox(t('set.models.del'), t('set.models.del.d'), t('common.delete'), true)) { S.models = await api.model_delete(x.dataset.mdel); drawSection(); } }; });
  const mc = $('#mcancel'); if (mc) mc.onclick = () => api.model_cancel();
  $('#vocabIn').onchange = async (e) => { const r = await saveSettings({ vocab: e.target.value }); if (r.ok) toast(t('set.vocab.saved'), { kind: 'ok' }); };
  $('#hfe').onchange = (e) => saveSettings({ hf_endpoint: e.target.value.trim() });
}

/* ---------- AI ---------- */
function secAI(b) {
  const s = S.settings, list = S.ai || [], any = list.some((p) => p.has_key && p.enabled);
  b.innerHTML = `<div class="banner ${any ? 'info' : 'warn'}">${ic(any ? 'check' : 'key')}<div class="grow"><b>${esc(any ? t('ai.ok') : t('ai.none'))}</b><div class="muted">${esc(t('ai.intro'))}</div></div></div>
    ${card(t('set.ai.reply'), t('set.ai.reply.d'), row(t('opt.reply'), '', `<button class="btn" id="rLang">${ic('chat')}${esc(s.reply_language ? langName(s.reply_language) : t('lang.same'))}${ic('down')}</button>`))}
    <section class="card set-card"><h3>${esc(t('ai.providers'))}</h3><p>${esc(t('ai.order.d'))}</p><div style="display:grid;gap:12px" id="provList">${list.map((p, i) => provHtml(p, i, list.length)).join('')}</div></section>`;
  $('#rLang').onclick = (e) => pickLanguage(e.currentTarget, { value: s.reply_language, allowAuto: true, autoValue: '', autoLabel: t('lang.same'), onPick: async (c) => { await saveSettings({ reply_language: c }); resetHomeOpts(); drawSection(); } });
  list.forEach((p, i) => bindProv(p, i, list));
}
function localHtml(p, i, n) {
  return `<div class="prov ${p.enabled ? '' : 'dis'}" data-pid="${p.id}"><div class="prov-head"><b>${esc(p.name)}</b><span class="badge ok">${esc(t('ai.free'))}</span>${p.has_key ? `<span class="badge ok">${ic('check')}${esc(t('ai.local.on'))}</span>` : ''}<span class="grow"></span>
      <button class="btn sm icon ghost" data-mv="-1" ${i === 0 ? 'disabled' : ''} aria-label="${esc(t('ai.up'))}">${ic('up')}</button><button class="btn sm icon ghost" data-mv="1" ${i === n - 1 ? 'disabled' : ''} aria-label="${esc(t('ai.down'))}">${ic('down')}</button>
      <label class="switch" title="${esc(t('ai.enabled'))}"><input type="checkbox" data-en ${p.enabled ? 'checked' : ''}><i></i></label></div>
    <p class="muted" style="margin:6px 0 10px">${esc(t('ai.local.d'))}</p>
    <div class="prov-grid"><label class="fld full" style="display:grid;gap:5px"><span class="faint">${esc(t('ai.model'))}</span><div style="display:flex;gap:8px"><input class="input grow" data-model value="${esc(p.model || '')}" list="dl_${p.id}" spellcheck="false" dir="ltr"><datalist id="dl_${p.id}">${(ST.aiModels[p.id] || []).map((m) => `<option value="${esc(m)}">`).join('')}</datalist></div></label></div>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button class="btn primary sm" data-find>${ic('search')}${esc(t('ai.local.find'))}</button><button class="btn sm" data-save>${esc(t('common.save'))}</button><button class="btn sm" data-test ${p.has_key ? '' : 'disabled'}>${ic('bolt')}${esc(t('ai.test'))}</button>${p.key_url ? `<button class="btn ghost sm" data-getkey>${ic('external')}${esc(t('ai.local.get'))}</button>` : ''}<span class="res" data-res></span></div></div>`;
}
function provHtml(p, i, n) {
  if (p.local) return localHtml(p, i, n);
  const free = p.free ? `<span class="badge ok">${esc(t('ai.free'))}</span>` : '';
  return `<div class="prov ${p.enabled ? '' : 'dis'}" data-pid="${p.id}"><div class="prov-head"><b>${esc(p.name)}</b>${free}${p.has_key ? `<span class="badge ok">${ic('check')}${esc(t('ai.keyset'))}</span>` : ''}<span class="grow"></span>
      <button class="btn sm icon ghost" data-mv="-1" ${i === 0 ? 'disabled' : ''} aria-label="${esc(t('ai.up'))}">${ic('up')}</button><button class="btn sm icon ghost" data-mv="1" ${i === n - 1 ? 'disabled' : ''} aria-label="${esc(t('ai.down'))}">${ic('down')}</button>
      <label class="switch" title="${esc(t('ai.enabled'))}"><input type="checkbox" data-en ${p.enabled ? 'checked' : ''}><i></i></label></div>
    <div class="prov-grid"><label class="fld full" style="display:grid;gap:5px"><span class="faint">${esc(t('ai.key'))}</span><div style="display:flex;gap:8px"><input class="input grow" type="password" data-key placeholder="${esc(p.has_key ? '••••••••••••' : t('ai.key.ph'))}" autocomplete="off" spellcheck="false" dir="ltr">${p.key_url ? `<button class="btn" data-getkey>${ic('external')}${esc(t('ai.getkey'))}</button>` : ''}</div></label>
      ${p.custom ? `<label class="fld full" style="display:grid;gap:5px"><span class="faint">${esc(t('ai.base'))}</span><input class="input" data-base value="${esc(p.base || '')}" placeholder="https://api.example.com/v1" dir="ltr"></label>` : ''}
      <label class="fld full" style="display:grid;gap:5px"><span class="faint">${esc(t('ai.model'))}</span><div style="display:flex;gap:8px"><input class="input grow" data-model value="${esc(p.model || '')}" list="dl_${p.id}" spellcheck="false" dir="ltr"><datalist id="dl_${p.id}">${(ST.aiModels[p.id] || []).map((m) => `<option value="${esc(m)}">`).join('')}</datalist><button class="btn" data-list ${p.has_key ? '' : 'disabled'}>${esc(t('ai.listmodels'))}</button></div></label></div>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button class="btn primary sm" data-save>${esc(t('common.save'))}</button><button class="btn sm" data-test ${p.has_key ? '' : 'disabled'}>${ic('bolt')}${esc(t('ai.test'))}</button><span class="res" data-res></span></div></div>`;
}
function bindProv(p, i, list) {
  const el = $(`.prov[data-pid="${p.id}"]`); if (!el) return;
  const res = $('[data-res]', el);
  if (p.local) {
    $$('[data-mv]', el).forEach((b) => { b.onclick = async () => { const ids = list.map((x) => x.id), d = +b.dataset.mv, j = i + d; [ids[i], ids[j]] = [ids[j], ids[i]]; S.ai = await api.ai_set_order(ids); drawSection(); }; });
    $('[data-en]', el).onchange = async (e) => { S.ai = await api.ai_save(p.id, { enabled: e.target.checked }); drawSection(); };
    const gk0 = $('[data-getkey]', el); if (gk0) gk0.onclick = () => api.open_url(p.key_url);
    $('[data-save]', el).onclick = async () => { S.ai = await api.ai_save(p.id, { model: $('[data-model]', el).value }); S.boot.ai = S.ai; toast(t('toast.saved'), { kind: 'ok' }); drawSection(); };
    $('[data-find]', el).onclick = async () => {
      res.innerHTML = ic('refresh', 'spin');
      const r = await api.ai_detect_local(); S.ai = r.ai; S.boot.ai = r.ai;
      const me = (r.found || []).find((x) => x.id === p.id) || {};
      ST.aiModels[p.id] = me.models || [];
      toast(me.found ? t('ai.local.found', { name: p.name, n: (me.models || []).length }) : t('ai.local.none'), { kind: me.found ? 'ok' : 'info' });
      drawSection();
    };
    $('[data-test]', el).onclick = async () => { res.innerHTML = `${ic('refresh', 'spin')} ${esc(t('ai.testing'))}`; const r = await api.ai_test(p.id); res.style.color = r.ok ? 'var(--ok)' : 'var(--bad)'; res.textContent = r.ok ? t('ai.test.ok') : tOr('err.' + r.code + '.title', r.message); };
    return;
  }
  $$('[data-mv]', el).forEach((b) => { b.onclick = async () => { const ids = list.map((x) => x.id), d = +b.dataset.mv, j = i + d; [ids[i], ids[j]] = [ids[j], ids[i]]; S.ai = await api.ai_set_order(ids); drawSection(); }; });
  $('[data-en]', el).onchange = async (e) => { S.ai = await api.ai_save(p.id, { enabled: e.target.checked }); drawSection(); };
  const gk = $('[data-getkey]', el); if (gk) gk.onclick = () => api.open_url(p.key_url);
  const save = async () => {
    const d = { model: $('[data-model]', el).value };
    const k = $('[data-key]', el).value.trim(); if (k) d.key = k;
    const bs = $('[data-base]', el); if (bs) d.base = bs.value;
    S.ai = await api.ai_save(p.id, d); S.boot.ai = S.ai; toast(t('toast.saved'), { kind: 'ok' }); drawSection();
  };
  $('[data-save]', el).onclick = save;
  $('[data-list]', el).onclick = async () => { res.innerHTML = ic('refresh', 'spin'); const m = await api.ai_models(p.id); ST.aiModels[p.id] = m; res.textContent = m.length ? t('ai.models.n', { n: m.length }) : t('ai.models.none'); res.className = 'res ' + (m.length ? '' : 'muted'); const dl = $(`#dl_${p.id}`); dl.innerHTML = m.map((x) => `<option value="${esc(x)}">`).join(''); };
  $('[data-test]', el).onclick = async () => {
    const k = $('[data-key]', el).value.trim(); if (k) await save();
    const el2 = $(`.prov[data-pid="${p.id}"]`), r2 = $('[data-res]', el2); r2.innerHTML = `${ic('refresh', 'spin')} ${esc(t('ai.testing'))}`;
    const r = await api.ai_test(p.id);
    r2.style.color = r.ok ? 'var(--ok)' : 'var(--bad)'; r2.textContent = r.ok ? t('ai.test.ok') : tOr('err.' + r.code + '.title', r.message);
    if (!r.ok && r.message) r2.title = r.message;
  };
}

/* ---------- Network ---------- */
const BROWSERS = ['firefox', 'chrome', 'edge', 'brave', 'opera', 'vivaldi', 'chromium'];
function secNetwork(b) {
  const s = S.settings;
  b.innerHTML = card(t('set.proxy'), t('set.proxy.d'), row(t('set.proxy.addr'), t('set.proxy.hint'), `<input class="input" id="proxy" placeholder="http://127.0.0.1:10809" value="${esc(s.proxy || '')}" spellcheck="false" dir="ltr">`, true))
    + card(t('set.cookies'), t('set.cookies.d'), [
      row(t('set.cookies.browser'), t('set.cookies.browser.d'), `<select class="select" id="cb"><option value="">${esc(t('set.cookies.none'))}</option>${BROWSERS.map((x) => `<option value="${x}" ${s.cookies_browser === x ? 'selected' : ''}>${x[0].toUpperCase() + x.slice(1)}</option>`).join('')}</select>`),
      row(t('set.cookies.file'), s.cookies_file || t('set.cookies.file.d'), `<button class="btn" id="cfPick">${ic('file')}${esc(t('set.cookies.pick'))}</button>${s.cookies_file ? `<button class="btn ghost" id="cfClear">${esc(t('common.remove'))}</button>` : ''}`),
    ].join('') + `<div class="note">${ic('shield')}<span>${esc(t('set.cookies.safe'))}</span></div>`);
  $('#proxy').onchange = (e) => saveSettings({ proxy: e.target.value.trim() });
  $('#cb').onchange = (e) => saveSettings({ cookies_browser: e.target.value });
  $('#cfPick').onclick = async () => { const f = await api.pick_cookies_file(); if (f) { await saveSettings({ cookies_file: f }); drawSection(); } };
  const cc = $('#cfClear'); if (cc) cc.onclick = async () => { await saveSettings({ cookies_file: '' }); drawSection(); };
}

/* ---------- Updates ---------- */
function secUpdates(b) {
  const u = S.update || {}, cur = u.current || {}, rel = u.release;
  const status = !u.configured ? ['info', t('upd.notconfigured')] : u.locked ? ['bad', t('upd.locked')] : u.required ? ['warn', t('upd.required', { n: u.days_left })] : u.available ? ['info', t('upd.available')] : ['ok', t('upd.uptodate')];
  const task = S.updateTask || {};
  b.innerHTML = `<div class="banner ${status[0] === 'ok' ? 'info' : status[0]}">${ic(status[0] === 'ok' ? 'check' : status[0] === 'bad' ? 'lock' : 'upcircle')}<div class="grow"><b>${esc(status[1])}</b>${u.last_ok ? `<div class="muted">${esc(t('upd.last', { when: new Date(u.last_ok * 1000).toLocaleString(S.lang) }))}</div>` : ''}${u.error && u.configured ? `<div class="muted">${esc(t('upd.err'))}</div>` : ''}</div>
      ${u.available ? `<button class="btn primary" id="updNow">${ic('download')}${esc(t('upd.now'))}</button>` : ''}<button class="btn" id="updCheck">${ic('refresh')}${esc(t('upd.check'))}</button></div>
    ${task.state === 'running' ? `<div class="card"><div class="progress live"><i style="width:${task.total ? Math.round(100 * task.done / task.total) : 0}%"></i></div><div class="faint" style="margin-top:8px">${esc(t('upd.installing'))}</div></div>` : ''}
    ${rel && rel.title ? `<section class="card set-card"><h3>${esc(rel.title)} <span class="faint">${esc(rel.version || '')}</span></h3>${rel.why ? `<p>${esc(rel.why)}</p>` : ''}${notesHtml(rel.notes)}</section>` : ''}
    ${card(t('upd.versions'), '', `<dl class="kv"><dt>Zimo Scribe</dt><dd>${esc(cur.app || '')}</dd><dt>${esc(t('upd.shell'))}</dt><dd>${esc(cur.shell || '')}</dd><dt>${esc(t('upd.engine'))}</dt><dd>${esc(cur['yt-dlp'] || '')}</dd></dl>`)}
    ${card(t('upd.dl'), t('upd.dl.d'), [
      row(t('upd.dl.now'), t('upd.dl.now.d'), `<button class="btn" id="dlRefresh">${ic('refresh')}${esc(t('upd.dl.btn'))}</button>`),
      row(t('upd.dl.auto'), t('upd.dl.auto.d'), sw('swDlAuto', S.settings.auto_refresh_downloader !== false)),
    ].join(''))}
    ${card(t('upd.options'), '', [
      row(t('upd.auto'), t('upd.auto.d'), sw('swAuto', S.settings.auto_update_engines !== false)),
      row(t('upd.offline'), t('upd.offline.d'), `<button class="btn" id="updFile">${ic('file')}${esc(t('upd.offline.pick'))}</button>`),
      row(t('upd.extra'), t('upd.extra.d'), `<textarea class="input" id="extraUrls" rows="2" placeholder="https://example.com/clipscript/" dir="ltr" spellcheck="false" style="height:auto;padding:10px 12px">${esc((S.settings.extra_update_urls || []).join('\n'))}</textarea>`, true),
    ].join(''))}`;
  const nb = $('#updNow'); if (nb) nb.onclick = () => showUpdateDialog(true);
  $('#updCheck').onclick = async (e) => { const bt = e.currentTarget; bt.disabled = true; bt.innerHTML = ic('refresh', 'spin') + esc(t('upd.checking')); S.update = await api.update_check(); drawSection(); if (!S.update.available) toast(S.update.error ? t('upd.err') : t('upd.uptodate'), { kind: S.update.error ? 'bad' : 'ok' }); updatePill(); };
  bindSw('swAuto', 'auto_update_engines'); bindSw('swDlAuto', 'auto_refresh_downloader');
  $('#dlRefresh').onclick = async (e) => {
    const bt = e.currentTarget; bt.disabled = true; bt.innerHTML = ic('refresh', 'spin') + esc(t('upd.dl.running'));
    const r = await api.engine_refresh();
    if (r.installed && S.update && S.update.current) S.update.current['yt-dlp'] = r.to;
    drawSection();
    toast(r.installed ? t('upd.dl.ok', { v: r.to }) : r.ok ? t('upd.dl.same') : t('upd.dl.fail'), { kind: r.ok ? 'ok' : 'bad' });
  };
  $('#updFile').onclick = async () => { const p = await api.update_pick_file(); if (!p) return; const r = await api.update_install_file(p); if (r.ok) { toast(t('upd.offline.ok'), { kind: 'ok' }); S.update = await api.update_check(); drawSection(); updatePill(); if (S.update.restart_pending) showRestartDialog(); } else toast(r.error || t('upd.offline.bad'), { kind: 'bad' }); };
  $('#extraUrls').onchange = (e) => saveSettings({ extra_update_urls: e.target.value.split(/\s+/).filter((x) => /^https:\/\//.test(x)) });
}
function notesHtml(notes) {
  const l = Array.isArray(notes) ? notes : (notes && (notes[S.lang] || notes.en)) || [];
  if (!l.length) return '';
  return `<div class="notes"><ul>${l.map((n) => typeof n === 'string' ? `<li>${ic('check')}<div><b>${esc(n)}</b></div></li>` : `<li>${ic('check')}<div><b>${esc(n.title || n.t || '')}</b><span>${esc(n.body || n.text || n.d || '')}</span></div></li>`).join('')}</ul></div>`;
}

/* ---------- About ---------- */
function secAbout(b) {
  const v = S.boot || {}, cur = (S.update && S.update.current) || {};
  b.innerHTML = `<section class="card" style="display:flex;gap:18px;align-items:center;flex-wrap:wrap">${mascot()}<div class="grow" style="min-width:220px"><h2>Zimo Scribe</h2><p class="muted">${esc(t('about.tag'))}</p><p class="faint" style="margin-top:6px">${esc(t('about.version', { v: v.version || '' }))}${S.demo && !/[?&]shots/.test(location.search) ? ' · demo' : ''}</p></div></section>
    ${card(t('about.privacy'), '', `<div class="notes"><ul>${['p1', 'p2', 'p3', 'p4'].map((k) => `<li>${ic('shield')}<div><b>${esc(t('about.' + k + '.t'))}</b><span>${esc(t('about.' + k + '.d'))}</span></div></li>`).join('')}</ul></div>`)}
    ${card(t('about.keys'), '', `<dl class="kv">${[['Ctrl+V', t('sc.paste')], ['Ctrl+Enter', t('sc.start')], ['Ctrl+F', t('sc.find')], ['Ctrl+S', t('sc.save')], ['Ctrl+Z / Ctrl+Y', t('sc.undo')], ['Ctrl+Space', t('sc.play')], ['Ctrl+[ / Ctrl+]', t('sc.skip')], ['Enter / Backspace', t('sc.split')], ['Ctrl+L', t('sc.lib')], ['Ctrl+,', t('sc.settings')], ['F1', t('sc.help')]].map(([k, d]) => `<dt><span class="kbd">${esc(k)}</span></dt><dd>${esc(d)}</dd>`).join('')}</dl>`)}
    ${card(t('about.help'), t('about.help.d'), `<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn" id="abDiag">${ic('copy')}${esc(t('about.diag'))}</button><button class="btn" id="abLogs">${ic('folder')}${esc(t('about.logs'))}</button><button class="btn" id="abWelcome">${ic('heart')}${esc(t('about.welcome'))}</button></div>`)}`;
  $('#abDiag').onclick = async () => copyText(await api.diagnostics(), t('about.diag.done'));
  $('#abLogs').onclick = () => api.open_logs();
  $('#abWelcome').onclick = () => showWelcome();
}

/* ---------- Dictation (global hotkey) ---------- */
function comboFromEvent(e) {
  const k = e.key; if (['Control', 'Alt', 'Shift', 'Meta'].includes(k)) return '';
  const mods = [e.ctrlKey && 'ctrl', e.altKey && 'alt', e.shiftKey && 'shift', e.metaKey && 'win'].filter(Boolean);
  let key = k === ' ' ? 'space' : /^F\d{1,2}$/.test(k) ? k.toLowerCase() : /^[a-z0-9]$/i.test(k) ? k.toLowerCase() : '';
  return key && mods.length ? mods.concat(key).join('+') : '';
}
async function secDictation(b) {
  const s = S.settings;
  let d = { supported: true, state: 'idle', hotkey: '', error: '', hotkey_ok: false }; try { d = await api.dictation_state(); } catch (e) { /* ignore */ }
  if (S.view !== 'settings' || ST.sec !== 'dictation') return;
  const hk = (s.dictation_hotkey || 'ctrl+alt+space');
  let devs = []; try { const r = await api.record_devices(); devs = r.devices || []; } catch (e) { /* ignore */ }
  const dsel = `<select class="select" id="dictDev"><option value="">${esc(t('dict.dev.auto'))}</option>${devs.map((x) => `<option value="${esc(x.id)}" ${s.dictation_device === x.id ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select>`;
  const err = d.error ? tOr('dict.err.' + d.error, d.error) : '';
  b.innerHTML = card(t('dict.title'), t('dict.d'), [
    d.supported ? '' : `<div class="note">${ic('alert')}<span>${esc(t('dict.err.unsupported'))}</span></div>`,
    row(t('dict.on'), t(S.boot.background ? 'dict.on.d' : 'dict.on.d.old'), sw('swDict', !!s.dictation_on)),
    row(t('dict.key'), t('dict.key.d'), `<input class="input" id="dictKey" readonly dir="ltr" value="${esc(hk)}" style="width:190px;text-align:center" placeholder="${esc(t('dict.key.ph'))}">`),
    row(t('dict.mode'), t('dict.mode.' + (s.dictation_mode === 'hold' ? 'hold' : 'toggle') + '.d'), segHtml('dictMode', [['toggle', t('dict.mode.toggle')], ['hold', t('dict.mode.hold')]], s.dictation_mode === 'hold' ? 'hold' : 'toggle')),
    row(t('dict.dev'), t('dict.dev.d'), dsel),
    row(t('dict.tidy'), t('dict.tidy.d'), sw('swDictTidy', s.dictation_tidy !== false)),
    row(t('dict.fixes'), t('dict.fixes.d'), `<textarea class="input" id="dictFixes" rows="4" spellcheck="false" dir="auto" placeholder="${esc(t('dict.fixes.ph'))}">${esc(s.dictation_fixes || '')}</textarea>`, true),
    row(t('dict.acc'), t('dict.acc.d'), segHtml('dictQ', ['fast', 'balanced', 'best'].map((q) => [q, t('q.' + q)]), s.dictation_quality || 'fast')),
    row(t('dict.ai'), t('dict.ai.d'), sw('swDictAi', !!s.dictation_ai)),
    `<div class="srow2"><div class="lbl"><span id="dictNote" class="faint" style="display:flex;gap:7px;align-items:center">${ic(err ? 'alert' : 'info')}<span>${esc(err || t('dict.note'))}</span></span></div>
      <div class="ctl"><button class="btn" id="dictTest">${ic('mic')}${esc(t('dict.test'))}</button></div></div>`,
  ].join(''));
  bindSw('swDict', 'dictation_on', () => setTimeout(drawSection, 400));
  bindSw('swDictAi', 'dictation_ai', null); bindSw('swDictTidy', 'dictation_tidy', null);
  const df = $('#dictFixes'); if (df) df.onchange = () => saveSettings({ dictation_fixes: df.value });
  const dd = $('#dictDev'); if (dd) dd.onchange = () => saveSettings({ dictation_device: dd.value });
  bindSeg('dictQ', (v) => saveSettings({ dictation_quality: v }));
  bindSeg('dictMode', async (v) => { await saveSettings({ dictation_mode: v }); setTimeout(drawSection, 200); });
  const k = $('#dictKey'); if (k) {
    k.onkeydown = async (e) => { e.preventDefault(); const c = comboFromEvent(e); if (!c) return; k.value = c; await saveSettings({ dictation_hotkey: c }); setTimeout(drawSection, 400); };
    k.onfocus = () => { k.select(); k.dataset.old = k.value; k.value = t('dict.key.press'); }; k.onblur = () => { if (k.value === t('dict.key.press')) k.value = k.dataset.old || hk; };
  }
  const test = $('#dictTest'); if (test) test.onclick = async () => {
    const r = await api.dictation_toggle();
    const note = $('#dictNote span'); const btn = $('#dictTest');
    const paint = (st) => { if (btn) btn.lastChild.textContent = t(st === 'listening' ? 'dict.test.stop' : 'dict.test'); if (note) note.textContent = st === 'idle' ? t('dict.note') : t('dict.state.' + st); };
    if (r && r.ok === false && r.error) { if (note) note.textContent = tOr('dict.err.' + r.error, r.error); return; }
    let n = 0;
    const tick = async () => {
      if (S.view !== 'settings' || ST.sec !== 'dictation' || ++n > 200) return;
      const x = await api.dictation_state(); paint(x.state);
      if (x.state !== 'idle' || n < 2) setTimeout(tick, 700); else if (note) note.textContent = x.error ? tOr('dict.err.' + x.error, x.error) : (x.last ? t('dict.heard') + ' ' + x.last : t('dict.err.nothing'));
    };
    tick();
  };
}
