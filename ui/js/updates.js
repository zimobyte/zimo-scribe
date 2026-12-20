'use strict';
/* Updates: rail pill, the daily "why this update" dialog, the locked notice, install progress, restart prompt. */

const UP = { modal: null, shownReminder: false, shownLocked: false, installing: false, restartShown: false };

function updateState() {
  const u = S.update || {};
  if (u.locked) return 'locked';
  if (u.required) return 'required';
  if (u.available) return 'available';
  return 'none';
}
function updatePill() {
  const p = $('#upill'); if (!p) return;
  const u = S.update || {}, st = updateState();
  p.className = 'upill ' + (st === 'none' ? 'hidden' : st);
  if (st === 'none' && !u.restart_pending) { p.classList.add('hidden'); return; }
  p.classList.remove('hidden');
  const label = u.restart_pending && st === 'none' ? t('upd.pill.restart') : st === 'locked' ? t('upd.pill.locked') : st === 'required' ? t('upd.pill.required', { n: u.days_left }) : t('upd.pill.available');
  p.title = label; p.setAttribute('aria-label', label);
  p.innerHTML = `${ic(u.restart_pending && st === 'none' ? 'refresh' : st === 'locked' ? 'lock' : 'upcircle')}<span class="t"><b>${esc(label)}</b></span>`;
  p.onclick = () => { if (u.restart_pending && st === 'none') showRestartDialog(); else showUpdateDialog(true); };
}

/* Called after every poll. */
function onUpdateState() {
  updatePill();
  const u = S.update || {}, task = S.updateTask || {};
  if (UP.installing) renderInstallProgress(task);
  if (modalStack.length || S.view === 'item' && false) return;
  if (!UP.installing) {
    if (u.locked && !UP.shownLocked) { UP.shownLocked = true; showUpdateDialog(false); }
    else if (u.reminder_due && !UP.shownReminder && !u.locked) { UP.shownReminder = true; showUpdateDialog(false); }
  }
}

function releaseBody(u) {
  const rel = u.release || {};
  const why = rel.why ? `<p style="margin:2px 0 6px">${esc(rel.why)}</p>` : `<p class="muted">${esc(t('upd.why.default'))}</p>`;
  return `${why}${notesHtml(rel.notes)}`;
}
function countdownHtml(u) {
  if (u.locked) return `<div class="countdown locked"><div class="big">${ic('lock')}</div><div><b>${esc(t('upd.cd.locked.t'))}</b><div class="muted">${esc(t('upd.cd.locked.d'))}</div></div></div>`;
  if (u.required) return `<div class="countdown"><div class="big">${u.days_left}</div><div><b>${esc(t('upd.cd.days', { n: u.days_left }))}</b><div class="muted">${esc(t('upd.cd.d'))}</div></div></div>`;
  return '';
}

function showUpdateDialog(manual) {
  const u = S.update || {};
  if (UP.modal) { try { UP.modal.close(); } catch (e) { /* ignore */ } UP.modal = null; }
  if (!u.available && !u.required && !u.locked) { toast(t('upd.uptodate'), { kind: 'ok' }); return; }
  const rel = u.release || {};
  const title = u.locked ? t('upd.dlg.locked') : (rel.title || t('upd.dlg.title'));
  const body = document.createElement('div');
  body.innerHTML = `${countdownHtml(u)}${releaseBody(u)}<div class="faint" style="margin-top:8px">${esc(t('upd.dlg.size', { mb: Math.max(1, Math.round(((u.components || []).reduce((a, c) => a + (c.size || 0), 0) + ((u.needs_installer && u.installer) ? u.installer.size || 0 : 0)) / 1e6)) }))}${u.needs_installer ? ' · ' + esc(t('upd.dlg.installer')) : ''}</div><div id="updProg"></div>`;
  const later = { label: u.locked ? t('upd.dlg.continue') : t('upd.dlg.later'), kind: 'ghost', onClick: () => { if (!manual || u.reminder_due) api.update_ack(); } };
  UP.modal = openModal({ title, hero: mascot(), body, wide: true, onClose: () => { UP.modal = null; if (!UP.installing && !manual) api.update_ack(); },
    foot: [later, { id: 'updGo', label: t('upd.now'), icon: 'download', kind: 'primary', keep: true, onClick: () => { startInstall(); return true; } }] });
}
async function startInstall() {
  const ok = await api.update_apply(); if (!ok) { toast(t('upd.err'), { kind: 'bad' }); return; }
  UP.installing = true; const m = UP.modal; if (!m) return;
  const go_ = $('#updGo', m.el); if (go_) go_.disabled = true;
  renderInstallProgress({ state: 'running', done: 0, total: 0 }); pollNow();
}
function renderInstallProgress(task) {
  const box = $('#updProg'); if (!box || !UP.modal) { if (task.state !== 'running') UP.installing = false; return; }
  if (task.state === 'running') {
    const pct = task.total ? Math.round(100 * task.done / task.total) : 0;
    box.innerHTML = `<div style="margin-top:14px"><div class="progress live ${pct ? '' : 'indet'}"><i style="width:${pct}%"></i></div><div class="faint" style="margin-top:6px">${esc(t('upd.installing'))} ${pct ? pct + '%' : ''}</div></div>`;
  } else if (task.state === 'done') {
    UP.installing = false; const r = task.result || {};
    if (r.installer) { box.innerHTML = `<div class="banner info" style="margin-top:14px">${ic('check')}<div class="grow">${esc(t('upd.installer.started'))}</div></div>`; return; }
    UP.modal.close(); UP.modal = null;
    S.update = { ...S.update }; api.update_check().then((u) => { S.update = u; updatePill(); });
    if ((r.installed || []).includes('app') || (S.update && S.update.restart_pending)) showRestartDialog(); else toast(t('upd.done'), { kind: 'ok' });
  } else if (task.state === 'error') {
    UP.installing = false; const g = $('#updGo', UP.modal.el); if (g) { g.disabled = false; g.innerHTML = ic('refresh') + esc(t('err.retry')); }
    box.innerHTML = `<div class="errbox" style="margin-top:14px"><h4>${esc(t('upd.failed'))}</h4><p>${esc(t('upd.failed.d'))}</p><p class="faint" dir="ltr">${esc(task.error || '')}</p></div>`;
  }
}
function showRestartDialog() {
  if (UP.restartShown) return; UP.restartShown = true;
  const busy = (S.jobs || []).some((j) => ['queued', 'running'].includes(j.state));
  openModal({ title: t('upd.restart.t'), hero: mascot(), body: `<p>${esc(t('upd.restart.d'))}</p>${busy ? `<div class="banner warn">${ic('alert')}<div class="grow">${esc(t('upd.restart.busy'))}</div></div>` : ''}`,
    onClose: () => { UP.restartShown = false; },
    foot: [{ label: t('upd.restart.later'), kind: 'ghost' }, { label: t('upd.restart.now'), icon: 'refresh', kind: 'primary', onClick: () => { api.restart_app(); return true; } }] });
}
