'use strict';
/* Record from a microphone (or any input Windows offers, e.g. "Stereo Mix"), then send it straight to transcription. */

const R = { devices: [], supported: null, timer: null, quietFor: 0 };

async function loadRecorderInfo() {
  try { const r = await api.record_devices(); R.supported = !!r.supported; R.devices = r.devices || []; } catch (e) { R.supported = false; R.devices = []; }
  return R;
}
const fmtClock = (s) => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60; return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(x).padStart(2, '0'); };

async function openRecorder() {
  await loadRecorderInfo();
  const body = document.createElement('div');
  let recording = false, starting = false, modal = null;
  const choice = () => (S.settings.record_device && R.devices.some((d) => d.id === S.settings.record_device)) ? S.settings.record_device : (R.devices[0] || {}).id || '';

  const idle = () => {
    if (!R.supported) { body.innerHTML = `<div class="banner warn">${ic('alert')}<div class="grow">${esc(t('rec.unsupported'))}</div></div>`; return; }
    if (!R.devices.length) {
      body.innerHTML = `<div class="rec-empty">${ic('mic')}<b>${esc(t('rec.none'))}</b><span class="muted">${esc(t('rec.none.d'))}</span><button class="btn" id="recRef">${ic('refresh')}${esc(t('rec.refresh'))}</button></div>`;
      $('#recRef', body).onclick = async () => { await loadRecorderInfo(); idle(); };
      return;
    }
    const cur = choice();
    body.innerHTML = `<div class="rec">
      <label class="fld" style="display:grid;gap:6px"><span>${esc(t('rec.device'))}</span>
        <span style="display:flex;gap:8px"><select class="select grow" id="recDev" style="flex:1;min-width:0">${R.devices.map((d) => `<option value="${esc(d.id)}" ${d.id === cur ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}</select>
        <button class="btn icon" id="recRef" aria-label="${esc(t('rec.refresh'))}" title="${esc(t('rec.refresh'))}">${ic('refresh')}</button></span></label>
      <div class="rec-stage"><button class="rec-btn" id="recGo" aria-label="${esc(t('rec.start'))}"><i></i></button><div class="rec-time" id="recTime">0:00</div></div>
      <div class="meter" aria-label="${esc(t('rec.level'))}"><i id="recLvl"></i></div>
      <p class="faint rec-note">${esc(t('rec.keep'))}</p>
      <details class="rec-tip"><summary>${esc(t('rec.tip.t'))}</summary><p>${esc(t('rec.tip'))}</p></details></div>`;
    $('#recRef', body).onclick = async () => { await loadRecorderInfo(); idle(); };
    $('#recDev', body).onchange = (e) => { S.settings.record_device = e.target.value; api.settings_set({ record_device: e.target.value }); };
    $('#recGo', body).onclick = begin;
    foot(false);
  };
  const foot = (rec) => {
    const f = $('.modal-foot', modal.el); if (!f) return; f.innerHTML = '';
    const add = (label, kind, fn, id) => { const b = document.createElement('button'); b.className = 'btn ' + kind; b.textContent = label; b.onclick = fn; if (id) b.id = id; f.appendChild(b); };
    if (rec) { add(t('rec.discard'), 'ghost', () => finish(false), 'recDiscard'); add(t('rec.stop'), 'primary', () => finish(true), 'recStop'); }
    else add(t('common.close'), 'ghost', () => modal.close());
  };
  const begin = async () => {
    if (starting) return; starting = true;
    const dev = $('#recDev', body).value;
    const r = await api.record_start(dev); starting = false;
    if (!r.ok) { body.insertAdjacentHTML('afterbegin', `<div style="margin-bottom:12px">${errorBox(r.error)}</div>`); return; }
    recording = true; R.quietFor = 0;
    const go = $('#recGo', body); go.classList.add('on'); go.setAttribute('aria-label', t('rec.stop')); go.onclick = () => finish(true);
    $('#recDev', body).disabled = true; $('#recRef', body).disabled = true;
    modal.locked = true; const x = $('[data-close]', modal.el); if (x) x.style.visibility = 'hidden';
    foot(true); modal.el.classList.add('is-rec');
    R.timer = setInterval(tick, 160); tick();
  };
  const tick = async () => {
    let st; try { st = await api.record_state(); } catch (e) { return; }
    const tm = $('#recTime', body); if (!tm) return;
    tm.textContent = fmtClock(st.seconds);
    const lvl = $('#recLvl', body); if (lvl) lvl.style.width = Math.max(0, Math.min(100, (st.level + 60) / 60 * 100)) + '%';
    if (st.recording && st.level < -65) R.quietFor += 0.16; else R.quietFor = 0;
    let q = $('#recQuiet', body);
    if (R.quietFor > 4 && !q) body.insertAdjacentHTML('beforeend', `<div class="banner warn" id="recQuiet" style="margin-top:12px">${ic('alert')}<div class="grow">${esc(t('rec.quiet'))}</div></div>`);
    else if (R.quietFor === 0 && q) q.remove();
    if (!st.recording && recording) { clearInterval(R.timer); recording = false; modal.locked = false; body.insertAdjacentHTML('afterbegin', `<div style="margin-bottom:12px">${errorBox({ code: 'unknown', details: st.error || '' })}</div>`); foot(false); }
  };
  const finish = async (send) => {
    clearInterval(R.timer); recording = false;
    const o = homeOpts();
    const options = { lang: o.lang, quality: o.quality, source: 'whisper', extras: o.extras, translate_to: o.translate_to, keep_audio: true, reply_language: o.reply_language, speakers: o.speakers || 0, clean_audio: !!o.clean_audio };
    const r = await api.record_stop(send, options);
    modal.locked = false; modal.close();
    if (send && r.ok) { toast(t('rec.sent'), { kind: 'ok' }); if (S.view !== 'home') go('#/home'); pollNow(); }
    else if (send && !r.ok) toast(tOr('err.' + r.error.code + '.title', r.error.title), { kind: 'bad' });
    else toast(t('rec.discarded'), { kind: 'info' });
  };
  modal = openModal({ title: t('rec.title'), body, focus: false, foot: [{ label: t('common.close'), kind: 'ghost' }], onClose: () => { clearInterval(R.timer); if (recording) { api.record_stop(false, {}); recording = false; } } });
  idle();
}
