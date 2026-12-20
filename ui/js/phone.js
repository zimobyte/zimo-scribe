'use strict';
/* Send audio or video from a phone: scan a QR code, record or pick a file, it appears in the queue. */

async function openPhone() {
  const body = document.createElement('div');
  body.innerHTML = `<div class="ph-wait muted">${ic('refresh', 'spin')} …</div>`;
  let timer = null, seen = 0, closed = false;
  const modal = openModal({ title: t('phone.title'), body, foot: [{ label: t('common.close'), kind: 'primary' }],
    onClose: () => { closed = true; clearInterval(timer); api.phone_stop(); } });
  const r = await api.phone_start();
  if (closed) return;
  if (!r.ok) { body.innerHTML = errorBox(r.error); return; }
  body.innerHTML = `<div class="ph">
    <div class="ph-qr"><svg viewBox="0 0 ${r.side} ${r.side}" role="img" aria-label="${esc(t('phone.qr'))}" shape-rendering="crispEdges"><rect width="${r.side}" height="${r.side}" fill="#fff"/><path d="${r.qr}" fill="#0b0f24"/></svg></div>
    <ol class="ph-steps"><li>${esc(t('phone.s1'))}</li><li>${esc(t('phone.s2'))}</li><li>${esc(t('phone.s3'))}</li></ol></div>
    <div class="ph-url"><code id="phUrl" dir="ltr">${esc(r.url)}</code><button class="btn sm icon" id="phCopy" aria-label="${esc(t('common.copy'))}" title="${esc(t('common.copy'))}">${ic('copy')}</button></div>
    <div id="phGot" class="ph-got" aria-live="polite"></div>
    <p class="faint" style="font-size:12.5px;margin:12px 0 0">${ic('shield')} ${esc(t('phone.safe'))}</p>
    <p class="faint" style="font-size:12.5px;margin:6px 0 0">${ic('info')} ${esc(t('phone.fw'))}</p>`;
  $('#phCopy', body).onclick = () => copyText(r.url);
  timer = setInterval(async () => {
    let st; try { st = await api.phone_state(); } catch (e) { return; }
    const g = $('#phGot', body); if (!g) return;
    if (!st.running && !closed) { g.innerHTML = `<div class="banner warn">${ic('alert')}<div class="grow">${esc(t('phone.ended'))}</div></div>`; clearInterval(timer); return; }
    g.innerHTML = (st.active ? `<div class="muted">${ic('refresh', 'spin')} ${esc(t('phone.receiving'))}</div>` : '') + st.received.slice().reverse().map((x) => `<div class="ph-file">${ic('check')}<span class="grow">${esc(x.name)}</span><span class="faint">${esc(fmtMB(x.size))}</span></div>`).join('');
    if (st.count > seen) { seen = st.count; toast(t('phone.got'), { kind: 'ok' }); }
  }, 900);
}
