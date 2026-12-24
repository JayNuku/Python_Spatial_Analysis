"""Database work: layers, catalogue, guarded SQL, asset edits, imports and backups."""
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import shapely

from . import risk
from .gpkg import connect, decode, encode

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "seed" / "accra.gpkg"
DB = Path(os.environ.get("GIS_DB", ROOT / "work" / "accra_live.gpkg"))
RULES = json.loads((ROOT / "web/shared/assets.json").read_text())
EDITABLE = ("name", "category", "condition", "value_ghs", "department")
ROW_LIMIT, QUERY_SECONDS = 500, 5


class Conflict(Exception):
    pass


class Invalid(Exception):
    pass


def prepare():
    """Copy the seed on first run, so edits never touch the committed file."""
    if not DB.exists():
        DB.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SEED, DB)
    db = connect(DB)
    db.execute("PRAGMA journal_mode = WAL")
    db.executescript((ROOT / "web/shared/schema.sql").read_text())
    db.commit()
    db.close()


def spatial_layers(db):
    return {r["table_name"]: r["geometry_type_name"] for r in
            db.execute("SELECT table_name, geometry_type_name FROM gpkg_geometry_columns ORDER BY table_name")}


def quote(name):
    return '"' + name.replace('"', '""') + '"'


# ---------- layers ----------

def to_feature(row):
    props = dict(row)
    fid, geom = props.pop("fid"), decode(props.pop("geom"))
    return {"type": "Feature", "id": fid, "properties": props, "geometry": shapely.geometry.mapping(geom)}


def features(db, layer, bbox=None, limit=None, offset=0):
    """Features of a layer and how many match, using the GeoPackage R-tree when a bbox is given."""
    where, args = "", []
    if bbox:
        where = (f" WHERE fid IN (SELECT id FROM {quote(f'rtree_{layer}_geom')}"
                 " WHERE minx <= ? AND maxx >= ? AND miny <= ? AND maxy >= ?)")
        args = [bbox[2], bbox[0], bbox[3], bbox[1]]
    total = db.execute(f"SELECT count(*) FROM {quote(layer)}{where}", args).fetchone()[0]
    rows = db.execute(f"SELECT * FROM {quote(layer)}{where} ORDER BY fid LIMIT ? OFFSET ?",
                      [*args, -1 if limit is None else limit, offset])
    return [to_feature(r) for r in rows], total


_grid = None


def grid():
    """The analysis grid as columns. It only changes when the database is rebuilt, so load it once."""
    global _grid
    if _grid is None:
        columns = ["district_id", "elevation", "slope", "stream_dist", "hand", "population", "road_m"]
        db = connect(DB, readonly=True)
        rows = db.execute(f"SELECT fid, {', '.join(columns)}, ST_X(geom) lon, ST_Y(geom) lat FROM grid ORDER BY fid").fetchall()
        db.close()
        table = np.array([tuple(r) for r in rows], dtype=float)
        _grid = {name: table[:, i] for i, name in enumerate(["fid", *columns, "lon", "lat"])}
    return _grid


def grid_json():
    out = {}
    for name, values in grid().items():
        if name == "fid":
            continue
        whole = name in ("district_id", "stream_dist", "road_m")
        out[name] = values.astype(int).tolist() if whole else values.round(5).tolist()
    return {"cell_m": 240, "columns": out}


def cell_at(db, lon, lat):
    """Index of the analysis cell under a point, or None on open water or outside the region."""
    pad = 0.0025
    near = db.execute("SELECT id FROM rtree_grid_geom WHERE minx BETWEEN ? AND ? AND miny BETWEEN ? AND ?",
                      (lon - pad, lon + pad, lat - pad, lat + pad)).fetchall()
    if not near:
        return None
    g = grid()
    i = np.searchsorted(g["fid"], [r["id"] for r in near])
    d = np.hypot((g["lon"][i] - lon) * np.cos(np.radians(lat)), g["lat"][i] - lat) * 111_195.08
    return int(i[d.argmin()]) if d.min() <= 240 else None


# ---------- risk outputs for other systems ----------

def district_risk(db, params):
    g = grid()
    scores = risk.score(g, params)
    hit = risk.exposed(scores, params)
    out = []
    for r in db.execute("SELECT district_id, name, area_km2, population FROM districts ORDER BY name"):
        mine = g["district_id"] == r["district_id"]
        total = g["population"][mine].sum()
        people = g["population"][mine & hit].sum()
        out.append({
            "district_id": r["district_id"], "district": r["name"],
            "population": round(total), "people_exposed": round(people),
            "share_exposed_pct": round(100 * people / total, 1) if total else 0.0,
            "area_exposed_km2": round(int((mine & hit).sum()) * 0.0576, 1),
            "roads_exposed_km": round(g["road_m"][mine & hit].sum() / 1000, 1),
        })
    return sorted(out, key=lambda d: -d["people_exposed"])


