/* Two back ends with one interface.
   serverBackend talks to the Python API. demoBackend runs the same SQL schema in the
   browser with sql.js, so the hosted copy works without a server; its edits last until reload. */
const getJson = async path => {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`Could not load ${path} (${r.status})`);
  return r.json();
};

function serverBackend(meta) {
  const call = async (method, path, body) => {
    const headers = { 'Content-Type': 'application/json' };
    const key = sessionStorage.getItem('gis-key');
    if (key) headers['X-API-Key'] = key;
    const r = await fetch(path, { method, headers, body: body && JSON.stringify(body) });
    const data = r.status === 204 ? null : await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `The server could not do that (${r.status})`);
    return data;
  };
  const asset = id => `api/assets/${encodeURIComponent(id)}`;
  return {
    mode: 'server', needsKey: meta.needs_key,
    layer: name => getJson(`api/layers/${name}`),
    grid: () => getJson('api/grid'),
    tables: () => getJson('api/db/tables'),
    query: sql => call('POST', 'api/db/query', { sql }),
    health: () => getJson('api/db/health'),
    backup: () => call('POST', 'api/db/backup'),
    saveAsset: ({ asset_id, ...a }) => call('PUT', asset(asset_id), a),
    deleteAsset: a => call('DELETE', `${asset(a.asset_id)}?version=${a.version}`),
    importRows: (source_system, rows, dry_run) => call('POST', 'api/import/assets', { source_system, rows, dry_run }),
  };
}

/* ---------- geometry for the browser database: GeoJSON text in, the same functions as app/gpkg.py ---------- */
const Geo = (() => {
  const M = 111195.08, rad = Math.PI / 180, cache = new Map();
  const parse = t => {
    if (t == null) return null;
    let g = cache.get(t);
    if (!g) { g = JSON.parse(t); if (cache.size > 20000) cache.clear(); cache.set(t, g); }
    return g;
  };
  const polys = g => g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
  const paths = g => ({ Point: () => [[g.coordinates]], LineString: () => [g.coordinates], MultiLineString: () => g.coordinates })[g.type]?.() ?? polys(g).flat();
  const inRing = ([x, y], ring) => {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if (yi > y !== yj > y && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  };
  const within = (p, g) => polys(g).some(rings => inRing(p, rings[0]) && !rings.slice(1).some(h => inRing(p, h)));
  const toSegment = ([px, py], [ax, ay], [bx, by], k) => {
    const dx = (bx - ax) * k, dy = by - ay, ex = (px - ax) * k, ey = py - ay, l = dx * dx + dy * dy;
    const t = l ? Math.max(0, Math.min(1, (ex * dx + ey * dy) / l)) : 0;
    return Math.hypot(ex - t * dx, ey - t * dy) * M;
  };
  const distance = (a, b) => {
    const pa = paths(a), pb = paths(b), k = Math.cos(pa[0][0][1] * rad);
    if (within(pa[0][0], b) || within(pb[0][0], a)) return 0;
    let best = Infinity;
    const scan = (from, to) => { for (const p of from.flat()) for (const path of to) for (let i = 0; i < path.length; i++) best = Math.min(best, toSegment(p, path[Math.max(0, i - 1)], path[i], k)); };
    scan(pa, pb);
    if (a.type !== 'Point') scan(pb, pa);
    return best;
  };
  const bounds = g => paths(g).flat().reduce((b, [x, y]) => [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x), Math.max(b[3], y)], [Infinity, Infinity, -Infinity, -Infinity]);
  const scaleOf = g => { const b = bounds(g); return Math.cos((b[1] + b[3]) / 2 * rad); };
  const ringArea = (r, k) => Math.abs(r.reduce((s, [x, y], i) => { const [u, v] = r[(i + 1) % r.length]; return s + x * v - u * y; }, 0) / 2) * k * M * M;
  const area = g => { const k = scaleOf(g); return polys(g).reduce((s, [o, ...h]) => s + ringArea(o, k) - h.reduce((t, r) => t + ringArea(r, k), 0), 0) / 1e6; };
  const length = g => { const k = scaleOf(g); return paths(g).reduce((s, p) => s + p.slice(1).reduce((t, [x, y], i) => t + Math.hypot((x - p[i][0]) * k, y - p[i][1]) * M, 0), 0) / 1e3; };
  const side = (a, b, c) => Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
  const valid = g => polys(g).flat().every(r => {
    const n = r.length - 1;
    if (n < 3 || r[0][0] !== r[n][0] || r[0][1] !== r[n][1]) return false;
    for (let i = 0; i < n; i++) for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      if (side(r[i], r[i + 1], r[j]) * side(r[i], r[i + 1], r[j + 1]) < 0 && side(r[j], r[j + 1], r[i]) * side(r[j], r[j + 1], r[i + 1]) < 0) return false;
    }
    return true;
  });
  const wkt = g => {
    const s = c => typeof c[0] === 'number' ? c.join(' ') : `(${c.map(s).join(', ')})`;
    return `${g.type.toUpperCase()} ${g.type === 'Point' ? `(${s(g.coordinates)})` : s(g.coordinates)}`;
  };
  return { parse, within, distance, area, length, valid, wkt, bounds };
})();

