/* Best Before engine. Pure functions, no page access: runs in the browser, a worker or Node.
   Replays a model that is retrained every `block` cases, gives rejected cases advice, and issues
   expiry dates using only what was known at the time. */
(function (root) {
'use strict';
const H = 10, PAST = 5, WIN = 3, K_CAL = 20, MIN_FIT = 30, REFIT = 5, PEOPLE = 60, CUT = 0.5;
const FIRST = WIN - 1 + PAST, READY = FIRST + MIN_FIT + K_CAL + H - 1;   // first update able to issue dates
const sig = z => 1 / (1 + Math.exp(-z));
function rng(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

/* ---------- CSV ---------- */
function parseCSV(text) {
  text = text.replace(/^\uFEFF/, '');
  const nl = text.search(/\r|\n/), head = nl < 0 ? text : text.slice(0, nl);
  const d = [',', ';', '\t'].map(c => [head.split(c).length, c]).sort((a, b) => b[0] - a[0])[0][1];
  const rows = []; let row = [], s = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"') { if (text[i + 1] === '"') { s += '"'; i++; } else q = false; } else s += c; }
    else if (c === '"' && s === '') q = true;
    else if (c === d) { row.push(s); s = ''; }
    else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(s); s = ''; if (row.length > 1 || row[0] !== '') rows.push(row); row = []; }
    else s += c;
  }
  if (q) throw Error('A quoted value is never closed. Check the file for a stray " character.');
  if (s !== '' || row.length) { row.push(s); rows.push(row); }
  if (rows.length < 2) throw Error('The file has no data rows under its header.');
  const header = rows.shift().map(h => h.trim());
  if (new Set(header).size < header.length || header.some(h => !h)) throw Error('Every column needs its own name in the first row.');
  const bad = rows.findIndex(r => r.length !== header.length);
  if (bad >= 0) throw Error(`Row ${bad + 2} has ${rows[bad].length} values, but the header has ${header.length}.`);
  return { header, rows };
}
const num = v => { let t = String(v).trim().replace(/[%$€£₹\s]/g, ''); if (/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(t) || /^-?\d{1,2}(,\d{2})*,\d{3}(\.\d+)?$/.test(t)) t = t.replace(/,/g, ''); return t === '' ? NaN : Number(t); };   // 1,234,567 and 12,34,567; "1,5" is refused, not guessed
function numericColumns(t) {
  return t.header.map((h, j) => { let ok = 0, n = 0; for (const r of t.rows) if (r[j].trim() !== '') { n++; if (Number.isFinite(num(r[j]))) ok++; } return n > 0 && ok / n > 0.98 ? j : -1; }).filter(j => j >= 0);
}
/* spec: {outcome, good, stamp?, features:[{key,label?,dir,log?,int?,minRatio?,maxRatio?,floor?,switchTo?,unit?}]} */
function buildDataset(t, spec) {
  const at = k => { const i = t.header.indexOf(k); if (i < 0) throw Error(`Column "${k}" is missing.`); return i; };
  const oy = at(spec.outcome), os = spec.stamp ? at(spec.stamp) : -1, ix = spec.features.map(f => at(f.key));
  if (!ix.length) throw Error('Choose at least one column for the model to use.');
  if (ix.includes(oy)) throw Error('The outcome column cannot also be used to make the decision.');
  const X = [], y = [], stamp = []; let dropped = 0;
  for (const r of t.rows) { const x = ix.map(j => num(r[j])); if (x.some(v => !Number.isFinite(v)) || r[oy].trim() === '') { dropped++; continue; } X.push(x); y.push(r[oy].trim() === String(spec.good).trim() ? 1 : 0); stamp.push(os < 0 ? '' : r[os]); }
  const pos = y.reduce((a, b) => a + b, 0);
  if (!X.length) throw Error('No complete rows are left after removing rows with missing values.');
  if (pos === 0 || pos === y.length) throw Error('Every row has the same outcome. The model needs both good and bad outcomes.');
  const cols = spec.features.map((f, j) => ({ ...f, label: f.label || f.key, int: f.int ?? X.every(x => Number.isInteger(x[j])), log: !!f.log }));
  cols.forEach((c, j) => { if (c.log && X.some(x => x[j] < 0)) c.log = false; });
  if (!cols.some(c => c.dir && c.dir !== 'fixed')) throw Error('Mark at least one column that a person can change.');
  const block = spec.block || Math.max(40, Math.floor(X.length / 128)), W = Math.floor(X.length / block);
  if (W < READY + H + 5) throw Error(`This needs at least ${((READY + H + 5) * 40).toLocaleString('en-US')} complete rows in time order. This file has ${X.length.toLocaleString('en-US')}.`);
  return { cols, X, y, stamp, block, W, dropped, stampOf: p => stamp[Math.min(X.length, (p + 1) * block) - 1] };
}

/* ---------- decision model: class-balanced logistic regression, L2, Newton steps ---------- */
const tf = (c, v) => c.log ? Math.log1p(Math.max(v, 0)) : v, inv = (c, v) => c.log ? Math.expm1(v) : v;
function solve(A, b) {
  const n = b.length, M = A.map((r, i) => [...r, b[i]]);
  for (let i = 0; i < n; i++) { let p = i; for (let r = i + 1; r < n; r++) if (Math.abs(M[r][i]) > Math.abs(M[p][i])) p = r; [M[i], M[p]] = [M[p], M[i]];
    for (let r = i + 1; r < n; r++) { const f = M[r][i] / M[i][i]; if (f) for (let c = i; c <= n; c++) M[r][c] -= f * M[i][c]; } }
  const x = Array(n).fill(0); for (let i = n - 1; i >= 0; i--) { let s = M[i][n]; for (let c = i + 1; c < n; c++) s -= M[i][c] * x[c]; x[i] = s / M[i][i]; } return x;
}
function fitLogistic(cols, X, y) {
  const n = X.length, d = cols.length, mu = Array(d).fill(0), sd = Array(d).fill(0);
  const T = X.map(x => x.map((v, j) => tf(cols[j], v)));
  for (const r of T) for (let j = 0; j < d; j++) mu[j] += r[j] / n;
  for (const r of T) for (let j = 0; j < d; j++) sd[j] += (r[j] - mu[j]) ** 2 / n;
  for (let j = 0; j < d; j++) sd[j] = Math.sqrt(sd[j]) || 1;
  const Z = T.map(r => r.map((v, j) => (v - mu[j]) / sd[j])), pos = y.reduce((a, b) => a + b, 0);
  if (!pos || pos === n) throw Error('One retraining window has only one kind of outcome, so no model can be trained on it.');
  const wt = y.map(v => v ? n / (2 * pos) : n / (2 * (n - pos))); let w = Array(d + 1).fill(0);
  for (let it = 0; it < 30; it++) {
    const g = Array(d + 1).fill(0), A = Array.from({ length: d + 1 }, () => Array(d + 1).fill(0));
    for (let i = 0; i < n; i++) { const z = Z[i]; let s = w[d]; for (let j = 0; j < d; j++) s += w[j] * z[j]; const p = sig(s), e = wt[i] * (p - y[i]), h = wt[i] * p * (1 - p);
      for (let j = 0; j <= d; j++) { const a = j < d ? z[j] : 1; g[j] += e * a; for (let k = 0; k <= j; k++) A[j][k] += h * a * (k < d ? z[k] : 1); } }
    for (let j = 0; j < d; j++) { g[j] += w[j]; A[j][j] += 1; } A[d][d] += 1e-9;
    for (let j = 0; j <= d; j++) for (let k = j + 1; k <= d; k++) A[j][k] = A[k][j];
    const s = solve(A, g); w = w.map((v, j) => v - s[j]); if (Math.max(...s.map(Math.abs)) < 1e-9) break;
  }
  return { cols, w, mu, sd };
}
const toZ = (m, x) => m.cols.map((c, j) => (tf(c, x[j]) - m.mu[j]) / m.sd[j]);
function score(m, x) { const d = m.cols.length; let s = m.w[d]; for (let j = 0; j < d; j++) s += m.w[j] * (tf(m.cols[j], x[j]) - m.mu[j]) / m.sd[j]; return sig(s); }

/* ---------- advice: smallest change (in standard deviations) that reaches the target score ---------- */
function limit(c, v, range) {                          // furthest value this person may be asked to reach
  if (!c.dir || c.dir === 'fixed' || c.switchTo != null) return [v, v];
  let lo = Math.min(v, range ? range[0] : -Infinity), hi = Math.max(v, range ? range[1] : Infinity);
  if (c.floor != null) lo = Math.max(lo, Math.min(v, c.floor));
  if (c.minRatio != null) lo = Math.max(lo, v * c.minRatio);
  if (c.maxRatio != null) hi = Math.min(hi, v * c.maxRatio);
  const st = c.step || (c.int ? 1 : 0);                // limits land on values a person can actually have
  if (st) { if (Number.isFinite(lo)) lo = Math.min(v, Math.ceil(lo / st - 1e-9) * st); if (Number.isFinite(hi)) hi = Math.max(v, Math.floor(hi / st + 1e-9) * st); }
  return [c.dir === 'up' ? v : lo, c.dir === 'down' ? v : hi];
}
function nice(c, from, to) {                           // round away from the start, never past what was allowed
  const st = c.step || (c.int ? 1 : 0); if (!st || to === from) return to;
  const e = 1e-9; return to > from ? Math.ceil(to / st - e) * st : Math.floor(to / st + e) * st;
}
function advise(m, x, margin, ranges) {
  const target = Math.log((CUT + margin) / (1 - CUT - margin)), d = m.cols.length;
  let best = null; const sw = m.cols.map((c, j) => c.switchTo != null && x[j] !== c.switchTo ? j : -1).filter(j => j >= 0);
  for (let mask = 0; mask < 1 << sw.length; mask++) {
    const base = x.slice(); let cost2 = 0;
    sw.forEach((j, b) => { if (mask >> b & 1) { cost2 += ((tf(m.cols[j], x[j]) - tf(m.cols[j], m.cols[j].switchTo)) / m.sd[j]) ** 2; base[j] = m.cols[j].switchTo; } });
    const z = toZ(m, base), need = target - (m.w[d] + z.reduce((a, v, j) => a + v * m.w[j], 0));
    const lim = m.cols.map((c, j) => limit(c, base[j], ranges && ranges[j]));
    const cap = m.cols.map((c, j) => { const end = m.w[j] > 0 ? lim[j][1] : lim[j][0]; return Number.isFinite(end) ? Math.abs((tf(c, end) - tf(c, base[j])) / m.sd[j]) : Infinity; });
    const gain = l => cap.reduce((a, c, j) => a + Math.abs(m.w[j]) * Math.min(c, l * Math.abs(m.w[j])), 0);
    let out = base.slice();
    if (need > 0) {
      let hi = 1; while (gain(hi) < need && hi < 1e6) hi *= 2; if (gain(hi) < need) continue;
      let lo = 0; for (let i = 0; i < 50; i++) { const q = (lo + hi) / 2; gain(q) < need ? lo = q : hi = q; }
      out = base.map((v, j) => { const s = Math.min(cap[j], hi * Math.abs(m.w[j])); if (s < 1e-9) return v; const t = inv(m.cols[j], tf(m.cols[j], v) + Math.sign(m.w[j]) * s * m.sd[j]); return Math.min(lim[j][1], Math.max(lim[j][0], nice(m.cols[j], v, t))); });
      if (score(m, out) < CUT + margin - 1e-9) {       // a rounded limit can fall short: refuse rather than mislead
        continue;
      }
    }
    const z2 = toZ(m, out); const cost = Math.sqrt(cost2 + z2.reduce((a, v, j) => a + (v - z[j]) ** 2, 0));
    if (!best || cost < best.cost) best = { x: out, cost };
  }
  return best;
}

/* ---------- survival model: small histogram gradient-boosted trees (log loss) ---------- */
function fitTrees(X, y, o = {}) {
  const { trees = 80, rate = 0.08, leaves = 8, minLeaf = 100, l2 = 1, bins = 48 } = o, n = X.length, d = X[0].length;
  const edges = [], B = [];
  for (let j = 0; j < d; j++) { const v = Float64Array.from(X, r => r[j]).sort(), e = []; for (let b = 1; b < bins; b++) { const q = v[Math.floor(b * n / bins)]; if (q > v[0] && q !== e[e.length - 1]) e.push(q); } edges.push(e);
    B.push(Uint8Array.from(X, r => { let lo = 0, hi = e.length; while (lo < hi) { const m = lo + hi >> 1; r[j] >= e[m] ? lo = m + 1 : hi = m; } return lo; })); }
  const mean = y.reduce((a, b) => a + b, 0) / n, f0 = Math.log(mean / (1 - mean)), F = new Float64Array(n).fill(f0), g = new Float64Array(n), h = new Float64Array(n), out = [], all = Uint32Array.from({ length: n }, (_, i) => i);
  const M = bins, hist = idx => { const Q = new Float64Array(d * M * 3); for (let j = 0; j < d; j++) { const bj = B[j], o = j * M * 3; for (let k = 0; k < idx.length; k++) { const i = idx[k], p = o + bj[i] * 3; Q[p] += g[i]; Q[p + 1] += h[i]; Q[p + 2]++; } } return Q; };
  const split = (idx, Q) => { let G = 0, Hs = 0; for (let b = 0; b < M; b++) { G += Q[b * 3]; Hs += Q[b * 3 + 1]; } const N = idx.length, base = G * G / (Hs + l2); let best = null;
    if (N >= 2 * minLeaf) for (let j = 0; j < d; j++) { let a = 0, c = 0, k = 0, p = j * M * 3; for (let b = 0; b < edges[j].length; b++, p += 3) { a += Q[p]; c += Q[p + 1]; k += Q[p + 2]; if (k < minLeaf || N - k < minLeaf) continue; const v = a * a / (c + l2) + (G - a) ** 2 / (Hs - c + l2) - base; if (v > 1e-9 && (!best || v > best.v)) best = { v, j, b }; } }
    return { idx, Q, val: -rate * G / (Hs + l2), best }; };
  const part = (q, b, c) => { const L = [], R = []; for (const i of q.idx) (b[i] <= c ? L : R).push(i); const small = L.length < R.length, S = hist(small ? L : R), O = q.Q.map((v, i) => v - S[i]); q.l = split(L, small ? S : O); q.r = split(R, small ? O : S); q.Q = null; };
  for (let t = 0; t < trees; t++) {
    for (let i = 0; i < n; i++) { const p = sig(F[i]); g[i] = p - y[i]; h[i] = p * (1 - p); }
    const rootNode = split(all, hist(all)), open = [rootNode]; let L = 1;
    while (L < leaves) { let k = -1; open.forEach((q, i) => { if (q.best && (k < 0 || q.best.v > open[k].best.v)) k = i; }); if (k < 0) break; const q = open.splice(k, 1)[0], b = B[q.best.j]; part(q, b, q.best.b); open.push(q.l, q.r); L++; }
    for (const q of open) for (const i of q.idx) F[i] += q.val;
    const pack = q => q.l ? { j: q.best.j, e: edges[q.best.j][q.best.b], l: pack(q.l), r: pack(q.r) } : { v: q.val }; out.push(pack(rootNode));
  }
  return { f0, trees: out };
}
function predictTrees(m, x) { let s = m.f0; for (let q of m.trees) { while (q.l) q = x[q.j] >= q.e ? q.r : q.l; s += q.v; } return sig(s); }
function survival(m, f) { let s = 1; const o = []; for (let k = 1; k <= H; k++) { s *= 1 - predictTrees(m, [...f, k]); o.push(s); } return o; }   // o[k-1] = P(still valid after k updates)

/* ---------- expiry rules ---------- */
const GRID = [...Array.from({ length: 99 }, (_, i) => i / 100), 0.99, 0.995];
const promise = (S, c) => { let k = 0; while (k < S.length && S[k] > c) k++; return k; };
function issuedCut(cal, level) {                       // cal: [[{S,T}...] per period]. Smallest cut whose broken share AMONG ISSUED dates is within the level
  const K = cal.length;
  for (const c of GRID) { let q = 0, b = 0; for (const g of cal) { let a = 0, z = 0; for (const p of g) { const l = promise(p.S, c); if (l) { a++; if (p.T < l) z++; } } q += a / g.length; b += z / g.length; } if (q > 0 && (b + q / K) / (q + q / K) <= level) return c; }
  return Infinity;
}
function usualCut(cal, level) {                        // standard split conformal: counts people given no date as kept
  const v = cal.flat().map(p => p.T >= H ? -1 : p.S[p.T]).sort((a, b) => a - b), i = Math.ceil((v.length + 1) * (1 - level)) - 1; return i < v.length ? v[i] : Infinity;
}
function sharedDate(cal, level) { const a = cal.flat(); let k = 0; for (let j = 1; j <= H; j++) if (a.filter(p => p.T >= j).length / a.length >= 1 - level) k = j; return k; }

/* ---------- replay ---------- */
function describe(w, t, x0, adv) {                     // what is known about a piece of advice on the day it is given
  const p = []; for (let s = t - PAST; s <= t; s++) p.push(score(w.models[s], adv.x));
  const past = p.slice(0, PAST), k = p.map((_, i) => i - PAST / 2), kk = k.reduce((a, v) => a + v * v, 0), mean = p.reduce((a, b) => a + b, 0) / p.length;
  const m = w.models[t], z = toZ(m, adv.x), ds = [];
  for (const { z: q, y } of w.near[t]) { let d = 0; for (let j = 0; j < z.length; j++) d += (q[j] - z[j]) ** 2; if (ds.length === 10 && d >= ds[9][0]) continue; let i = ds.length; while (i && ds[i - 1][0] > d) i--; ds.splice(i, 0, [d, y]); if (ds.length > 10) ds.pop(); }
  const nb = ds.slice(0, 10), prev = w.cohorts[t - 1];
  return [p[PAST], score(m, x0), adv.cost, nb.reduce((a, v) => a + Math.sqrt(v[0]), 0) / 10, nb.reduce((a, v) => a + v[1], 0) / 10,
    past.filter(v => v >= CUT).length / PAST, Math.min(...past), p.reduce((a, v, i) => a + v * k[i], 0) / kk, Math.sqrt(p.reduce((a, v) => a + (v - mean) ** 2, 0) / p.length),
    prev && prev.people.length ? prev.people.filter(q => score(m, q.x) < CUT).length / prev.people.length : 0.5];
}
function follow(w, t, x) { const o = []; for (let s = t + 1; s <= Math.min(t + H, w.W - 1); s++) o.push(score(w.models[s], x) >= CUT); return o; }
function replay(ds, opt = {}, tick = () => {}) {
  const { margin = 0.1, level = 0.1, seed = 7, prev } = opt, { X, y, cols, block, W } = ds, r = rng(seed);
  const same = prev && prev.ds === ds, keep = same && prev.margin === margin && prev.seed === seed;
  const w = { ds, W, seed, margin, level, models: [], near: [], ranges: [], cohorts: [], states: [], audit: [] };
  if (same) Object.assign(w, { models: prev.models, near: prev.near, ranges: prev.ranges }); if (keep) Object.assign(w, { cohorts: prev.cohorts.map(c => c && { ...c, people: c.people.map(({ L, S, sm, ...p }) => p) }), trees: prev.trees })   // copies: never touch the earlier run
  ;
  if (!same) for (let t = WIN - 1; t < W; t++) {
    const a = (t - WIN + 1) * block, b = (t + 1) * block, m = fitLogistic(cols, X.slice(a, b), y.slice(a, b)); w.models[t] = m;
    w.near[t] = X.slice(a, b).map((x, i) => ({ z: toZ(m, x), y: y[a + i] }));
    w.ranges[t] = cols.map((_, j) => { const v = Float64Array.from(X.slice(a, b), q => q[j]).sort(); return [v[Math.floor(v.length * .01)], v[Math.floor(v.length * .99)]]; });
    if (t % 8 === 0) tick(0.45 * t / W);
  }
  if (!keep) for (let t = FIRST; t < W; t++) {
    const rej = []; for (let i = t * block; i < (t + 1) * block; i++) if (score(w.models[t], X[i]) < CUT) rej.push(i);
    for (let i = rej.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [rej[i], rej[j]] = [rej[j], rej[i]]; }
    const people = []; let stuck = 0; w.cohorts[t] = { t, people, rejected: rej.length };
    for (const i of rej.slice(0, PEOPLE)) { const adv = advise(w.models[t], X[i], margin, w.ranges[t]); if (!adv) { stuck++; continue; }
      const f = follow(w, t, adv.x), br = f.indexOf(false); people.push({ i, x: adv.x, cost: adv.cost, feat: describe(w, t, X[i], adv), fut: f, T: br >= 0 ? br : f.length === H ? H : null, alive: f.length }); }
    w.cohorts[t].stuck = stuck; if (t % 4 === 0) tick(0.45 + 0.25 * t / W);
  }
  const trees = w.trees = w.trees || {}, S = p => p.sm === model ? p.S : (p.sm = model, p.S = survival(model, p.feat)); let model = null, since = 0; const done = w.cohorts.filter(Boolean);
  for (let t = READY; t < W; t++) {
    const old = done.filter(c => c.t <= t - H && c.people.length >= 5), cal = old.slice(-K_CAL), fit = old.slice(0, -K_CAL);
    if (cal.length === K_CAL && fit.length) {
      if (!model || since >= REFIT) { if (!(t in trees)) { const A = [], e = []; for (const c of fit) for (const p of c.people) for (let k = 1; k <= Math.min(p.T + 1, H); k++) { A.push([...p.feat, k]); e.push(k === p.T + 1 ? 1 : 0); } const s = e.reduce((a, b) => a + b, 0); trees[t] = s && s < e.length ? fitTrees(A, e) : null; } model = trees[t]; since = 0; w.fits = (w.fits || 0) + 1; }
      since++;
      if (model) {
        const g = cal.map(c => c.people.map(p => ({ S: S(p), T: p.T })));
        const st = w.states[t] = { model, issued: issuedCut(g, level), usual: usualCut(g, level), shared: sharedDate(g, level) }, c = w.cohorts[t];
        const row = { t, n: c.people.length, known: t + H < W, stamp: ds.stampOf(t) };
        for (const k of ['issued', 'usual', 'shared']) row[k] = { given: 0, broken: 0, length: 0 };
        for (const p of c.people) { S(p); p.L = { issued: promise(p.S, st.issued), usual: promise(p.S, st.usual), shared: st.shared };
          for (const k in p.L) { const l = p.L[k]; row[k].given += l > 0; row[k].length += l; if (row.known && p.T < l) row[k].broken++; } }
        w.audit.push(row);
      }
    }
    tick(0.7 + 0.3 * (t - READY + 1) / (W - READY));
  }
  return w;
}
function summary(w) {
  const a = w.audit.filter(r => r.known), n = a.reduce((s, r) => s + r.n, 0), o = { people: n, periods: a.length };
  for (const k of ['issued', 'usual', 'shared']) { const g = a.reduce((s, r) => s + r[k].given, 0), b = a.reduce((s, r) => s + r[k].broken, 0); o[k] = { given: n ? g / n : 0, broken: g ? b / g : null, all: n ? b / n : 0, length: n ? a.reduce((s, r) => s + r[k].length, 0) / n : 0, dates: g, nBroken: b }; }
  const c = w.cohorts.filter(q => q && q.t + H < w.W), P = c.flatMap(q => q.people); o.decay = Array.from({ length: H + 1 }, (_, k) => P.length ? P.filter(p => p.T >= k).length / P.length : 0);
  o.stuck = c.reduce((s, q) => s + q.stuck, 0) / Math.max(1, c.reduce((s, q) => s + q.stuck + q.people.length, 0)); o.advised = P.length; return o;
}
/* The default run, saved so the page opens at once. JSON.parse(JSON.stringify(pack(w))) then unpack gives the same world. */
function pack(w) { return { margin: w.margin, seed: w.seed, models: w.models.map(m => m && { w: m.w, mu: m.mu, sd: m.sd }), ranges: w.ranges, trees: w.trees, cohorts: w.cohorts.map(c => c && { ...c, people: c.people.map(p => ({ i: p.i, x: p.x, cost: p.cost, feat: p.feat, fut: p.fut.map(Number), T: p.T, alive: p.alive })) }) }; }
function unpack(o, ds) {
  const models = o.models.map(m => m && { ...m, cols: ds.cols }), near = models.map((m, t) => { if (!m) return; const a = (t - WIN + 1) * ds.block, b = (t + 1) * ds.block; return ds.X.slice(a, b).map((x, i) => ({ z: toZ(m, x), y: ds.y[a + i] })); });
  return { ds, W: ds.W, margin: o.margin, seed: o.seed, models, near, ranges: o.ranges, trees: o.trees, cohorts: o.cohorts.map(c => c && { ...c, people: c.people.map(p => ({ ...p, fut: p.fut.map(Boolean) })) }) };
}
/* One person, decided by the model of update t. */
function check(w, t, x) {
  const m = w.models[t], s = score(m, x); if (s >= CUT) return { status: 'approved', score: s };
  const adv = advise(m, x, w.margin, w.ranges[t]); if (!adv) return { status: 'stuck', score: s };
  const st = w.states[t]; if (!st) return { status: 'early', score: s, x: adv.x, after: score(m, adv.x) };
  const S = survival(st.model, describe(w, t, x, adv)), future = follow(w, t, adv.x), br = future.indexOf(false);
  const past = []; for (let k = t - PAST; k < t; k++) past.push(score(w.models[k], adv.x) >= CUT);
  return { status: 'advice', past, score: s, after: score(m, adv.x), x: adv.x, cost: adv.cost, S, dates: { issued: promise(S, st.issued), usual: promise(S, st.usual), shared: st.shared }, future, lasted: br < 0 ? future.length : br, broke: br >= 0 };
}
const api = { H, PAST, WIN, READY, FIRST, CUT, rng, parseCSV, num, numericColumns, buildDataset, fitLogistic, score, toZ, advise, fitTrees, predictTrees, survival, promise, issuedCut, usualCut, sharedDate, replay, summary, check, pack, unpack };
if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.BB = api;
})(typeof self !== 'undefined' ? self : this);
