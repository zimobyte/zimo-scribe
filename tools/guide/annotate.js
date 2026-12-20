/* Draws numbered yellow badges, boxes and arrows over the page (shared by build.js and build-real.js). */
async function annotate(page, callouts) {
  const boxes = [];
  for (const [i, c] of callouts.entries()) {
    const loc = page.locator(c.sel).first();
    if (!(await loc.count())) throw new Error('callout target not found: ' + c.sel);
    const b = await loc.boundingBox();
    if (!b) throw new Error('callout target has no box: ' + c.sel);
    boxes.push({ n: i + 1, b, dir: c.dir || 'auto', pad: c.pad ?? 4 });
  }
  await page.evaluate((boxes) => {
    const vw = innerWidth, vh = innerHeight, NS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('style', `position:fixed;inset:0;width:${vw}px;height:${vh}px;z-index:99999;pointer-events:none`);
    svg.innerHTML = '<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#ffc400" stroke="#1a1300" stroke-width="1.2"/></marker></defs>';
    const add = (tag, attrs, parent = svg) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; };
    const used = [];
    const rects = boxes.map(({ b, pad }) => ({ x: b.x - pad, y: b.y - pad, w: b.width + pad * 2, h: b.height + pad * 2 }));
    const hitRect = (px, py, r, q) => px > q.x - r - 4 && px < q.x + q.w + r + 4 && py > q.y - r - 4 && py < q.y + q.h + r + 4;
    boxes.forEach(({ n, b, dir, pad }, idx) => {
      const { x, y, w, h } = rects[idx];
      add('rect', { x, y, width: w, height: h, rx: 10, fill: 'none', stroke: '#1a1300', 'stroke-opacity': .55, 'stroke-width': 6 });
      add('rect', { x, y, width: w, height: h, rx: 10, fill: 'rgba(255,196,0,.08)', stroke: '#ffc400', 'stroke-width': 3 });
      const cx = x + w / 2, cy = y + h / 2;
      const anchors = { b: [cx, y + h, 0, 1], t: [cx, y, 0, -1], l: [x, cy, -1, 0], r: [x + w, cy, 1, 0], tl: [x + 6, y + 6, -.75, -.75], tr: [x + w - 6, y + 6, .75, -.75], bl: [x + 6, y + h - 6, -.75, .75], br: [x + w - 6, y + h - 6, .75, .75] };
      const order = [dir === 'auto' ? 'b' : dir, 'b', 't', 'r', 'l', 'br', 'bl', 'tr', 'tl'].filter((v, i, a) => a.indexOf(v) === i);
      let best = null;
      search: for (const dist of [44, 84, 130, 180]) for (const d of order) {
        const [sx, sy, ux, uy] = anchors[d]; const bx = sx + ux * dist, by = sy + uy * dist;
        if (bx < 22 || bx > vw - 22 || by < 22 || by > vh - 22) continue;
        if (rects.some((q) => hitRect(bx, by, 19, q))) continue;
        if (used.some((u) => Math.hypot(u[0] - bx, u[1] - by) < 42)) continue;
        best = { bx, by, sx, sy }; break search;
      }
      if (!best) { const [sx, sy, ux, uy] = anchors[order[0]]; best = { bx: Math.max(22, Math.min(vw - 22, sx + ux * 44)), by: Math.max(22, Math.min(vh - 22, sy + uy * 44)), sx, sy }; }
      const { bx, by, sx, sy } = best;
      used.push([bx, by]);
      const ang = Math.atan2(sy - by, sx - bx), r = 17;
      add('line', { x1: bx + Math.cos(ang) * r, y1: by + Math.sin(ang) * r, x2: sx, y2: sy, stroke: '#1a1300', 'stroke-opacity': .6, 'stroke-width': 7, 'stroke-linecap': 'round' });
      add('line', { x1: bx + Math.cos(ang) * r, y1: by + Math.sin(ang) * r, x2: sx, y2: sy, stroke: '#ffc400', 'stroke-width': 3.2, 'stroke-linecap': 'round', 'marker-end': 'url(#ah)' });
      add('circle', { cx: bx, cy: by, r: 17, fill: '#ffc400', stroke: '#1a1300', 'stroke-width': 2.5 });
      const t = add('text', { x: bx, y: by + 6.5, 'text-anchor': 'middle', 'font-size': 19, 'font-weight': 800, 'font-family': 'Inter, Segoe UI, Arial, sans-serif', fill: '#1a1300' }); t.textContent = n;
    });
    document.body.appendChild(svg);
  }, boxes);
}

module.exports = { annotate };