def asset_risk(db, params):
    scores = risk.score(grid(), params)
    hit = risk.exposed(scores, params)
    out = []
    for r in db.execute("SELECT a.*, d.name AS district FROM assets a LEFT JOIN districts d USING (district_id)"):
        p = decode(r["geom"])
        i = cell_at(db, p.x, p.y)
        out.append({"asset_id": r["asset_id"], "name": r["name"], "category": r["category"],
                    "district": r["district"], "condition": r["condition"], "value_ghs": r["value_ghs"],
                    "department": r["department"], "lon": round(p.x, 6), "lat": round(p.y, 6),
                    "score": None if i is None else round(float(scores[i]), 1),
                    "exposed": bool(i is not None and hit[i])})
    return sorted(out, key=lambda a: (-(a["score"] or -1), a["asset_id"]))


def point_risk(db, lon, lat, params):
    i = cell_at(db, lon, lat)
    if i is None:
        return None
    g = grid()
    s = risk.score({f: g[f][i:i + 1] for f in risk.FACTORS}, params)
    name = db.execute("SELECT name FROM districts WHERE district_id = ?", (int(g["district_id"][i]),)).fetchone()[0]
    return {"district": name, "score": round(float(s[0]), 1), "exposed": bool(risk.exposed(s, params)[0]),
            "factors": {f: float(g[f][i]) for f in risk.FACTORS}}


# ---------- catalogue and SQL ----------

def catalogue(db):
    layers = spatial_layers(db)
    names = [r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'gpkg%' "
        "AND name NOT LIKE 'rtree%' AND name NOT LIKE 'sqlite%' ORDER BY name")]
    about = {r["layer"]: dict(r) for r in db.execute("SELECT * FROM source")}
    out = []
    for n in names:
        indexes = [r["name"] for r in db.execute(f"PRAGMA index_list({quote(n)})") if not r["name"].startswith("sqlite")]
        if n in layers:
            indexes.insert(0, f"rtree_{n}_geom")
        out.append({"name": n, "rows": db.execute(f"SELECT count(*) FROM {quote(n)}").fetchone()[0],
                    "geometry": layers.get(n), "indexes": indexes, "source": about.get(n),
                    "columns": [{"name": c["name"], "type": c["type"]} for c in db.execute(f"PRAGMA table_info({quote(n)})")]})
    return out


ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def run_query(sql):
    """Run one read-only statement with a time and row limit."""
    db = connect(DB, readonly=True)
    db.set_authorizer(lambda action, a, b, *_: sqlite3.SQLITE_OK
                      if action in ALLOWED and (b or "").lower() != "load_extension" else sqlite3.SQLITE_DENY)
    start = time.monotonic()
    db.set_progress_handler(lambda: int(time.monotonic() - start > QUERY_SECONDS), 10_000)
    try:
        cursor = db.execute(sql)
        if cursor.description is None:
            raise Invalid("Only SELECT statements can run here.")
        rows = cursor.fetchmany(ROW_LIMIT + 1)
    except (sqlite3.Error, sqlite3.Warning) as e:
        message = str(e)
        if "interrupted" in message:
            message = f"Stopped after {QUERY_SECONDS} seconds. Add a filter or a LIMIT."
        elif "not authorized" in message or "prohibited" in message:
            message = "Only SELECT statements can run here."
        raise Invalid(message) from None
    finally:
        db.close()
    columns = [c[0] for c in cursor.description]
    geometry, clean = [], []
    for r in rows[:ROW_LIMIT]:
        geom, cells = None, []
        for v in r:
            if isinstance(v, bytes):
                g = decode(v) if v[:2] == b"GP" else None
                geom = geom or (shapely.geometry.mapping(g) if g is not None else None)
                v = g.geom_type if g is not None else f"{len(v)} bytes"
            cells.append(v)
        clean.append(cells)
        geometry.append(geom)
    return {"columns": columns, "rows": clean, "truncated": len(rows) > ROW_LIMIT,
            "geometry": geometry if any(geometry) else None, "ms": round((time.monotonic() - start) * 1000)}


def health(db):
    return {"integrity": db.execute("PRAGMA quick_check").fetchone()[0], "size_bytes": DB.stat().st_size,
            "journal": db.execute("PRAGMA journal_mode").fetchone()[0],
            "backups": [{"name": p.name, "size_bytes": p.stat().st_size}
                        for p in sorted(DB.parent.glob(f"{DB.stem}-backup-*.gpkg"), reverse=True)]}


def backup():
    target = DB.parent / f"{DB.stem}-backup-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.gpkg"
    source, copy = sqlite3.connect(DB), sqlite3.connect(target)
    source.backup(copy)
    copy.execute("PRAGMA journal_mode = DELETE")
    copy.close(); source.close()
    return target.name


