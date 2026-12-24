{
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt()};`);
const num = (v, d = 0) => Number(v).toLocaleString('en-GB', { maximumFractionDigits: d });
const people = v => v >= 1e6 ? `${num(v / 1e6, 2)}M` : v >= 1e4 ? `${num(v / 1e3)}K` : num(v);
const cap = s => s[0].toUpperCase() + s.slice(1);
const memory = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('gis-' + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem('gis-' + k, JSON.stringify(v)); } catch { /* private window */ } },
};
const addScript = src => new Promise((ok, bad) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => bad(new Error(`Could not load ${src}`)); document.body.append(s); });
let toastTimer;
const toast = text => { const t = $('#toast'); t.textContent = text; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 6000); };
const copy = async (text, what) => { try { await navigator.clipboard.writeText(text); toast(`Copied ${what}`); } catch { toast('Copying is blocked here. Select the text and copy it instead.'); } };

let back, view, model, rules, shared, grid, districts, map;
const S = {
  view: 'map', params: null, water: 0, district: 0, scores: null, stats: null, assets: [], picked: null, editing: null,
  rank: 'people', layers: {}, categories: null, sqlResult: null, table: 'assets', import: null, doc: 'training', done: memory.get('done', []),
};
const LAYERS = [['risk', 'Risk score', '--risk-3'], ['districts', 'District boundaries', '--ink'], ['roads', 'Main roads', '--road'], ['streams', 'Modelled streams', '--stream'], ['waterways', 'Mapped rivers and drains', '--drain'], ['places', 'Place names', null], ['assets', 'Assets', '--asset']];
const LAYER_DEFAULT = { risk: true, districts: true, roads: true, streams: true, waterways: false, places: true, assets: true, osm: false };

/* ---------- model ---------- */
const classOf = s => { let c = 0; model.classes.forEach((k, i) => { if (s >= k.from) c = i; }); return c; };
const threshold = () => Risk.exposedFrom(S.params, model);
const buckets = new Map();
const nearest = (lon, lat) => {
  const bx = Math.floor(lon / .005), by = Math.floor(lat / .005), k = Math.cos(lat * Math.PI / 180);
  let best = -1, dist = 240 / 111195.08;
  for (let x = bx - 1; x <= bx + 1; x++) for (let y = by - 1; y <= by + 1; y++) for (const i of buckets.get(x * 1e5 + y) ?? []) {
    const d = Math.hypot((grid.lon[i] - lon) * k, grid.lat[i] - lat);
    if (d <= dist) { dist = d; best = i; }
  }
  return best;
};
const nameOf = id => districts.find(d => d.district_id === id)?.name ?? 'Outside the region';

function compute() {
  const s = S.scores = Risk.score(grid, S.params, model), from = threshold(), n = s.length;
  const blank = () => ({ total: 0, people: 0, cells: 0, road: 0, flooded: 0, classes: [0, 0, 0, 0] });
  const by = S.stats = { 0: blank() };
  for (const d of districts) by[d.district_id] = blank();
  for (let i = 0; i < n; i++) {
    const p = grid.population[i], hit = s[i] >= from, c = classOf(s[i]), wet = S.water > 0 && grid.hand[i] <= S.water;
    for (const t of [by[0], by[grid.district_id[i]]]) {
      t.total += p; t.classes[c] += p;
      if (hit) { t.people += p; t.cells++; t.road += grid.road_m[i]; }
      if (wet) t.flooded += p;
    }
  }
  for (const a of S.assets) { a.score = a.cell < 0 ? null : s[a.cell]; a.hit = a.score != null && a.score >= from; a.wet = a.cell >= 0 && S.water > 0 && grid.hand[a.cell] <= S.water; }
  memory.set('params', S.params);
}
function paintMap(points = true) {
  const solid = map.css;
  const colour = [null, solid('--risk-2'), solid('--risk-3'), solid('--risk-4')], blue = solid('--water'), rule = S.params.method === 'all';
  map.paint(i => {
    if (S.water > 0) return grid.hand[i] <= S.water ? blue : null;
    if (!S.layers.risk) return null;
    return colour[rule && S.scores[i] < 99.9 ? 0 : classOf(S.scores[i])];
  });
  if (points) map.setAssets(S.assets.filter(a => S.categories.has(a.category)).map(a => ({ ...a, hit: S.water > 0 ? a.wet : a.hit })));
  key();
}
const theme = () => {
  const forced = document.documentElement.dataset.theme;
  document.documentElement.classList.toggle('night', forced ? forced === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches);
};

async function loadAssets() {
  const { features } = await back.layer('assets');
  S.assets = features.map(f => ({ ...f.properties, lon: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] }));
  for (const a of S.assets) a.cell = nearest(a.lon, a.lat);
  compute();
}

/* ---------- map furniture ---------- */
function key() {
  const risk = S.params.method === 'all' ? [['--risk-4', 'All conditions met']] : [3, 2, 1].map(i => [`--risk-${i + 1}`, model.classes[i].label + ' risk']);
  const rows = S.water > 0 ? [['--water', `Ground up to ${S.water} m above its drain`]] : S.layers.risk ? risk : [];
  const dot = (c, t) => `<div class="extra"><i class="sw dot" style="background:var(${c})"></i>${t}</div>`;
  $('#key').innerHTML = rows.map(([c, t]) => `<div><i class="sw" style="background:var(${c})"></i>${t}</div>`).join('') +
    (S.layers.assets ? dot('--risk-4', S.water > 0 ? 'Asset under the water level' : 'Asset on high-risk ground') + dot('--asset', 'Other asset') : '');
}
function gauge() {
  $('#gauge .wet').style.height = $('#gauge b').style.bottom = `${S.water * 10}%`;
  const text = S.water ? `${S.water} m: ${people(S.stats[S.district].flooded)} people` : 'Drag to raise';
  $('#water-out').textContent = text;
  $('#water').setAttribute('aria-valuetext', `${S.water} metres`);
}
const hint = (text, label, done) => {
  const h = $('#hint');
  h.hidden = !text;
  if (!text) return;
  h.innerHTML = `<span></span><button>${label}</button>`;
  h.firstChild.textContent = text;
  h.lastChild.style.cssText = 'color:var(--staff-ink);background:var(--staff);border:0;min-height:36px';
  h.lastChild.onclick = () => { map.stop(); hint(); done?.(); };
};

/* ---------- left panel ---------- */
function controls() {
  const el = $('#controls');
  if (S.view === 'risk') {
    const p = S.params, scenario = model.scenarios.find(s => s.id === p.id);
    el.innerHTML = `<h2>Risk model</h2>
      <div class="tabs" role="radiogroup" aria-label="Scenario">${model.scenarios.map(s => `<label><input type="radio" name="scenario" value="${s.id}" ${s.id === p.id ? 'checked' : ''}>${s.name}</label>`).join('')}</div>
      <p class="soft">${scenario ? scenario.about : 'Your own settings.'} ${scenario ? '' : '<button class="link" id="reset">Back to Drainage-led</button>'}</p>
      ${model.factors.map(f => `<div class="factor ${p.weight[f.id] ? '' : 'off'}" data-f="${f.id}"><b>${f.label}</b>
        ${p.method === 'all'
          ? `<label class="check" style="display:flex"><input type="checkbox" id="use-${f.id}" ${p.weight[f.id] ? 'checked' : ''}>Must be met</label>`
          : `<label>Weight<input type="range" id="w-${f.id}" min="0" max="100" step="5" value="${p.weight[f.id]}"><output></output></label>`}
        <label>${p.method === 'all' ? 'Up to' : 'Half at'}<input type="range" id="t-${f.id}" min="${f.min}" max="${f.max}" step="${f.step}" value="${p.threshold[f.id]}"><output></output></label></div>`).join('')}
      <p class="soft" style="margin-top:14px">${p.method === 'all' ? 'A cell is high risk only when every condition is met.' : 'Each factor scores full marks at zero, half at the value you set, and nothing at twice that value. High risk starts at 60 out of 100.'}</p>
      <p class="soft">This screens for ground where water is likely to collect. It does not simulate rainfall, pipes or flood depth.</p>`;
    outputs();
    return;
  }
  const counts = {};
  for (const a of S.assets) counts[a.category] = (counts[a.category] ?? 0) + 1;
  el.innerHTML = `<label class="field" for="search">Find an asset, place or district<input id="search" type="search" autocomplete="off" placeholder="Weija"></label><ul id="found"></ul>
    <div class="row even"><button id="measure">Measure</button><button id="add">Add asset</button></div>
    <h3>Layers</h3>${LAYERS.concat(back.mode === 'server' ? [['osm', 'OpenStreetMap background', null]] : []).map(([id, t, c]) =>
      `<label class="check"><input type="checkbox" id="layer-${id}" data-layer="${id}" ${S.layers[id] ? 'checked' : ''}>${t}${c ? `<i class="sw" style="background:var(${c})"></i>` : ''}</label>`).join('')}
    <h3>Asset types</h3>${rules.categories.filter(c => counts[c]).map(c => `<label class="check"><input type="checkbox" id="cat-${c}" data-cat="${c}" ${S.categories.has(c) ? 'checked' : ''}>${cap(c)}<span class="soft" style="margin-left:auto">${num(counts[c])}</span></label>`).join('')}`;
}
const outputs = () => {
  for (const el of $$('.factor')) {
    const f = model.factors.find(x => x.id === el.dataset.f), out = $$('output', el);
    if (out.length === 2) out[0].textContent = S.params.weight[f.id];
    out.at(-1).textContent = `${num(S.params.threshold[f.id], 1)} ${f.unit}`.replace(' °', '°');
    el.classList.toggle('off', !S.params.weight[f.id]);
  }
};
function search(text) {
  const q = text.trim().toLowerCase(), list = $('#found');
  if (q.length < 2) { list.innerHTML = ''; return; }
  const all = [
    ...districts.map(d => ({ t: d.name, s: 'District', go: () => chooseDistrict(d.district_id) })),
    ...S.places.map(p => ({ t: p.name, s: cap(p.kind), go: () => { map.map.setView(p.at, 14); pick({ lat: p.at[0], lng: p.at[1] }); } })),
    ...S.assets.map(a => ({ t: a.name, s: `${cap(a.category)}, ${nameOf(a.district_id)}`, go: () => pickAsset(a.asset_id, true), id: a.asset_id })),
  ].filter(x => x.t.toLowerCase().includes(q) || x.id?.toLowerCase() === q).sort((a, b) => a.t.toLowerCase().indexOf(q) - b.t.toLowerCase().indexOf(q)).slice(0, 7);
  list.innerHTML = all.map(x => `<li><button>${esc(x.t)}<br><small>${esc(x.s)}</small></button></li>`).join('') || '<li class="soft">Nothing matches. Try fewer letters.</li>';
  $$('button', list).forEach((b, i) => { b.onclick = () => { list.innerHTML = ''; all[i].go(); }; });
}

/* ---------- right panel ---------- */
const districtSelect = () => `<label class="field" for="district">Area<select id="district"><option value="0">All of Greater Accra</option>${districts.map(d => `<option value="${d.district_id}" ${d.district_id === S.district ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}</select></label>`;
function answers() {
  const el = $('#answers'), t = S.stats[S.district], mine = S.assets.filter(a => !S.district || a.district_id === S.district);
  const share = t.total ? 100 * t.people / t.total : 0, hits = mine.filter(a => a.hit);
  const where = S.district ? nameOf(S.district) : 'Greater Accra';
  const headline = `<div class="big">${people(t.people)}</div><p>people live on high-risk ground in ${esc(where)}, ${num(share, 1)}% of ${people(t.total)}.</p>`;
  if (S.view === 'risk') {
    const val = d => { const x = S.stats[d.district_id]; return S.rank === 'people' ? x.people : x.total ? 100 * x.people / x.total : 0; };
    const rows = districts.map(d => ({ ...d, v: val(d) })).sort((a, b) => b.v - a.v), max = rows[0].v || 1;
    const sum = t.classes.reduce((a, b) => a + b, 0) || 1;
    el.innerHTML = `${districtSelect()}${headline}
      ${S.params.method === 'all' ? '' : `<div class="stack" role="img" aria-label="${model.classes.map((c, i) => `${c.label} ${num(100 * t.classes[i] / sum)}%`).join(', ')}">${model.classes.map((c, i) => `<i style="flex:${t.classes[i] / sum};background:var(--risk-${i + 1})" title="${c.label}: ${num(t.classes[i])} people"></i>`).join('')}</div>
      <div class="keyrow">${model.classes.map((c, i) => `<span><i class="sw" style="background:var(--risk-${i + 1})"></i>${c.label} ${num(100 * t.classes[i] / sum)}%</span>`).join('')}</div>`}
      <h3>Districts by exposure</h3>
      <div class="tabs" role="radiogroup" aria-label="Rank by">${[['people', 'People exposed'], ['share', 'Share of residents']].map(([v, l]) => `<label><input type="radio" name="rank" value="${v}" ${S.rank === v ? 'checked' : ''}>${l}</label>`).join('')}</div>
      <div class="bars">${rows.map(d => `<button data-district="${d.district_id}" aria-pressed="${d.district_id === S.district}"><span>${esc(d.name)}</span><i style="width:${100 * d.v / max}%"></i><span>${S.rank === 'people' ? people(d.v) : num(d.v, 1) + '%'}</span></button>`).join('')}</div>
      <h3>Highest-scoring assets</h3><div class="scroll" tabindex="0"><table><thead><tr><th>Asset</th><th class="n">Score</th></tr></thead><tbody>${mine.filter(a => a.score != null).sort((a, b) => b.score - a.score).slice(0, 15).map(a => `<tr><td><button class="link" data-asset="${esc(a.asset_id)}">${esc(a.name)}</button><br><small>${cap(a.category)}, ${esc(nameOf(a.district_id))}</small></td><td class="n">${num(a.score)}</td></tr>`).join('')}</tbody></table></div>
      <button id="copy-districts">Copy district table as CSV</button>`;
    return;
  }
  const cats = rules.categories.map(c => { const l = mine.filter(a => a.category === c); return { c, n: l.length, h: l.filter(a => a.hit).length }; }).filter(x => x.n);
  el.innerHTML = `<div id="picked">${picked()}</div>${districtSelect()}${headline}
    <div class="figures"><div><strong>${num(hits.length)}</strong>of ${num(mine.length)} assets on high-risk ground</div><div><strong>${num(t.road / 1000)} km</strong>of main road on high-risk ground</div>
      <div><strong>${num(t.cells * .0576)} km²</strong>of high-risk ground</div><div><strong>${S.water ? people(t.flooded) : '–'}</strong>${S.water ? `people up to ${S.water} m above a drain` : 'people reached: raise the gauge'}</div></div>
    <h3>Assets on high-risk ground</h3><div class="bars">${cats.map(x => `<button data-only="${x.c}" title="${x.h} of ${x.n}"><span>${cap(x.c)}</span><i style="width:${100 * x.h / x.n}%"></i><span>${num(100 * x.h / x.n)}%</span></button>`).join('')}</div>
    <p class="soft" style="margin-top:12px">Share of each type. Population is modelled by Meta, not a census count.</p>`;
}
function breakdown(i) {
  return `<dl>${model.factors.map(f => `<dt>${f.label}</dt><dd>${num(grid[f.id][i], 1)}${f.unit === '°' ? '°' : ' ' + f.unit}</dd>`).join('')}<dt>People in this cell</dt><dd>${num(grid.population[i])}</dd></dl>`;
}
const verdict = s => S.params.method === 'all' ? (s >= 99.9 ? 'Meets every condition' : 'Does not meet every condition') : `${model.classes[classOf(s)].label} risk, ${num(s)} out of 100`;
function picked() {
  if (S.editing) return form(S.editing);
  const p = S.picked;
  if (!p) return '<p class="soft">Click the map to see what makes a place risky, or click an asset to view and edit it.</p>';
  const a = p.asset_id && S.assets.find(x => x.asset_id === p.asset_id), i = p.cell;
  if (i < 0 && !a) return '<div class="card"><h3>No data here</h3><p>This point is on open water or outside Greater Accra.</p></div>';
  const score = i < 0 ? '<p>No terrain data at this point.</p>' : `<p><strong>${verdict(S.scores[i])}</strong></p>${breakdown(i)}`;
  if (!a) return `<div class="card"><h3>${esc(nameOf(grid.district_id[i]))}</h3>${score}<div class="row"><button id="add-here">Add asset here</button><button id="close">Close</button></div></div>`;
  return `<div class="card"><h3>${esc(a.name)}</h3><p class="soft">${esc(a.asset_id)}, ${a.category}, ${esc(nameOf(a.district_id))}</p>${score}
    <dl><dt>Condition</dt><dd>${esc(a.condition ?? 'Not recorded')}</dd><dt>Value</dt><dd>${a.value_ghs == null ? 'Not recorded' : 'GHS ' + num(a.value_ghs)}</dd><dt>Department</dt><dd>${esc(a.department ?? 'Not recorded')}</dd><dt>Source</dt><dd>${esc(a.source_system)}, version ${a.version}</dd></dl>
    <div class="row"><button class="main" id="edit">Edit asset</button><button id="close">Close</button></div></div>`;
}
function form(a) {
  const isNew = a.version == null, sel = (id, list, v, none) => `<select id="a-${id}">${none ? `<option value="">${none}</option>` : ''}${list.map(x => `<option value="${x}" ${x === v ? 'selected' : ''}>${cap(x)}</option>`).join('')}</select>`;
  const inp = (id, extra = '') => `<input id="a-${id}" value="${esc(a[id])}" ${extra}>`;
  return `<form class="card" id="asset-form"><h3>${isNew ? 'Add asset' : 'Edit asset'}</h3>
    <label class="field">Asset ID${inp('asset_id', isNew ? 'required' : 'readonly')}</label><label class="field">Name${inp('name', 'required')}</label>
    <label class="field">Type${sel('category', rules.categories, a.category)}</label><label class="field">Condition${sel('condition', rules.conditions, a.condition, 'Not recorded')}</label>
    <label class="field">Value (GHS)${inp('value_ghs', 'inputmode="decimal"')}</label><label class="field">Department${inp('department')}</label>
    <div class="row even"><label class="field">Longitude${inp('lon', 'inputmode="decimal" required')}</label><label class="field">Latitude${inp('lat', 'inputmode="decimal" required')}</label></div>
    <button type="button" id="relocate">Pick location on the map</button><p class="error" id="form-error" role="alert"></p>
    <div class="row"><button class="main">Save asset</button><button type="button" id="cancel">Cancel</button>${isNew ? '' : '<button type="button" class="danger" id="delete">Delete</button>'}</div></form>`;
}
const readForm = () => ({ ...S.editing, ...Object.fromEntries(['asset_id', 'name', 'category', 'condition', 'value_ghs', 'department', 'lon', 'lat'].map(k => [k, $(`#a-${k}`).value.trim() || null])) });
const pick = at => { if (S.editing) return; S.picked = { cell: nearest(at.lng, at.lat) }; map.pin(at); if (S.view !== 'map') location.hash = 'map'; else answers(); };
const pickAsset = (id, zoom) => {
  if (S.editing) return;
  const a = S.assets.find(x => x.asset_id === id);
  S.picked = { asset_id: id, cell: a.cell }; map.pin([a.lat, a.lon]);
  if (zoom) map.map.setView([a.lat, a.lon], 14);
  if (S.view !== 'map') location.hash = 'map'; else answers();
};
const chooseDistrict = (id, zoom = true) => { S.district = id; map.selectDistrict(id, zoom); gauge(); answers(); };
const startAdd = at => { S.editing = { asset_id: `NEW-${Date.now().toString(36).toUpperCase()}`, category: 'other', lon: at.lng.toFixed(5), lat: at.lat.toFixed(5) }; map.pin(at); hint(); answers(); };
const close = () => { S.editing = S.picked = null; map.pin(); hint(); map.stop(); answers(); };
async function save(e) {
  e.preventDefault();
  const a = readForm(), button = $('.main', e.target);
  button.disabled = true; $('#form-error').textContent = '';
  try {
    for (const k of ['value_ghs', 'lon', 'lat']) if (a[k] != null) { a[k] = Number(String(a[k]).replaceAll(',', '')); if (!Number.isFinite(a[k])) throw new Error('Value, longitude and latitude must be numbers'); }
    const saved = await back.saveAsset(a);
    S.editing = null; S.edited = true;
    await loadAssets(); paintMap(); controls(); pickAsset(saved.asset_id); toast('Asset saved');
  } catch (err) { button.disabled = false; $('#form-error').textContent = err.message; }
}

/* ---------- database view ---------- */
const table = (columns, rows, limit = 500) => `<div class="scroll" tabindex="0"><table><thead><tr>${columns.map((c, i) => `<th class="${typeof rows[0]?.[i] === 'number' ? 'n' : ''}">${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows.slice(0, limit).map(r => `<tr>${r.map(v => `<td class="${typeof v === 'number' ? 'n' : ''}">${v == null ? '<span class="soft">null</span>' : esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
async function databaseView(el) {
  el.innerHTML = `<h2>Spatial database</h2><p class="lead">${back.mode === 'server' ? 'One GeoPackage file holds every layer. QGIS can open the same file.' : 'Every layer in one SQL database, running here in your browser.'}</p><p id="db-wait">Opening the database…</p>`;
  const [tables, health] = await Promise.all([back.tables(), back.health()]);
  if (S.view !== 'database') return;
  $('#db-wait').outerHTML = `<div class="split"><div class="side" id="tables"></div><div><div id="table-info"></div>
    <h3>Query</h3><label class="field" for="saved">Start from a saved query<select id="saved">${shared.queries.map((q, i) => `<option value="${i}">${esc(q.name)}</option>`).join('')}</select></label>
    <textarea id="sql" rows="9" spellcheck="false" aria-label="SQL query"></textarea>
    <div class="row" style="margin-top:8px"><button class="main" id="run">Run query</button><span class="soft">Read only. Ctrl+Enter also runs it.</span></div><div id="result"></div></div></div>
    <h3>Quality checks</h3><ul class="checks" id="checks"></ul>
    <h3>Upkeep</h3><p>Integrity check: <span class="${health.integrity === 'ok' ? 'good' : 'error'}">${health.integrity === 'ok' ? 'passed' : esc(health.integrity)}</span>${health.size_bytes ? `. File size ${num(health.size_bytes / 1e6, 1)} MB. ${health.backups.length ? `Latest backup ${esc(health.backups[0].name)}.` : 'No backups yet.'}` : ''}</p>
    ${back.mode === 'server' ? '<button id="backup">Back up now</button>' : '<p class="soft">Backups need the Python server. This demo forgets changes when you reload.</p>'}`;
  const info = () => {
    const t = tables.find(x => x.name === S.table) ?? tables[0];
    $('#tables').innerHTML = tables.map(x => `<button data-table="${x.name}" aria-pressed="${x === t}">${x.name}<span>${num(x.rows)}</span></button>`).join('');
    $('#table-info').innerHTML = `<h3 style="margin-top:0">${t.name}</h3><p>${esc(t.source?.description ?? { asset_history: 'Every change to an asset, written by database triggers', import_run: 'One row per completed import', source: 'Where each layer came from' }[t.name] ?? '')}</p>
      <dl><dt>Geometry</dt><dd>${t.geometry ? cap(t.geometry.toLowerCase()) + ', WGS 84 (EPSG:4326)' : 'None'}</dd><dt>Indexes</dt><dd>${t.indexes.join(', ') || 'None'}</dd>${t.source ? `<dt>Origin</dt><dd>${esc(t.source.origin)}</dd><dt>Licence</dt><dd>${esc(t.source.licence)}</dd><dt>Detail</dt><dd>${esc(t.source.resolution)}</dd>` : ''}</dl>
      <p>${t.columns.map(c => `<code>${c.name}</code> <small>${c.type.toLowerCase()}</small>`).join('&ensp; ')}</p><button data-peek="${t.name}">Show first rows</button>`;
  };
  info();
  $('#tables').onclick = e => { const b = e.target.closest('[data-table]'); if (b) { S.table = b.dataset.table; info(); } };
  $('#table-info').onclick = e => { const b = e.target.closest('[data-peek]'); if (b) { $('#sql').value = `SELECT * FROM ${b.dataset.peek} LIMIT 20`; run(); } };
  const sql = $('#sql');
  sql.value = memory.get('sql', shared.queries[1].sql); $('#saved').value = Math.max(0, shared.queries.findIndex(q => q.sql === sql.value));
  $('#saved').onchange = e => { sql.value = shared.queries[e.target.value].sql; run(); };
  sql.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); run(); } };
  $('#run').onclick = () => run();
  async function run(text = sql.value) {
    memory.set('sql', sql.value);
    const out = $('#result');
    out.innerHTML = '<p>Running…</p>';
    out.scrollIntoView({ block: 'nearest' });
    await new Promise(r => setTimeout(r, 20));
    try {
      const r = S.sqlResult = await back.query(text);
      out.innerHTML = `<p style="margin-top:12px">${r.truncated ? 'First 500 rows' : `${num(r.rows.length)} ${r.rows.length === 1 ? 'row' : 'rows'}`} in ${num(r.ms)} ms</p>${r.rows.length ? table(r.columns, r.rows) : ''}<div class="row">${r.geometry ? '<button id="show">Show on map</button>' : ''}${r.rows.length ? '<button id="copy-result">Copy as CSV</button>' : ''}</div>`;
      if (r.geometry) $('#show').onclick = () => { location.hash = 'map'; setTimeout(() => { map.showFound(r.geometry); hint(`${r.geometry.filter(Boolean).length} features from your query`, 'Clear', map.clearFound); }, 60); };
      if (r.rows.length) $('#copy-result').onclick = () => copy(toCsv(r.columns, r.rows), 'the result');
    } catch (e) { out.innerHTML = '<p class="error" role="alert" style="margin-top:12px"></p>'; out.firstChild.textContent = e.message; }
  }
  const checks = $('#checks');
  checks.onclick = e => { const b = e.target.closest('[data-check]'); if (b) { sql.value = shared.checks[b.dataset.check].sql; sql.scrollIntoView({ block: 'center' }); run(); } };
  for (const [i, c] of shared.checks.entries()) {
    const li = document.createElement('li');
    li.innerHTML = `<strong>…</strong><div>${esc(c.name)}<br><small>${esc(c.why)}</small></div><span></span>`;
    checks.append(li);
    try {
      const n = (await back.query(`SELECT count(*) FROM (${c.sql})`)).rows[0][0];
      li.firstChild.textContent = num(n);
      li.lastChild.outerHTML = n ? `<button data-check="${i}">Show rows</button>` : '<span class="good">Passed</span>';
    } catch (e) { li.lastChild.outerHTML = `<span class="error">${esc(e.message)}</span>`; }
    if (S.view !== 'database') return;
    await new Promise(r => setTimeout(r));
  }
  if ($('#backup')) $('#backup').onclick = async e => { e.target.disabled = true; try { toast(`Backed up to ${(await back.backup()).name}`); databaseView(el); } catch (err) { toast(err.message); e.target.disabled = false; } };
}

/* ---------- CSV ---------- */
const toCsv = (columns, rows) => [columns, ...rows].map(r => r.map(v => {
  const s = String(v ?? ''), safe = typeof v === 'string' && /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}).join(',')).join('\n');
function fromCsv(text) {
  const rows = [[]]; let cell = '', quoted = false;
  text = text.replace(/^\ufeff/, '');
  const first = text.slice(0, text.search(/\r?\n|$/)), sep = [',', ';', '\t'].sort((a, b) => first.split(b).length - first.split(a).length)[0];
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) { if (c === '"') { if (text[i + 1] === '"') { cell += c; i++; } else quoted = false; } else cell += c; }
    else if (c === '"' && !cell) quoted = true;
    else if (c === sep) { rows.at(-1).push(cell); cell = ''; }
    else if (c === '\n') { rows.at(-1).push(cell.replace(/\r$/, '')); cell = ''; rows.push([]); }
    else cell += c;
  }
  rows.at(-1).push(cell.replace(/\r$/, ''));
  return rows.filter(r => r.some(c => c.trim()));
}

