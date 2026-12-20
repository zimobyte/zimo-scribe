'use strict';
/* First-run welcome (4 short steps) and the keyboard-shortcut sheet. */

const WZ = { step: 0, q: 'balanced', modal: null };

function showWelcome() {
  WZ.step = 0; WZ.q = S.settings.quality || 'balanced';
  const body = document.createElement('div');
  const m = WZ.modal = openModal({ title: '', hero: mascot(), body, wide: true, locked: false, focus: false, onClose: () => { WZ.modal = null; if (!S.settings.welcome_done) saveSettings({ welcome_done: true }); } });
  $('.modal-head', m.el).style.display = 'none';
  drawWelcome();
}
function drawWelcome() {
  const m = WZ.modal; if (!m) return; const body = m.body, n = 4;
  const dots = `<div class="wiz-steps">${Array.from({ length: n }, (_, i) => `<i class="${i <= WZ.step ? 'on' : ''}"></i>`).join('')}</div>`;
  let html = '', foot = '';
  if (WZ.step === 0) {
    html = `<div style="text-align:center"><h2 style="font-size:24px">${esc(t('wz.1.t'))}</h2><p class="muted" style="margin-top:6px">${esc(t('wz.1.d'))}</p></div>
      <div class="notes"><ul>${['a', 'b', 'c'].map((k) => `<li>${ic('check')}<div><b>${esc(t('wz.1.' + k + '.t'))}</b><span>${esc(t('wz.1.' + k + '.d'))}</span></div></li>`).join('')}</ul></div>`;
  } else if (WZ.step === 1) {
    html = `<h2 style="text-align:center">${esc(t('wz.2.t'))}</h2><p class="muted" style="text-align:center;margin:4px 0 14px">${esc(t('wz.2.d'))}</p>
      <div style="display:grid;gap:14px;max-width:420px;margin:0 auto"><label style="display:grid;gap:6px"><span class="faint">${esc(t('set.lang'))}</span><select class="select" id="wzLang">${UI_LANGS().map(([c, nm]) => `<option value="${c}" ${S.lang === c ? 'selected' : ''}>${esc(nm)}</option>`).join('')}</select></label>
      <div style="display:grid;gap:6px"><span class="faint">${esc(t('set.theme'))}</span>${segHtml('wzTheme', [['system', t('set.theme.system')], ['light', t('set.theme.light')], ['dark', t('set.theme.dark')]], S.settings.theme || 'system')}</div></div>`;
  } else if (WZ.step === 2) {
    const dl = S.modelDl || {};
    html = `<h2 style="text-align:center">${esc(t('wz.3.t'))}</h2><p class="muted" style="text-align:center;margin:4px 0">${esc(t('wz.3.d'))}</p>
      <div class="qopts">${['fast', 'balanced', 'best'].map((q) => { const mi = (S.models || []).find((x) => x.key === q) || { mb: 0 };
        return `<button class="qopt ${WZ.q === q ? 'on' : ''}" data-q="${q}"><div><b>${esc(t('q.' + q))}</b><span>${esc(t('model.' + q + '.d'))} · ${mi.mb} MB</span></div>${q === 'balanced' ? `<span class="badge ok rec">${esc(t('wz.recommended'))}</span>` : ''}</button>`; }).join('')}</div>
      <div class="faint" style="text-align:center">${esc(t('wz.3.note'))}</div>${dl.state === 'running' ? `<div class="progress live" style="margin-top:12px"><i style="width:${dl.pct || 0}%"></i></div>` : ''}`;
  } else {
    html = `<h2 style="text-align:center">${esc(t('wz.4.t'))}</h2><p class="muted" style="text-align:center;margin:4px 0 14px">${esc(t('wz.4.d'))}</p>
      <div style="display:grid;gap:10px;max-width:460px;margin:0 auto"><button class="btn" id="wzGetKey">${ic('external')}${esc(t('wz.4.get'))}</button>
      <input class="input" id="wzKey" type="password" placeholder="${esc(t('ai.key.ph'))}" autocomplete="off" spellcheck="false" dir="ltr"><span class="faint">${esc(t('wz.4.note'))}</span></div>`;
  }
  const last = WZ.step === n - 1;
  body.innerHTML = `${dots}${html}<div style="display:flex;gap:10px;justify-content:space-between;margin-top:20px;flex-wrap:wrap"><div>${WZ.step ? `<button class="btn ghost" id="wzBack">${esc(t('common.back'))}</button>` : `<button class="btn ghost" id="wzSkip">${esc(t('wz.skip'))}</button>`}</div>
      <div style="display:flex;gap:8px">${last ? `<button class="btn ghost" id="wzNoKey">${esc(t('wz.later'))}</button>` : ''}<button class="btn primary lg" id="wzNext">${esc(last ? t('wz.done') : t('wz.next'))}${last ? ic('check') : ic('right', 'flip')}</button></div></div>`;
  $('#wzSkip') && ($('#wzSkip').onclick = finishWelcome);
  $('#wzBack') && ($('#wzBack').onclick = () => { WZ.step--; drawWelcome(); });
  $('#wzNoKey') && ($('#wzNoKey').onclick = finishWelcome);
  $('#wzNext').onclick = async () => {
    if (WZ.step === 2) { await saveSettings({ quality: WZ.q }); resetHomeOpts(); const mi = (S.models || []).find((x) => x.key === WZ.q); if (mi && !mi.ready) api.model_download(WZ.q); }
    if (last) { const k = $('#wzKey').value.trim(); if (k) { S.ai = await api.ai_save('gemini', { key: k }); toast(t('toast.saved'), { kind: 'ok' }); } finishWelcome(); return; }
    WZ.step++; drawWelcome();
  };
  const L = $('#wzLang'); if (L) L.onchange = async (e) => { await saveSettings({ ui_language: e.target.value }); setLang(e.target.value); renderChrome(); drawWelcome(); };
  if ($('#wzTheme')) bindSeg('wzTheme', (v) => saveSettings({ theme: v }));
  $$('[data-q]', body).forEach((b) => { b.onclick = () => { WZ.q = b.dataset.q; drawWelcome(); }; });
  const gk = $('#wzGetKey'); if (gk) gk.onclick = () => api.open_url((S.ai.find((p) => p.id === 'gemini') || {}).key_url || 'https://aistudio.google.com/apikey');
}
async function finishWelcome() {
  await saveSettings({ welcome_done: true });
  if (WZ.modal) { const m = WZ.modal; WZ.modal = null; m.close(); }
  if (S.view !== 'home') go('#/home'); else Views.home.show();
  setTimeout(() => $('#linkIn') && $('#linkIn').focus(), 80);
}

function showShortcuts() {
  const rows = [['Ctrl+V', t('sc.paste')], ['Ctrl+Enter', t('sc.start')], ['Ctrl+F', t('sc.find')], ['Ctrl+S', t('sc.save')], ['Ctrl+Z / Ctrl+Y', t('sc.undo')], ['Ctrl+Space', t('sc.play')], ['F8 / Shift+F8', t('sc.review')], ['Ctrl+[ / Ctrl+]', t('sc.skip')], ['Enter / Backspace', t('sc.split')], ['Ctrl+L', t('sc.lib')], ['Ctrl+,', t('sc.settings')], ['F1', t('sc.help')]];
  openModal({ title: t('about.keys'), body: `<dl class="kv">${rows.map(([k, d]) => `<dt><span class="kbd">${esc(k)}</span></dt><dd>${esc(d)}</dd>`).join('')}</dl>`, foot: [{ label: t('common.close'), kind: 'primary' }] });
}
