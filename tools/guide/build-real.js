/* Annotates the real Windows screenshots in tools/guide/real/*.png and writes docs/screens/real-*.png.
   Run: node tools/guide/build-real.js */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { annotate } = require('./annotate');
const { real } = require('./content');
const ROOT = path.resolve(__dirname, '../..');

(async () => {
  const browser = await chromium.launch();
  for (const f of real) {
    const src = path.join(__dirname, 'real', f.src);
    const b64 = fs.readFileSync(src).toString('base64');
    const probe = await browser.newPage();
    await probe.setContent(`<img id="i" src="data:image/png;base64,${b64}">`);
    const { w, h } = await probe.evaluate(() => { const i = document.getElementById('i'); return { w: i.naturalWidth, h: i.naturalHeight }; });
    await probe.close();
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1.5 });
    const boxes = f.callouts.map((c, i) => `<div id="c${i}" style="position:absolute;left:${c.box[0]}px;top:${c.box[1]}px;width:${c.box[2]}px;height:${c.box[3]}px"></div>`).join('');
    await page.setContent(`<body style="margin:0;position:relative;width:${w}px;height:${h}px;overflow:hidden"><img src="data:image/png;base64,${b64}" style="position:absolute;left:0;top:0">${boxes}</body>`);
    await annotate(page, f.callouts.map((c, i) => ({ sel: '#c' + i, label: c.label, text: c.text, dir: c.dir })));
    await page.screenshot({ path: path.join(ROOT, 'docs/screens', f.id + '.png') });
    await page.close(); process.stdout.write('.');
  }
  await browser.close(); console.log('\nreal screenshots done');
})();