/* ---------- systems view ---------- */
const FIELDS = [['asset_id', 'Asset ID', /asset.?(no|id|num)|^id$|code/i], ['name', 'Name', /name|descr|title/i], ['category', 'Type', /class|categ|type/i], ['condition', 'Condition', /cond/i], ['value_ghs', 'Value (GHS)', /value|cost|ghs/i], ['department', 'Department', /dep|owner|unit/i], ['lon', 'Longitude', /^lon|lng|^x$|east/i], ['lat', 'Latitude', /^lat|^y$|north/i]];
const FEEDS = [
  ['District risk table', 'api/risk/districts?format=csv', 'Excel or Power BI: Get data from web, then refresh on a schedule.'],
  ['Assets on high-risk ground', 'api/risk/assets?exposed_only=true&format=csv', 'Asset management: a list to prioritise inspections.'],
  ['Risk at a point', 'api/risk/point?lon=-0.2076&lat=5.57', 'Permit or customer systems: one call per address.'],
  ['All map layers, OGC API Features', 'ogc', 'QGIS: Layer, Add Layer, Add WFS / OGC API Features Layer. ArcGIS Pro: New OGC API server.'],
  ['API reference', 'docs', 'Every endpoint, with a form to try each one.'],
];
function systemsView(el) {
  const base = back.mode === 'server' ? new URL('.', location.href).href : 'http://localhost:8000/';
  el.innerHTML = `<h2>Other systems</h2><p class="lead">Bring records in from an asset register, ERP or spreadsheet, and give risk results back to the tools people already use.</p>
    <h3>Bring assets in</h3><p class="prose">Choose a CSV export. Rows are matched on asset ID: known assets are updated, new ones are added, and rows with problems are listed instead of loaded.</p>
    <div class="row"><input type="file" id="csv-file" accept=".csv,text/csv" style="width:auto;max-width:100%" aria-label="CSV file"><button id="sample">Use the sample register</button></div>
    <div id="mapping"></div><div id="import-result"></div>
    <h3>Take results out</h3>${back.mode === 'server' ? '' : '<p class="soft">These addresses work once the Python server runs on your computer. The Guide explains how.</p>'}
    <div class="scroll" style="max-height:none" tabindex="0"><table><thead><tr><th>Feed</th><th>Address</th><th>Use it in</th><th></th></tr></thead><tbody>${FEEDS.map(([n, p, u]) => `<tr><td><strong>${n}</strong></td><td>${back.mode === 'server' ? `<a href="${base + p}" target="_blank" rel="noopener"><code>${base + p}</code></a>` : `<code>${base + p}</code>`}</td><td>${u}</td><td><button data-copy="${base + p}">Copy</button></td></tr>`).join('')}</tbody></table></div>
    ${back.needsKey ? '<h3>API key</h3><label class="field" for="api-key" style="max-width:380px">This server needs a key for changes. It is kept until you close the tab.<input id="api-key" type="password" autocomplete="off"></label><button id="save-key">Use this key</button>' : ''}
    <h3>Import history</h3><div id="runs"><button id="load-runs">Show past imports</button></div>`;
  $('#csv-file').onchange = async e => { const f = e.target.files[0]; if (f) mapping(f.name.replace(/\.csv$/i, ''), await f.text()); };
  $('#sample').onclick = async () => mapping('Sample asset register', await (await fetch('snapshot/asset_register_sample.csv')).text());
  $$('[data-copy]').forEach(b => { b.onclick = () => copy(b.dataset.copy, 'the address'); });
  $('#load-runs').onclick = runs;
  if ($('#save-key')) $('#save-key').onclick = () => { sessionStorage.setItem('gis-key', $('#api-key').value); toast('Key saved for this tab'); };
  if (S.import) mapping(S.import.name, S.import.text);
}
async function runs() {
  const r = await back.query('SELECT ran_at, source_system, created, updated, unchanged, rejected FROM import_run ORDER BY id DESC');
  if ($('#runs')) $('#runs').innerHTML = r.rows.length ? table(r.columns, r.rows) : '<p>No imports yet.</p>';
}
function mapping(name, text) {
  const rows = fromCsv(text), head = rows.shift() ?? [], el = $('#mapping');
  S.import = { name, text };
  $('#import-result').innerHTML = '';
  if (!rows.length) { el.innerHTML = '<p class="error" role="alert">This file has no data rows. Export it again with a header row and at least one record.</p>'; return; }
  const guess = FIELDS.map(([, , re]) => head.findIndex(h => re.test(h.trim())));
  el.innerHTML = `<p style="margin-top:14px"><strong>${esc(name)}</strong>, ${num(rows.length)} rows. Check that each field is matched to the right column.</p>
    <label class="field" for="source-name" style="max-width:380px">Source system<input id="source-name" value="${esc(name)}"></label>
    <div class="map-fields">${FIELDS.map(([id, l], i) => `<label class="field" for="m-${id}">${l}<select id="m-${id}"><option value="-1">Not in this file</option>${head.map((h, j) => `<option value="${j}" ${j === guess[i] ? 'selected' : ''}>${esc(h)}</option>`).join('')}</select></label>`).join('')}</div>
    <button class="main" id="check-import">Check rows</button>`;
  $('#check-import').onclick = () => send(true);
  el.onchange = () => { $('#import-result').innerHTML = ''; };
  async function send(dry) {
    const cols = FIELDS.map(([id]) => [id, +$(`#m-${id}`).value]), source = $('#source-name').value.trim() || name;
    const body = rows.map(r => Object.fromEntries(cols.filter(([, j]) => j >= 0).map(([id, j]) => [id, r[j] ?? ''])));
    const out = $('#import-result');
    out.innerHTML = `<p style="margin-top:12px">${dry ? 'Checking' : 'Loading'} ${num(rows.length)} rows…</p>`;
    try {
      const r = await back.importRows(source, body, dry), c = r.counts, bad = r.rows.filter(x => x.status === 'rejected');
      S.lastImport = r;
      out.innerHTML = `<div class="figures" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr));max-width:720px">${[['created', dry ? 'to add' : 'added'], ['updated', dry ? 'to update' : 'updated'], ['unchanged', 'already up to date'], ['rejected', 'need fixing']].map(([k, l]) => `<div><strong>${num(c[k])}</strong>${l}</div>`).join('')}</div>
        ${bad.length ? `<p>These rows ${dry ? 'will be left out' : 'were left out'}. Fix them in the source system and import again.</p>${table(['Row', 'Asset ID', 'Problem'], bad.map(b => [b.row, b.asset_id, b.reason]))}` : ''}
        ${dry && c.created + c.updated ? `<button class="main" id="write">Load ${num(c.created + c.updated)} rows</button>` : ''}`;
      if ($('#write')) $('#write').onclick = () => send(false);
      if (!dry) { await loadAssets(); paintMap(); toast(`Loaded ${num(c.created + c.updated)} rows from ${source}`); runs(); }
    } catch (e) { out.innerHTML = '<p class="error" role="alert"></p>'; out.firstChild.textContent = e.message; }
  }
}

