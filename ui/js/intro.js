'use strict';
/* Start-up animation: six loose glass panels (the things the app does) drift in 3D space while the app loads,
   then snap together into one tidy workspace and lift away. Skippable, switchable in Settings, and off for
   people who ask their system to reduce motion. It can never block the app: a safety timer removes it. */
const Intro = (() => {
  const el = () => document.getElementById('intro');
  const t0 = performance.now();
  let done = false, started = false;
  const reduce = () => { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } };

  function remove() { const n = el(); if (n) n.remove(); done = true; }
  function out(fast) {
    const n = el(); if (!n || done) return; done = true;
    n.classList.add('out'); if (fast) n.classList.add('fast');
    setTimeout(() => { const m = el(); if (m) m.remove(); }, fast ? 260 : 620);
  }
  function skip() { out(true); }

  /* play: true = full animation, false = just lift the cover (animation turned off or reduced motion) */
  function ready(play) {
    const n = el(); if (!n || started) return; started = true;
    if (!play || reduce()) { out(true); return; }
    const wait = Math.max(0, 650 - (performance.now() - t0));      // let the panels be seen drifting for a moment
    setTimeout(() => {
      const m = el(); if (!m || done) return;
      m.classList.add('assemble');
      setTimeout(() => out(false), 1500);
    }, wait);
  }
  document.addEventListener('keydown', () => { if (started) skip(); }, true);
  document.addEventListener('pointerdown', () => { if (started) skip(); }, true);
  setTimeout(() => { if (!done) remove(); }, 15000);                // safety net
  return { ready, skip };
})();
