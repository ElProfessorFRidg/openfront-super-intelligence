const { open, api } = require('./lib.js');
(async () => { const { b, p } = await open({ w: 1280, h: 800, mobile: false }); const T = await api(p, '/api/v1/tasks?limit=100'); const keys = {};
  for (const t of T) { const m = await api(p, '/api/v1/tasks/' + t.id + '/metrics?n=20'); if (Array.isArray(m)) for (const r of m) Object.keys(r).forEach(k => keys[k] = 1) }
  console.log(Object.keys(keys).join(' ')); await b.close() })();
