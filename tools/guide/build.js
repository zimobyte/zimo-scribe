/* Builds docs/screens/*.png (annotated screenshots) and docs/GUIDE.md from tools/guide/content.js.
   Run:  node tools/guide/build.js [figure-id ...]   (add --docs-only to rewrite README.md + docs/GUIDE.md without screenshots)      (needs: npm i -D playwright && npx playwright install chromium)
   Every screenshot is taken from the real interface running on demo data. Numbered yellow badges + arrows point at the parts
   that are explained in the caption right under each picture. */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '../..');
const BASE = 'file://' + path.join(ROOT, 'ui/index.html');
const OUT = path.join(ROOT, 'docs/screens');
const content = require('./content');

async function open(page, scene) {
  const vp = scene.vp || [1280, 800];
  await page.setViewportSize({ width: vp[0], height: vp[1] });
  await page.goto('about:blank');
  await page.goto(`${BASE}?demo&shots=1${scene.q || ''}${scene.hash || '#/home'}`);
  await page.waitForTimeout(550);
  if (scene.setup) await scene.setup(page);
  await page.waitForTimeout(scene.wait || 350);
}

const { annotate } = require('./annotate');

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const docsOnly = process.argv.includes('--docs-only');
  const only = process.argv.slice(2).filter((a) => !a.startsWith('--'));
  if (docsOnly) return writeDocs();
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('PAGE ERROR', e.message));
  const figs = content.sections.flatMap((s) => s.figures || []);
  let n = 0;
  for (const f of figs) {
    if (only.length && !only.includes(f.id)) continue;
    try {
      await open(page, f.scene);
      await annotate(page, f.callouts || []);
      await page.screenshot({ path: path.join(OUT, f.id + '.png') });
      n++; process.stdout.write('.');
    } catch (e) { console.log(`\nFAILED ${f.id}: ${e.message.split('\n')[0]}`); process.exitCode = 1; }
  }
  await browser.close();
  console.log(`\n${n} screenshots`);
  if (!only.length) writeDocs();
})();

function writeDocs() {
  fs.writeFileSync(path.join(ROOT, 'docs/GUIDE.md'), content.render());
  const tpl = fs.readFileSync(path.join(__dirname, 'readme.template.md'), 'utf8');
  fs.writeFileSync(path.join(ROOT, 'README.md'), tpl.replace('{{TOUR}}', content.renderTour()));
  console.log('docs/GUIDE.md and README.md written');
}
