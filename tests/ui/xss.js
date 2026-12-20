/* Hostile text must never become HTML or run script. Run: node tests/ui/xss.js */
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../../ui/index.html') + '?demo';
const fails = []; let n = 0;
const ok = (c, m) => { n++; if (!c) { fails.push(m); console.log('FAIL', m); } };
const EVIL = '<img src=x id=pwn onerror="window.__pwn=1"><svg onload="window.__pwn=2"><script>window.__pwn=3</script>"\'`';
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const p = await ctx.newPage(); const dialogs = [];
  p.on('dialog', (d) => { dialogs.push(d.message()); d.dismiss(); });
  await p.goto(BASE + '#/library'); await p.waitForTimeout(600);
  await p.evaluate(async (evil) => {
    
    await api.library_rename('demo-1', evil);
    const it = await api.library_get('demo-1');
    const segs = it.segments.map((s, i) => (i < 3 ? { ...s, text: evil + ' [00:12] **b** `c`', spk: 'S1' } : s));
    await api.save_segments('demo-1', segs, { S1: evil });
  }, EVIL);
  const check = async (label) => {
    await p.waitForTimeout(500);
    const r = await p.evaluate(() => ({ pwn: window.__pwn || 0, img: document.querySelectorAll('img#pwn, img[src="x"]').length, svg: document.querySelectorAll('svg[onload]').length, scripts: [...document.scripts].filter((s) => !s.src).length }));
    ok(r.pwn === 0 && r.img === 0 && r.svg === 0, label + ': injected HTML ran or rendered ' + JSON.stringify(r));
    ok(r.scripts <= 1, label + ': inline script count ' + r.scripts);
  };
  await p.evaluate(() => { location.hash = '#/library'; }); await check('library');
  await p.evaluate(() => { location.hash = '#/home'; }); await check('home');
  await p.evaluate(() => { location.hash = '#/item/demo-1'; }); await check('workspace');
  for (const tab of ['#pTabText', '[data-pane]']) { /* tabs vary; best-effort clicks */ }
  const btns = await p.locator('.ws-tabs button, [data-ptab]').count();
  for (let i = 0; i < btns; i++) { await p.locator('.ws-tabs button, [data-ptab]').nth(i).click().catch(() => {}); await check('workspace tab ' + i); }
  await p.evaluate(() => { location.hash = '#/item/demo-1'; }); await p.waitForTimeout(600);
  ok((await p.locator('body').innerText()).includes('<img src=x id=pwn'), 'hostile text is shown as plain text (test is meaningful)');
  ok(dialogs.length === 0, 'no alert dialogs: ' + dialogs.join('|'));
  await browser.close();
  console.log(fails.length ? `${fails.length} FAILED of ${n}` : `all ${n} xss checks passed`);
  process.exit(fails.length ? 1 : 0);
})();