/* ---------- guide ---------- */
const TASKS = [
  { id: 'point', title: 'Read the risk at a place', go: 'map', text: 'On the Map, click anywhere in Weija Gbawe that is shaded dark red. The panel shows the four factors behind the score. Low ground beside a drain scores highest.', ok: () => S.picked?.cell >= 0 && nameOf(grid.district_id[S.picked.cell]) === 'Weija Gbawe' && S.scores[S.picked.cell] >= threshold() },
  { id: 'water', title: 'Raise the water', go: 'map', text: 'Drag the staff gauge to 3 m. Blue marks ground up to 3 m above the drain it flows into. Read off how many people live there.', ok: () => S.water === 3 },
  { id: 'model', title: 'Change the model', go: 'risk', text: 'On Risk, choose Notebook rule, then raise Ground elevation to 15 m. Watch which districts climb the ranking: the answer depends on the thresholds you choose.', ok: () => S.params.method === 'all' && S.params.threshold.elevation === 15 },
  { id: 'sql', title: 'Ask the database', go: 'database', text: 'In Database, write a query that returns one number: how many health assets are in Tema West. Join <code>assets</code> to <code>districts</code> on <code>district_id</code>.', ok: () => { const d = districts.find(x => x.name === 'Tema West'), n = S.assets.filter(a => a.category === 'health' && a.district_id === d.district_id).length, r = S.sqlResult; return r?.rows.length === 1 && r.rows[0].length === 1 && r.rows[0][0] === n; } },
  { id: 'import', title: 'Check an import', go: 'systems', text: 'In Systems, use the sample register and check its rows. Four rows are rejected. Find out why each one failed before you load the rest.', ok: () => S.lastImport?.counts.rejected === 4 },
  { id: 'edit', title: 'Edit an asset', go: 'map', text: 'Click any asset on the Map, edit its condition and save. Then run the saved query “Latest asset changes” to see the history entry the database wrote.', ok: () => S.edited === true },
];
const DOCS = [['training', 'Training exercises'], ['user-guide', 'User guide'], ['technical', 'Technical reference'], ['admin', 'Administration'], ['dictionary', 'Data dictionary']];
const MEANING = { hand: 'Metres above the drainage cell that water from here flows into', stream_dist: 'Mean metres to the nearest modelled stream', elevation: 'Median metres above sea level', slope: 'Mean slope in degrees', population: 'Modelled residents', road_m: 'Metres of main road in the cell', district_id: 'Links to districts', asset_id: 'Unique ID, used to match imports', version: 'Goes up by one with each edit; stops two people overwriting each other', source_system: 'System that last wrote the record', updated_at: 'Last change, UTC', value_ghs: 'Replacement value in Ghana cedis', condition: 'good, fair or poor', department: 'Responsible department', category: 'Asset type', stream_order: 'Strahler order; higher means more tributaries', area_km2: 'Area in square kilometres', before_json: 'Values before the change', after_json: 'Values after the change', geom: 'Shape, WGS 84', fid: 'Row number', class: 'Type in the source data', kind: 'City, town, suburb or village', layer: 'Table name', built_on: 'Date the database was built' };
async function guideView(el) {
  el.innerHTML = `<h2>Guide</h2><div class="split"><div class="side" id="docs">${DOCS.map(([id, t]) => `<button data-doc="${id}" aria-pressed="${S.doc === id}">${t}${id === 'training' ? `<span>${S.done.length}/${TASKS.length}</span>` : ''}</button>`).join('')}</div><article class="prose" id="doc"><p>Loading…</p></article></div>`;
  $('#docs').onclick = e => { const b = e.target.closest('[data-doc]'); if (b) { S.doc = b.dataset.doc; guideView(el); el.scrollTop = 0; } };
  const doc = $('#doc'), id = S.doc;
  if (id === 'training') {
    const now = TASKS.filter(t => !S.done.includes(t.id) && t.ok()).map(t => t.id);
    if (now.length) { S.done.push(...now); memory.set('done', S.done); return guideView(el); }
    const mark = done => `<svg viewBox="0 0 30 30" role="img" aria-label="${done ? 'Done' : 'Not done yet'}"><rect x="1.5" y="1.5" width="27" height="27" rx="3" fill="${done ? 'var(--staff)' : 'none'}" stroke="${done ? '#14130c' : 'var(--soft)'}" stroke-width="2"/>${done ? '<path d="M8 15.5l5 5 9-11" fill="none" stroke="#14130c" stroke-width="3.5"/>' : ''}</svg>`;
    doc.innerHTML = `<h1>Learn the dashboard by using it</h1><p>Six exercises, about five minutes each. Do the step, come back here, and it is ticked off once the dashboard sees the result.</p>${TASKS.map(t => `<div class="task">${mark(S.done.includes(t.id))}<div><h3>${t.title}</h3><p>${t.text}</p><a class="button" href="#${t.go}">Go to ${cap(t.go)}</a></div></div>`).join('')}${S.done.length ? '<button id="again">Start again</button>' : ''}`;
    if ($('#again')) $('#again').onclick = () => { S.done = []; S.sqlResult = S.lastImport = S.picked = null; S.edited = false; memory.set('done', []); guideView(el); };
  } else if (id === 'dictionary') {
    const tables = await back.tables();
    if (S.doc !== id || S.view !== 'guide') return;
    doc.innerHTML = `<h1>Data dictionary</h1><p>Read live from the database.</p>${tables.map(t => `<h2>${t.name}</h2><p>${esc(t.source?.description ?? '')} ${num(t.rows)} rows.</p><table><tbody>${t.columns.map(c => `<tr><td><code>${c.name}</code></td><td>${c.type.toLowerCase()}</td><td>${MEANING[c.name] ?? ''}</td></tr>`).join('')}</tbody></table>`).join('')}`;
  } else {
    if (!window.marked) await addScript('vendor/marked.min.js');
    const text = await (await fetch(`docs/${id}.md`)).text();
    if (S.doc === id && S.view === 'guide') doc.innerHTML = marked.parse(text);
  }
}

