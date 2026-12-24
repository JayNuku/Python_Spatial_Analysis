/* Flood susceptibility score. app/risk.py is the same model on the server; tests compare the two. */
(function (root) {
  function score(columns, params, model) {
    const n = columns.elevation.length, out = new Float32Array(n);
    const active = model.factors.map(f => f.id).filter(f => (params.weight[f] || 0) > 0);
    if (!active.length) return out;
    const all = params.method === 'all';
    const total = all ? active.length : active.reduce((t, f) => t + params.weight[f], 0);
    for (const f of active) {
      const v = columns[f], limit = params.threshold[f], w = params.weight[f];
      if (all) for (let i = 0; i < n; i++) { if (v[i] <= limit) out[i] += 1; }
      else for (let i = 0; i < n; i++) out[i] += w * Math.min(1, Math.max(0, 1 - v[i] / (2 * limit)));
    }
    for (let i = 0; i < n; i++) out[i] = 100 * out[i] / total;
    return out;
  }
  const exposedFrom = (params, model) => params.method === 'all' ? 99.9 : model.exposed_from;
  const api = { score, exposedFrom };
  if (typeof module !== 'undefined') module.exports = api; else root.Risk = api;
})(this);
