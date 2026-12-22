importScripts('engine.js', 'loans-spec.js', 'core.js');
let line = Promise.resolve();                          // one request at a time, in order
onmessage = e => { const { id, m } = e.data; if (!id) return postMessage({ id: 0 }); line = line.then(async () => { try { let last = 0; const r = await BBCore.handle(m, v => { if (v - last > .01) { last = v; postMessage({ id, p: v }); } }); postMessage({ id, r }); } catch (err) { postMessage({ id, e: err.message }); } }); };
