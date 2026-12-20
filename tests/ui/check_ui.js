/* UI smoke + layout checks in a real browser (demo backend). Run: node tests/ui/check_ui.js
   Needs `playwright` (npm i -D playwright). Checks every screen at many window sizes, light/dark, English/Persian:
   no script errors, no horizontal overflow, no untranslated keys, nothing clipped outside the window. */
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../../ui/index.html');
const SIZES = [[1440, 900], [1280, 800], [1000, 700], [800, 600], [620, 760], [480, 800], [360, 640]];
const ROUTES = ['#/home', '#/library', '#/item/demo-1', '#/settings/general', '#/settings/transcription', '#/settings/dictation', '#/settings/ai', '#/settings/network', '#/settings/updates', '#/settings/about'];
const SCENES = ['', '&jobs=mixed', '&upd=required', '&upd=locked'];

(async () => {
  const browser = await chromium.launch();
  const problems = [];
  let checks = 0;
  for (const lang of ['en', 'fa']) for (const theme of ['dark', 'light']) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
    page.on('console', (m) => { if (m.type() === 'error') errs.push('console ' + m.text()); });
    for (const scene of SCENES) {
      for (const route of ROUTES) {
        if (scene && !['#/home', '#/settings/updates'].includes(route)) continue;
        await page.goto(`${BASE}?demo&lang=${lang}&theme=${theme}${scene}${route}`);
        await page.waitForTimeout(450);
        if (scene.includes('upd=')) await page.waitForTimeout(350);
        for (const [w, h] of SIZES) {
          await page.setViewportSize({ width: w, height: h }); await page.waitForTimeout(80);
          checks++;
          const r = await page.evaluate(() => {
            const out = { over: [], keys: [] };
            const vw = innerWidth;
            if (document.documentElement.scrollWidth > vw + 1) out.over.push('document scrollWidth ' + document.documentElement.scrollWidth + ' > ' + vw);
            const scrolls = (el) => { for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) { const o = getComputedStyle(n); if (/(auto|scroll|hidden)/.test(o.overflowX)) return true; } return false; };
            document.querySelectorAll('body *').forEach((el) => {
              const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || el.closest('svg') && el.tagName !== 'svg') return;
              const r = el.getBoundingClientRect(); if (!r.width || !r.height) return;
              if ((r.right > vw + 1 || r.left < -1) && !scrolls(el) && !el.closest('#toasts, .menu, #drop') && cs.position !== 'fixed') out.over.push(el.tagName + '.' + (el.className.baseVal ?? el.className) + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
              if (el.scrollWidth > el.clientWidth + 2 && /(visible)/.test(cs.overflowX) && el.children.length === 0 && el.textContent.trim() && cs.display !== 'inline' && !/ellipsis/.test(el.className + cs.textOverflow)) out.over.push('text clipped? ' + el.tagName + '.' + el.className + ' "' + el.textContent.trim().slice(0, 24) + '"');
            });
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            for (let n; (n = walker.nextNode());) { const tx = n.textContent.trim(); if (/^[a-z]+(\.[a-zA-Z0-9_]+)+$/.test(tx) && !/^(\w+\.)?(com|org|net)$/.test(tx) && !/^\d/.test(tx) && !/\.(txt|mp3|mp4)$/.test(tx)) out.keys.push(tx); }
            return out;
          });
          const tag = `[${lang}/${theme}${scene} ${route} ${w}x${h}]`;
          r.over.slice(0, 4).forEach((o) => problems.push(tag + ' overflow: ' + o));
          r.keys.forEach((k) => problems.push(tag + ' untranslated: ' + k));
        }
        await page.setViewportSize({ width: 1280, height: 800 });
      }
    }
    errs.slice(0, 10).forEach((e) => problems.push(`[${lang}/${theme}] ${e}`));
    await ctx.close();
  }
  await browser.close();
  console.log(`${checks} layout checks run`);
  if (problems.length) { console.log(problems.length + ' problem(s):\n' + Array.from(new Set(problems)).slice(0, 80).join('\n')); process.exit(1); }
  console.log('UI checks passed');
})();