function demoBackend(rules, addScript) {
  let ready;
  const layers = ['districts', 'streams', 'waterways', 'water', 'roads', 'places', 'assets', 'surroundings'];
  const store = {};
  const layer = name => store[name] ??= getJson(`snapshot/${name}.json`);
  const grid = () => store.grid ??= getJson('snapshot/grid.json');
  const kind = v => typeof v === 'number' ? (Number.isInteger(v) ? 'INTEGER' : 'REAL') : 'TEXT';

  const open = () => ready ??= (async () => {
    await addScript('vendor/sql-asm.js');
    const SQL = await initSqlJs({});
    const db = new SQL.Database();
    const f = (name, fn) => db.create_function(name, fn);
    const one = fn => g => g == null ? null : fn(Geo.parse(g));
    const two = fn => (a, b) => a == null || b == null ? null : fn(Geo.parse(a), Geo.parse(b));
    f('ST_X', one(g => g.coordinates[0])); f('ST_Y', one(g => g.coordinates[1]));
    f('ST_MinX', one(g => Geo.bounds(g)[0])); f('ST_MinY', one(g => Geo.bounds(g)[1]));
    f('ST_MaxX', one(g => Geo.bounds(g)[2])); f('ST_MaxY', one(g => Geo.bounds(g)[3]));
    f('ST_IsValid', one(g => +Geo.valid(g))); f('ST_IsEmpty', one(g => +!g.coordinates.length));
    f('ST_GeometryType', one(g => g.type)); f('ST_AsText', one(Geo.wkt));
    f('ST_Area_km2', one(Geo.area)); f('ST_Length_km', one(Geo.length));
    f('ST_Within', two((a, b) => +Geo.within(a.coordinates, b))); f('ST_Distance_m', two(Geo.distance));
    f('ST_MakePoint', (x, y) => x == null || y == null ? null : JSON.stringify({ type: 'Point', coordinates: [x, y] }));

    const fill = (name, columns, types, rows) => {
      db.run(`CREATE TABLE ${name} (${columns.map((c, i) => `${c} ${types[i]}`).join(', ')})`);
      const s = db.prepare(`INSERT INTO ${name} VALUES (${columns.map(() => '?').join(',')})`);
      for (const r of rows) s.run(r);
      s.free();
    };
    db.run('BEGIN');
    for (const name of layers) {
      const { features } = await layer(name);
      const keys = Object.keys(features[0].properties);
      const types = keys.map(k => k === 'value_ghs' ? 'REAL' : features.some(x => kind(x.properties[k]) === 'REAL') ? 'REAL' : kind(features[0].properties[k]));
      fill(name, ['fid', ...keys, 'geom'], ['INTEGER PRIMARY KEY', ...types, 'GEOMETRY'],
        features.map((x, i) => [i + 1, ...keys.map(k => x.properties[k] ?? null), JSON.stringify(x.geometry)]));
    }
    const { columns: g } = await grid(), keys = Object.keys(g).filter(k => k !== 'lon' && k !== 'lat');
    fill('grid', ['fid', ...keys, 'geom'], ['INTEGER PRIMARY KEY', ...keys.map(k => /_id|_m|dist/.test(k) ? 'INTEGER' : 'REAL'), 'GEOMETRY'],
      g.lon.map((x, i) => [i + 1, ...keys.map(k => g[k][i]), `{"type":"Point","coordinates":[${x},${g.lat[i]}]}`]));
    const sources = await getJson('snapshot/source.json'), sk = Object.keys(sources[0]);
    fill('source', sk, sk.map(() => 'TEXT'), sources.map(s => sk.map(k => s[k])));
    db.run('COMMIT');
    db.exec(await (await fetch('shared/schema.sql')).text());
    return db;
  })();

  const all = (db, sql, args = []) => {
    const s = db.prepare(sql, args), out = [];
    while (s.step()) out.push(s.getAsObject());
    s.free();
    return out;
  };
  const transaction = async fn => {
    const db = await open();
    db.run('BEGIN');
    try { const r = fn(db); db.run('COMMIT'); return r; } catch (e) { db.run('ROLLBACK'); throw e; }
  };

  /* Same rules and messages as clean_asset, locate and upsert in app/store.py. */
  const clean = raw => {
    const text = k => String(raw[k] ?? '').trim();
    const a = Object.fromEntries(['asset_id', 'name', 'category', 'condition', 'department'].map(k => [k, text(k) || null]));
    if (!a.asset_id) throw new Error('Asset ID is missing');
    if (!a.name) throw new Error('Name is missing');
    for (const [k, allowed] of [['category', rules.categories], ['condition', rules.conditions]]) {
      a[k] = a[k]?.toLowerCase() ?? null;
      if (a[k] && !allowed.includes(a[k])) throw new Error(`${k[0].toUpperCase()}${k.slice(1)} “${a[k]}” is not one of ${allowed.join(', ')}`);
    }
    if (!a.category) throw new Error('Category is missing');
    const number = (k, label) => {
      const t = text(k).replaceAll(',', '');
      if (!t) return null;
      if (!Number.isFinite(+t)) throw new Error(`${label} “${t}” is not a number`);
      return +t;
    };
    a.value_ghs = number('value_ghs', 'Value');
    if (a.value_ghs < 0) throw new Error('Value cannot be negative');
    a.lon = number('lon', 'Longitude'); a.lat = number('lat', 'Latitude');
    return a;
  };
  const locate = (shapes, lon, lat) => {
    const find = (x, y) => shapes.find(s => Geo.within([x, y], s.g))?.id;
    if (lon == null || lat == null) throw new Error('Coordinates are missing');
    const id = find(lon, lat);
    if (!id) throw new Error(find(lat, lon) ? 'Longitude and latitude look swapped' : 'Location is outside Greater Accra');
    return id;
  };
  const shapesOf = db => all(db, 'SELECT district_id AS id, geom FROM districts').map(d => ({ id: d.id, g: Geo.parse(d.geom) }));
  const current = (db, id) => all(db, 'SELECT *, ST_X(geom) lon, ST_Y(geom) lat FROM assets WHERE asset_id = ?', [id])[0];
  const editable = ['name', 'category', 'condition', 'value_ghs', 'department'];
  const stale = 'Someone else changed this asset. Reload it and try again.';
  const upsert = (db, a, shapes, source, version, dry) => {
    const old = current(db, a.asset_id);
    if (old && a.lon == null && a.lat == null) { a.lon = old.lon; a.lat = old.lat; }
    const district = locate(shapes, a.lon, a.lat);
    if (version != null && old?.version !== version) throw new Error(stale);
    const moved = !old || Math.max(Math.abs(old.lon - a.lon), Math.abs(old.lat - a.lat)) > 1e-6;
    if (old && !moved && editable.every(k => a[k] === old[k])) return 'unchanged';
    if (dry) return old ? 'updated' : 'created';
    const now = new Date().toISOString().slice(0, 19) + 'Z', geom = JSON.stringify({ type: 'Point', coordinates: [a.lon, a.lat] });
    const values = editable.map(k => a[k]);
    if (old) db.run(`UPDATE assets SET ${editable.map(k => `${k} = ?`).join(', ')}, district_id = ?, source_system = ?, version = version + 1, updated_at = ?, geom = ? WHERE fid = ?`,
      [...values, district, source, now, moved ? geom : old.geom, old.fid]);
    else db.run(`INSERT INTO assets (asset_id, ${editable.join(', ')}, district_id, source_system, version, updated_at, geom) VALUES (?,?,?,?,?,?,?,?,1,?,?)`,
      [a.asset_id, ...values, district, source, now, geom]);
    return old ? 'updated' : 'created';
  };

  return {
    mode: 'demo', needsKey: false, grid,
    async layer(name) {
      if (name !== 'assets' || !ready) return layer(name);
      return { features: all(await open(), 'SELECT * FROM assets').map(({ geom, fid, ...properties }) => ({ type: 'Feature', id: fid, properties, geometry: JSON.parse(geom) })) };
    },
    async tables() {
      const db = await open(), about = Object.fromEntries(all(db, 'SELECT * FROM source').map(s => [s.layer, s]));
      return all(db, "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").map(({ name }) => {
        const columns = all(db, `PRAGMA table_info(${name})`).map(c => ({ name: c.name, type: c.type }));
        const sample = columns.some(c => c.name === 'geom') ? all(db, `SELECT ST_GeometryType(geom) t FROM ${name} LIMIT 1`)[0].t : null;
        return { name, columns, rows: all(db, `SELECT count(*) n FROM ${name}`)[0].n, geometry: sample?.toUpperCase() ?? null, source: about[name] ?? null,
          indexes: all(db, `PRAGMA index_list(${name})`).map(i => i.name).filter(n => !n.startsWith('sqlite')) };
      });
    },
    async query(sql) {
      const db = await open(), start = performance.now(), rows = [], geometry = [];
      db.run('PRAGMA query_only = 1');
      let s;
      try {
        s = db.prepare(sql);
        const columns = s.getColumnNames();
        if (!columns.length) throw new Error('Only SELECT statements can run here.');
        while (rows.length <= 500 && s.step()) {
          let geom = null;
          rows.push(s.get().map((v, i) => {
            if (columns[i] !== 'geom' || v == null) return v;
            geom = JSON.parse(v);
            return geom.type;
          }));
          geometry.push(geom);
        }
        return { columns, rows: rows.slice(0, 500), truncated: rows.length > 500, geometry: geometry.some(Boolean) ? geometry.slice(0, 500) : null, ms: Math.round(performance.now() - start) };
      } catch (e) {
        throw new Error(/readonly/.test(e.message) ? 'Only SELECT statements can run here.' : e.message);
      } finally { s?.free(); db.run('PRAGMA query_only = 0'); }
    },
    async health() { return { integrity: all(await open(), 'PRAGMA quick_check')[0].quick_check }; },
    saveAsset: a => transaction(db => {
      if (a.version == null && current(db, a.asset_id)) throw new Error('An asset with this ID already exists.');
      upsert(db, clean(a), shapesOf(db), 'Dashboard', a.version, false);
      return current(db, a.asset_id);
    }),
    deleteAsset: a => transaction(db => {
      if (current(db, a.asset_id)?.version !== a.version) throw new Error(stale);
      db.run('DELETE FROM assets WHERE asset_id = ?', [a.asset_id]);
    }),
    importRows: (source, rows, dry) => transaction(db => {
      const shapes = shapesOf(db), seen = new Set();
      const results = rows.map((raw, i) => {
        const base = { row: i + 1, asset_id: String(raw.asset_id ?? '').trim() };
        try {
          const a = clean(raw);
          if (seen.has(a.asset_id)) throw new Error('This asset ID appears earlier in the file');
          seen.add(a.asset_id);
          return { ...base, status: upsert(db, a, shapes, source, null, dry) };
        } catch (e) { return { ...base, status: 'rejected', reason: e.message }; }
      });
      const counts = Object.fromEntries(['created', 'updated', 'unchanged', 'rejected'].map(s => [s, results.filter(r => r.status === s).length]));
      if (!dry) db.run('INSERT INTO import_run (source_system, created, updated, unchanged, rejected) VALUES (?,?,?,?,?)', [source, ...Object.values(counts)]);
      return { counts, rows: results, dry_run: dry };
    }),
  };
}
