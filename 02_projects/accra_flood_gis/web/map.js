/* The map: vector base, the analysis cells drawn on canvas tiles, assets, measuring and the staff gauge. */
function createMap(el, { onPick, onAsset }) {
  /* Canvas cannot read light-dark(), so let the browser resolve each colour variable first. */
  const probe = document.createElement('i');
  probe.hidden = true; document.body.append(probe);
  const css = name => { probe.style.color = `var(${name})`; return getComputedStyle(probe).color; };
  const map = L.map(el, { zoomControl: false, preferCanvas: true, fadeAnimation: false, minZoom: 9, maxZoom: 16, maxBounds: [[4.9, -1.3], [6.7, 1.3]], attributionControl: false }).setView([5.66, -.17], 11);
  L.control.zoom({ position: 'topright' }).addTo(map);
  L.control.scale({ imperial: false, position: 'bottomright' }).addTo(map);
  L.control.attribution({ prefix: false, position: 'bottomright' }).addTo(map).addAttribution('Overture Maps and OpenStreetMap contributors, Copernicus DEM, geoBoundaries, Meta');
  ['land', 'tiles', 'cells', 'lines', 'edges', 'points', 'found'].forEach((p, i) => { const e = map.createPane(p); e.style.zIndex = 201 + i * 20; if (p !== 'points') e.style.pointerEvents = 'none'; });
  const renderers = Object.fromEntries(['land', 'lines', 'edges', 'points', 'found'].map(p => [p, L.canvas({ pane: p, padding: .3 })]));
  const opts = (pane, style) => ({ pane, renderer: renderers[pane], interactive: false, style: { ...style, renderer: renderers[pane] } });

  /* Cells: one square per 240 m cell, repainted in place when the model changes. */
  let cells = null, paint = () => null;
  const Cells = L.GridLayer.extend({
    createTile(coords) {
      const t = document.createElement('canvas'), s = this.getTileSize();
      const d = Math.min(2, devicePixelRatio || 1);
      t.width = s.x * d; t.height = s.y * d; t._c = coords; t._d = d;
      this.draw(t);
      return t;
    },
    draw(t) {
      const ctx = t.getContext('2d'), size = 256 * t._d;
      ctx.clearRect(0, 0, size, size);
      if (!cells) return;
      const world = size * 2 ** t._c.z, ox = t._c.x * size, oy = t._c.y * size;
      const px = cells.size * world, h = px / 2, w = Math.ceil(px + .5);
      let last = null;
      for (let i = 0; i < cells.n; i++) {
        const x = cells.x[i] * world - ox;
        if (x < -px || x > size + px) continue;
        const y = cells.y[i] * world - oy;
        if (y < -px || y > size + px) continue;
        const c = paint(i);
        if (!c) continue;
        if (c !== last) ctx.fillStyle = last = c;
        ctx.fillRect(Math.floor(x - h), Math.floor(y - h), w, w);
      }
    },
    repaint() { for (const k in this._tiles) this.draw(this._tiles[k].el); },
  });
  const cellLayer = new Cells({ pane: 'cells', keepBuffer: 1, updateWhenZooming: false, bounds: [[5.4, -.6], [6.1, .75]] }).addTo(map);

  const layers = {}, data = {};
  let labels = L.layerGroup().addTo(map), points = L.layerGroup().addTo(map), found = L.layerGroup().addTo(map), pin = L.layerGroup().addTo(map);
  const shown = { assets: true, places: true };
  let assets = [], selected = null, busy = null;
  const roadWidth = { motorway: 2.4, trunk: 2, primary: 1.4, secondary: .8 };

  const build = () => {
    const make = (name, pane, style) => {
      layers[name]?.remove();
      layers[name] = L.geoJSON(data[name], { ...opts(pane), style: f => ({ ...(typeof style === 'function' ? style(f) : style), renderer: renderers[pane] }) });
      if (shown[name] !== false) layers[name].addTo(map);
    };
    el.style.background = css('--sea');
    const land = { stroke: false, fillOpacity: 1 };
    make('surroundings', 'land', { ...land, fillColor: css('--land-far') });
    layers.region?.remove();
    layers.region = L.geoJSON(data.districts, { ...opts('land'), style: { ...land, fillColor: css('--land'), renderer: renderers.land } }).addTo(map);
    make('water', 'lines', { stroke: false, fillColor: css('--sea'), fillOpacity: 1 });
    make('streams', 'lines', f => ({ color: css('--stream'), weight: Math.min(3, .5 + f.properties.stream_order * .35) }));
    make('waterways', 'lines', { color: css('--drain'), weight: 1 });
    make('roads', 'lines', f => ({ color: css('--road'), weight: roadWidth[f.properties.class], opacity: .8 }));
    make('districts', 'edges', f => {
      const hot = f.properties.district_id === selected;
      return { fill: false, color: css('--ink'), weight: hot ? 3 : .8, opacity: hot ? 1 : .55 };
    });
  };

  const drawAssets = () => {
    points.clearLayers();
    if (!shown.assets) return;
    const z = map.getZoom(), far = z < 12, [halo, hotFill, fill] = ['--panel', '--risk-4', '--asset'].map(css);
    for (const a of [...assets].sort((x, y) => x.hit - y.hit)) {
      const hot = a.hit;
      L.circleMarker([a.lat, a.lon], { pane: 'points', renderer: renderers.points, radius: far ? (hot ? 4.5 : 1.6) : z < 14 ? 5 : 7, color: halo, stroke: hot || !far, weight: 1.5, fillColor: hot ? hotFill : fill, fillOpacity: hot || !far ? 1 : .6, bubblingMouseEvents: false })
        .on('click', () => busy ? map.fire('click', { latlng: L.latLng(a.lat, a.lon) }) : onAsset(a.asset_id))
        .bindTooltip(() => { const e = document.createElement('span'); e.textContent = a.name; return e; }, { direction: 'top', offset: [0, -6] })
        .addTo(points);
    }
  };

  /* Labels: districts when zoomed out, places when zoomed in, dropping any that would overlap. */
  const drawLabels = () => {
    labels.clearLayers();
    if (!shown.places || !data.places) return;
    const z = map.getZoom(), box = map.getBounds(), used = [];
    const rank = { city: 0, town: 1, suburb: 2, village: 3 };
    const list = z < 12
      ? data.districts.features.map(f => ({ name: f.properties.name, at: f.centre, big: true, order: -f.properties.area_km2 }))
      : data.places.features.filter(f => rank[f.properties.kind] <= (z < 13 ? 1 : 3)).map(f => ({ name: f.properties.name, at: [f.geometry.coordinates[1], f.geometry.coordinates[0]], order: rank[f.properties.kind] }));
    for (const l of list.sort((a, b) => a.order - b.order)) {
      if (!box.contains(l.at)) continue;
      const p = map.latLngToContainerPoint(l.at), w = l.name.length * 3.8 + 6;
      const r = [p.x - w, p.y - 10, p.x + w, p.y + 10];
      if (used.some(u => r[0] < u[2] && r[2] > u[0] && r[1] < u[3] && r[3] > u[1])) continue;
      used.push(r);
      const span = document.createElement('span');
      span.textContent = l.name;
      L.marker(l.at, { interactive: false, keyboard: false, icon: L.divIcon({ className: `label${l.big ? ' district' : ''}`, html: span, iconSize: [0, 0] }) }).addTo(labels);
    }
  };

  /* Measuring and picking a location both take over the next clicks. */
  const measure = { points: [], line: null };
  const stop = () => { busy = null; el.classList.remove('picking'); measure.line?.remove(); measure.line = null; measure.points = []; };
  map.on('click', e => {
    if (busy?.kind === 'pick') { const done = busy.done; stop(); return done(e.latlng); }
    if (busy?.kind === 'measure') {
      measure.points.push(e.latlng);
      measure.line?.remove();
      measure.line = L.layerGroup([L.polyline(measure.points, { pane: 'found', renderer: renderers.found, color: css('--ink'), weight: 2.5, dashArray: '6 4' }),
        ...measure.points.map(p => L.circleMarker(p, { pane: 'found', renderer: renderers.found, radius: 4, color: css('--ink'), fillColor: css('--staff'), fillOpacity: 1, weight: 2 }))]).addTo(map);
      return busy.update(measure.points.slice(1).reduce((s, p, i) => s + map.distance(measure.points[i], p), 0));
    }
    onPick(e.latlng);
  });
  map.on('moveend', drawLabels);
  map.on('zoomend', drawAssets);

  return {
    map, stop, css,
    start(d) {
      Object.assign(data, d);
      const g = d.grid.columns, n = g.lon.length;
      cells = { n, x: new Float64Array(n), y: new Float64Array(n), size: d.grid.cell_m / (40075016.7 * Math.cos(5.75 * Math.PI / 180)) };
      for (let i = 0; i < n; i++) {
        const s = Math.sin(g.lat[i] * Math.PI / 180);
        cells.x[i] = g.lon[i] / 360 + .5;
        cells.y[i] = .5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
      }
      for (const f of d.districts.features) {        // label point: the most central cell of the district
        const id = f.properties.district_id, mine = [];
        for (let i = 0; i < n; i++) if (g.district_id[i] === id) mine.push(i);
        const cx = mine.reduce((s, i) => s + g.lon[i], 0) / mine.length, cy = mine.reduce((s, i) => s + g.lat[i], 0) / mine.length;
        const m = mine.reduce((a, b) => Math.hypot(g.lon[a] - cx, g.lat[a] - cy) < Math.hypot(g.lon[b] - cx, g.lat[b] - cy) ? a : b);
        f.centre = [g.lat[m], g.lon[m]];
      }

      build(); drawLabels();
    },
    restyle() { build(); drawAssets(); cellLayer.repaint(); },
    paint(fn) { paint = fn; cellLayer.repaint(); },
    setAssets(list) { assets = list; drawAssets(); },
    toggle(name, value) {
      shown[name] = value;
      if (name === 'assets') drawAssets(); else if (name === 'places') drawLabels();
      else if (name === 'osm') {
        layers.osm ??= L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { pane: 'tiles', maxZoom: 19 });
        value ? layers.osm.addTo(map) : layers.osm.remove();
      } else value ? layers[name]?.addTo(map) : layers[name]?.remove();
    },
    selectDistrict(id, zoom) {
      selected = id;
      if (layers.districts) layers.districts.setStyle(layers.districts.options.style);
      const f = data.districts.features.find(x => x.properties.district_id === id);
      if (zoom) f ? map.fitBounds(L.geoJSON(f).getBounds(), { padding: [30, 30] }) : map.setView([5.66, -.17], 11);
    },
    pin(at) {
      pin.clearLayers();
      if (at) L.circleMarker(at, { pane: 'found', renderer: renderers.found, radius: 11, color: css('--ink'), weight: 3, fill: false, interactive: false }).addTo(pin);
    },
    showFound(geometries) {
      found.clearLayers();
      const list = geometries.filter(Boolean);
      if (!list.length) return;
      const style = { pane: 'found', renderer: renderers.found, color: css('--ink'), weight: 3, fillColor: css('--staff'), fillOpacity: .55, interactive: false };
      const layer = L.geoJSON({ type: 'FeatureCollection', features: list.map(geometry => ({ type: 'Feature', properties: {}, geometry })) },
        { pane: 'found', interactive: false, style, pointToLayer: (_, at) => L.circleMarker(at, { ...style, radius: 7, weight: 2, fillOpacity: 1 }) }).addTo(found);
      map.fitBounds(layer.getBounds(), { padding: [40, 40], maxZoom: 14 });
    },
    clearFound: () => found.clearLayers(),
    pick(done) { stop(); busy = { kind: 'pick', done }; el.classList.add('picking'); },
    measure(update) { stop(); busy = { kind: 'measure', update }; el.classList.add('picking'); },
  };
}