/* ---------- routing and events ---------- */
const VIEWS = { map: 1, risk: 1, database: databaseView, systems: systemsView, guide: guideView };
function route() {
  const v = location.hash.slice(1);
  S.view = v in VIEWS ? v : 'map';
  $$('header nav a').forEach(a => a.hash === `#${S.view}` ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  const page = typeof VIEWS[S.view] === 'function';
  $('#page').hidden = !page; $('#workspace').hidden = page;
  $('#gauge').hidden = S.view === 'risk';
  if (S.view === 'risk' && S.water) { S.water = 0; $('#water').value = 0; compute(); paintMap(); gauge(); }
  if (page) Promise.resolve(VIEWS[S.view]($('#page'))).catch(e => { $('#page').innerHTML = '<h2>This view could not load</h2><p class="error"></p>'; $('#page .error').textContent = e.message; });
  else { map.map.invalidateSize(); controls(); answers(); }
  scrollTo(0, 0); $('#page').scrollTop = 0;
}
let frame;
const refresh = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(() => { compute(); paintMap(); gauge(); if (!S.editing) answers(); }); };

function wire() {
  addEventListener('hashchange', route);
  $('#water').oninput = e => { S.water = +e.target.value; refresh(); };
  $('#controls').addEventListener('input', e => {
    const t = e.target, [, kind, f] = t.id.match(/^(w|t|use)-(.+)$/) ?? [];
    if (t.id === 'search') return search(t.value);
    if (t.name === 'scenario') { S.params = structuredClone(model.scenarios.find(s => s.id === t.value)); controls(); $(`[name=scenario][value=${t.value}]`).focus(); return refresh(); }
    if (kind) {
      if (kind === 't') S.params.threshold[f] = +t.value; else S.params.weight[f] = kind === 'use' ? 100 * t.checked : +t.value;
      if (S.params.id !== 'custom') { S.params.id = 'custom'; controls(); $(`#${t.id}`).focus(); } else outputs();
      return refresh();
    }
    if (t.dataset.layer) { S.layers[t.dataset.layer] = t.checked; memory.set('layers', S.layers); if (t.dataset.layer === 'risk') paintMap(false); else { map.toggle(t.dataset.layer, t.checked); key(); } }
    if (t.dataset.cat) { S.categories[t.checked ? 'add' : 'delete'](t.dataset.cat); paintMap(); }
  });
  $('#controls').addEventListener('click', e => {
    const id = e.target.id;
    if (id === 'reset') { S.params = structuredClone(model.scenarios[0]); controls(); refresh(); }
    if (id === 'measure') { map.measure(m => hint(m < 1000 ? `${num(m)} m` : `${num(m / 1000, 2)} km`, 'Finish')); hint('Click points along the route to measure', 'Cancel'); }
    if (id === 'add') { map.pick(startAdd); hint('Click the map where the asset is', 'Cancel'); }
  });
  $('#answers').addEventListener('change', e => { if (e.target.id === 'district') chooseDistrict(+e.target.value); if (e.target.name === 'rank') { S.rank = e.target.value; answers(); } });
  $('#answers').addEventListener('submit', save);
  $('#answers').addEventListener('click', async e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.district) { const top = $('#answers').scrollTop; chooseDistrict(+b.dataset.district === S.district ? 0 : +b.dataset.district); $('#answers').scrollTop = top; }
    if (b.dataset.asset) pickAsset(b.dataset.asset, true);
    if (b.dataset.only) { S.categories = new Set([b.dataset.only]); controls(); paintMap(); }
    if (b.id === 'close' || b.id === 'cancel') { const id = S.editing?.version != null && S.editing.asset_id; close(); if (id) pickAsset(id); }
    if (b.id === 'edit') { S.editing = { ...S.assets.find(a => a.asset_id === S.picked.asset_id) }; answers(); }
    if (b.id === 'add-here') { const i = S.picked.cell; startAdd({ lat: grid.lat[i], lng: grid.lon[i] }); }
    if (b.id === 'relocate') { S.editing = readForm(); map.pick(at => { Object.assign(S.editing, { lon: at.lng.toFixed(5), lat: at.lat.toFixed(5) }); map.pin(at); hint(); answers(); }); hint('Click the new location', 'Cancel'); }
    if (b.id === 'delete') {
      if (b.textContent === 'Delete') { b.textContent = 'Delete for good?'; return; }
      try { await back.deleteAsset(S.editing); S.editing = null; await loadAssets(); paintMap(); controls(); close(); toast('Asset deleted'); } catch (err) { $('#form-error').textContent = err.message; }
    }
    if (b.id === 'copy-districts') copy(toCsv(['district', 'population', 'people_exposed', 'share_exposed_pct', 'area_exposed_km2', 'roads_exposed_km'],
      districts.map(d => { const x = S.stats[d.district_id]; return [d.name, Math.round(x.total), Math.round(x.people), +(100 * x.people / x.total).toFixed(1), +(x.cells * .0576).toFixed(1), +(x.road / 1000).toFixed(1)]; })), 'the district table');
  });
  const retheme = () => { theme(); map.restyle(); paintMap(); };
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', retheme);
  new MutationObserver(retheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  new ResizeObserver(() => { if (S.view === 'map' || S.view === 'risk') map.map.invalidateSize(); }).observe($('#stage'));
}