# ---------- asset edits and imports ----------

def clean_asset(raw):
    """Normalise and check attributes. Raises Invalid with a message the person can act on."""
    text = lambda k: str(raw.get(k) if raw.get(k) is not None else "").strip()
    a = {k: text(k) or None for k in ("asset_id", "name", "category", "condition", "department")}
    if not a["asset_id"]:
        raise Invalid("Asset ID is missing")
    if not a["name"]:
        raise Invalid("Name is missing")
    for key, allowed in (("category", RULES["categories"]), ("condition", RULES["conditions"])):
        a[key] = a[key].lower() if a[key] else None
        if a[key] and a[key] not in allowed:
            raise Invalid(f"{key.capitalize()} “{a[key]}” is not one of {', '.join(allowed)}")
    if not a["category"]:
        raise Invalid("Category is missing")

    def number(key, label):
        t = text(key).replace(",", "")
        if not t:
            return None
        try:
            v = float(t)
        except ValueError:
            v = float("nan")
        if not np.isfinite(v):
            raise Invalid(f"{label} “{t}” is not a number")
        return v

    a["value_ghs"] = number("value_ghs", "Value")
    if a["value_ghs"] is not None and a["value_ghs"] < 0:
        raise Invalid("Value cannot be negative")
    a["lon"], a["lat"] = number("lon", "Longitude"), number("lat", "Latitude")
    return a


def district_shapes(db):
    return [(r["district_id"], decode(r["geom"])) for r in db.execute("SELECT district_id, geom FROM districts")]


def locate(shapes, lon, lat):
    def find(x, y):
        p = shapely.Point(x, y)
        return next((i for i, g in shapes if g.covers(p)), None)
    if lon is None or lat is None:
        raise Invalid("Coordinates are missing")
    found = find(lon, lat)
    if found is None:
        raise Invalid("Longitude and latitude look swapped" if find(lat, lon) else "Location is outside Greater Accra")
    return found


def current(db, asset_id):
    return db.execute("SELECT *, ST_X(geom) lon, ST_Y(geom) lat FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()


def upsert(db, a, shapes, source_system, version=None, dry=False):
    """Create or update one asset and return 'created', 'updated' or 'unchanged'."""
    old = current(db, a["asset_id"])
    if old and a["lon"] is None and a["lat"] is None:
        a["lon"], a["lat"] = old["lon"], old["lat"]
    district = locate(shapes, a["lon"], a["lat"])
    if version is not None and (old is None or old["version"] != version):
        raise Conflict("Someone else changed this asset. Reload it and try again.")
    values = [a[k] for k in EDITABLE]
    moved = old is None or max(abs(old["lon"] - a["lon"]), abs(old["lat"] - a["lat"])) > 1e-6
    if old and not moved and values == [old[k] for k in EDITABLE]:
        return "unchanged"
    if dry:
        return "updated" if old else "created"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if old:
        db.execute(f"UPDATE assets SET {', '.join(f'{k} = ?' for k in EDITABLE)}, district_id = ?, source_system = ?,"
                   " version = version + 1, updated_at = ?" + (", geom = ?" if moved else "") + " WHERE fid = ?",
                   [*values, district, source_system, now, *([encode(shapely.Point(a["lon"], a["lat"]))] if moved else []), old["fid"]])
        return "updated"
    db.execute(f"INSERT INTO assets (asset_id, {', '.join(EDITABLE)}, district_id, source_system, version, updated_at, geom)"
               " VALUES (?,?,?,?,?,?,?,?,1,?,?)",
               [a["asset_id"], *values, district, source_system, now, encode(shapely.Point(a["lon"], a["lat"]))])
    return "created"


def import_rows(db, source_system, rows, dry_run):
    """Check every row, then write the good ones in one transaction. Bad rows are reported, never guessed at."""
    shapes, seen, results = district_shapes(db), set(), []
    for number, raw in enumerate(rows, start=1):
        asset_id = str(raw.get("asset_id") or "").strip()
        try:
            a = clean_asset(raw)
            if a["asset_id"] in seen:
                raise Invalid("This asset ID appears earlier in the file")
            seen.add(a["asset_id"])
            results.append({"row": number, "asset_id": asset_id, "status": upsert(db, a, shapes, source_system, dry=dry_run)})
        except Invalid as e:
            results.append({"row": number, "asset_id": asset_id, "status": "rejected", "reason": str(e)})
    counts = {s: sum(r["status"] == s for r in results) for s in ("created", "updated", "unchanged", "rejected")}
    if not dry_run:
        db.execute("INSERT INTO import_run (source_system, created, updated, unchanged, rejected) VALUES (?,?,?,?,?)",
                   (source_system, *counts.values()))
    return {"counts": counts, "rows": results, "dry_run": dry_run}
