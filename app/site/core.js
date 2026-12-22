/* Holds the current data and run; answers messages from the page. Works in a worker or on the page. */
(function (root) {
'use strict';
const B = root.BB || (typeof require !== 'undefined' && require('./engine.js')), LOANS = root.LOANS || (typeof require !== 'undefined' && require('./loans-spec.js'));
let world = null, name = '', table = null, loansText = '';
async function get(url, tick, a, b) {
  const r = await fetch(url); if (!r.ok) throw Error('Could not load ' + url + '. Check your connection and reload the page.');
  if (!r.body) return r.text(); const rd = r.body.getReader(), size = /json/.test(url) ? 2.5e6 : 1.9e6, parts = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; tick(a + (b - a) * Math.min(1, n / size)); }
  return new Blob(parts).text();
}
const meta = () => { const d = world.ds; return { name, cols: d.cols, W: d.W, first: B.READY, rows: d.X.length, dropped: d.dropped, block: d.block, stamps: Array.from({ length: d.W }, (_, t) => d.stampOf(t)), margin: world.margin, level: world.level }; };
const full = () => ({ meta: meta(), summary: B.summary(world), audit: world.audit });
const pick = (t, n) => { const p = world.cohorts[t].people; if (!p.length) return null; const q = p[((n % p.length) + p.length) % p.length]; return { x: world.ds.X[q.i], of: p.length }; };
async function handle(m, tick = () => {}) {
  if (m.type === 'loans') {
    const [a, b] = await Promise.all([get('loans.csv', v => tick(v * .5), 0, 1), get('start.json', () => {}, 0, 1)]); loansText = a; tick(.6);
    const ds = B.buildDataset(B.parseCSV(a), LOANS); world = B.replay(ds, { margin: m.margin, level: m.level, prev: B.unpack(JSON.parse(b), ds) }, v => tick(.6 + .4 * v)); name = 'LendingClub loans, 2007 to 2011'; return full();
  }
  if (m.type === 'run') { world = B.replay(world.ds, { margin: m.margin, level: m.level, prev: world }, tick); return full(); }
  if (m.type === 'inspect') { const t = B.parseCSV(m.text); table = t; const num = B.numericColumns(t); return { header: t.header, numeric: num.map(j => t.header[j]), rows: t.rows.length, preview: t.rows.slice(0, 4), values: t.header.map((_, j) => { const s = new Map(); for (const r of t.rows) { const v = r[j].trim(); if (v !== '') s.set(v, (s.get(v) || 0) + 1); if (s.size > 12) return null; } return [...s].sort((a, b) => b[1] - a[1]); }) }; }
  if (m.type === 'upload') { if (!table) throw Error('Choose a file first.'); const w = B.replay(B.buildDataset(table, m.spec), { margin: m.margin, level: m.level }, tick); if (!w.audit.some(r => r.known)) throw Error('No expiry dates could be worked out: the columns you chose barely predict the outcome, so changing them would not change the decision. Try other columns.'); world = w; name = m.name; return full(); }
  if (m.type === 'check') return B.check(world, m.t, m.x);
  if (m.type === 'sample') return pick(m.t, m.n);
  if (m.type === 'opening') { for (let t = 100; t < world.W - B.H; t++) { const p = world.cohorts[t].people; for (let n = 0; n < p.length; n++) if (p[n].L.issued >= 3 && p[n].L.issued <= 6 && p[n].T > p[n].L.issued && p[n].T < 9) return { t, n, ...pick(t, n) }; } return { t: B.READY, n: 0, ...pick(B.READY, 0) }; }
  if (m.type === 'template') return loansText;
  throw Error('Unknown request ' + m.type);
}
root.BBCore = { handle }; if (typeof module !== 'undefined' && module.exports) module.exports = root.BBCore;
})(typeof self !== 'undefined' ? self : globalThis);