(async () => {
  theme();
  [model, rules, shared] = await Promise.all(['model', 'assets', 'queries'].map(n => getJson(`shared/${n}.json`)));
  const meta = await getJson('api/meta').catch(() => null);
  back = meta?.mode === 'server' ? serverBackend(meta) : demoBackend(rules, addScript);
  $('#mode').textContent = back.mode === 'server' ? 'Connected to the live database' : 'Demo: changes last until you reload';
  const names = ['districts', 'surroundings', 'water', 'streams', 'waterways', 'roads', 'places'];
  const [g, ...layers] = await Promise.all([back.grid(), ...names.map(n => back.layer(n))]);
  grid = g.columns;
  grid.lon.forEach((lon, i) => { const k = Math.floor(lon / .005) * 1e5 + Math.floor(grid.lat[i] / .005); buckets.has(k) ? buckets.get(k).push(i) : buckets.set(k, [i]); });
  const data = Object.fromEntries(names.map((n, i) => [n, layers[i]]));
  districts = data.districts.features.map(f => f.properties).sort((a, b) => a.name.localeCompare(b.name));
  S.places = data.places.features.map(f => ({ name: f.properties.name, kind: f.properties.kind, at: [f.geometry.coordinates[1], f.geometry.coordinates[0]] }));
  const saved = memory.get('params');
  S.params = saved && model.factors.every(f => f.id in (saved.threshold ?? {}) && f.id in (saved.weight ?? {})) ? saved : structuredClone(model.scenarios[0]);
  S.layers = { ...LAYER_DEFAULT, ...memory.get('layers', {}) };
  if (back.mode !== 'server') S.layers.osm = false;
  S.categories = new Set(rules.categories);
  $('#gauge .staff').insertAdjacentHTML('afterbegin', [1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => `<i style="bottom:${n * 10}%">${n}</i>`).join(''));
  map = createMap($('#leaflet'), { onPick: pick, onAsset: pickAsset });
  document.body.classList.add('ready');
  for (const [k, v] of Object.entries(S.layers)) if (k !== 'risk' && k !== 'osm') map.toggle(k, v);
  map.start({ ...data, grid: g });
  if (S.layers.osm) map.toggle('osm', true);
  await loadAssets(); paintMap(); wire(); gauge(); route();
})().catch(e => { const l = $('#loading'); l.className = 'error'; l.textContent = `The dashboard could not start: ${e.message}. Reload the page to try again.`; console.error(e); });
}
