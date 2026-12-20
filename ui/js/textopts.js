'use strict';
/* Settings > General: text and subtitle options, and hiding private details in exports. */

const REDACT_KINDS = ['email', 'phone', 'card', 'iban', 'url', 'ip'];

/* ----- Settings > General: text and subtitles, private details ----- */
function textCards() {
  const s = S.settings, kinds = new Set(s.redact_kinds || []);
  return card(t('set.text'), '', [
    row(t('set.fapolish'), t('set.fapolish.d'), sw('swFa', s.fa_polish !== false)),
    row(t('set.digits'), t('set.digits.d'), segHtml('digSeg', [['keep', t('set.digits.keep')], ['fa', '۱۲۳'], ['en', '123']], s.fa_digits || 'keep')),
    row(t('set.layout'), t('layout.' + (s.sub_layout || 'standard') + '.d'), segHtml('layoutSeg', ['standard', 'social', 'wide'].map((k) => [k, t('layout.' + k)]), s.sub_layout || 'standard')),
  ].join('')) + card(t('set.hide'), t('set.hide.d'), [
    row(t('set.hide.kinds'), '', `<div class="chips" id="redKinds">${REDACT_KINDS.map((k) => `<label class="chipbtn ${kinds.has(k) ? 'on' : ''}" style="cursor:pointer"><input type="checkbox" data-rk="${k}" ${kinds.has(k) ? 'checked' : ''} style="display:none">${esc(t('red.' + k))}</label>`).join('')}</div>`, true),
    row(t('set.hide.words'), t('set.hide.words.d'), `<textarea class="input" id="redWords" rows="2" spellcheck="false" dir="auto">${esc(s.redact_words || '')}</textarea>`, true),
  ].join(''));
}
function bindTextCards() {
  bindSw('swFa', 'fa_polish');
  bindSeg('digSeg', (v) => saveSettings({ fa_digits: v }));
  bindSeg('layoutSeg', async (v) => { await saveSettings({ sub_layout: v }); drawSection(); });
  $$('[data-rk]').forEach((x) => { x.onchange = async () => { x.parentElement.classList.toggle('on', x.checked); await saveSettings({ redact_kinds: $$('[data-rk]').filter((y) => y.checked).map((y) => y.dataset.rk) }); }; });
  const w = $('#redWords'); if (w) w.onchange = () => saveSettings({ redact_words: w.value });
}
