"""Turn raw/ into seed/accra.gpkg and the web/snapshot/ files used by the hosted demo.

Usage:  python etl/build.py
"""
import csv
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.features import rasterize
from rasterio.warp import transform as warp_points

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.gpkg import connect  # noqa: E402
from etl import terrain  # noqa: E402

RAW, WORK, SEED = ROOT / "raw", ROOT / "work", ROOT / "seed" / "accra.gpkg"
SNAPSHOT = ROOT / "web" / "snapshot"
UTM, WGS = terrain.CRS, "EPSG:4326"
BLOCK = 8                              # 8 x 30 m pixels: 240 m analysis cells
CELL = BLOCK * terrain.PIXEL

ASSET_CATEGORIES = {
    "health": ["hospital", "health_care", "outpatient_care_facility", "medical_service"],
    "education": ["elementary_school", "middle_school", "high_school", "preschool",
                  "college_university", "education", "place_of_learning"],
    "emergency": ["police_station", "fire_station"],
    "fuel": ["gas_station"],
    "transport": ["airport"],
}
INFRASTRUCTURE = {"substation": "power", "bus_station": "transport"}
NAME_FIXES = {"La Dade-kotopon": "La Dade-Kotopon", "La-nkwantanang-madina": "La Nkwantanang-Madina",
              "Ningo/prampram": "Ningo-Prampram"}


def primary_name(names):
    return names.get("primary") if isinstance(names, dict) else None


def read(kind):
    df = pd.read_parquet(RAW / f"{kind}.parquet")
    df["name"] = df.pop("names").map(primary_name)
    return gpd.GeoDataFrame(df.drop(columns="geometry"), geometry=gpd.GeoSeries.from_wkb(df["geometry"]), crs=WGS)


def districts():
    region = gpd.read_file(RAW / "adm1.geojson").query("shapeName == 'Greater Accra Region'").geometry.iloc[0]
    all_districts = gpd.read_file(RAW / "adm2.geojson")
    d = all_districts[all_districts.representative_point().within(region)].copy()
    d["name"] = d.shapeName.str.replace(r" (Municipal|Metropolis|Metropolitan)$", "", regex=True).replace(NAME_FIXES)
    d.loc[d.shapeName == "Accra Metropolis", "name"] = "Accra Metropolis"
    d = d.sort_values("name").reset_index(drop=True)
    d["district_id"] = np.arange(1, len(d) + 1)
    return d[["district_id", "name", "geometry"]].to_crs(UTM)


def surroundings():
    """All regions near the map, drawn underneath so land shows where district and region edges differ."""
    r = gpd.read_file(RAW / "adm1.geojson").rename(columns={"shapeName": "name"})[["name", "geometry"]]
    r = r.clip((-1.3, 4.9, 1.3, 6.8)).to_crs(UTM)
    return r[r.geom_type.isin(["Polygon", "MultiPolygon"])]


def block(a, how):
    h, w = (n // BLOCK * BLOCK for n in a.shape)
    b = a[:h, :w].reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK).swapaxes(1, 2).reshape(h // BLOCK, w // BLOCK, -1)
    with np.errstate(all="ignore"):
        return how(b, axis=2)


def add_points(shape, transform, x, y, values):
    """Sum point values into analysis cells."""
    col, row = ~transform * (np.asarray(x), np.asarray(y))
    row, col = (row // BLOCK).astype(int), (col // BLOCK).astype(int)
    ok = (row >= 0) & (row < shape[0]) & (col >= 0) & (col < shape[1])
    out = np.zeros(shape)
    np.add.at(out, (row[ok], col[ok]), np.asarray(values)[ok])
    return out


def analysis_grid(d, roads, water):
    layers, transform, _, _ = terrain.run(RAW, WORK)
    ids = rasterize(zip(d.geometry, d.district_id), out_shape=layers["elevation"].shape,
                    transform=transform, fill=0, dtype="int16")
    # A cell belongs to the district at its centre pixel.
    h, w = (n // BLOCK for n in ids.shape)
    district = ids[BLOCK // 2::BLOCK, BLOCK // 2::BLOCK][:h, :w]

    # Reservoirs, lagoons and salt pans are not ground at risk: leave out cells that are mostly water.
    wet = rasterize(water.geometry, out_shape=ids.shape, transform=transform, fill=0, dtype="uint8")
    dry = block(wet.astype("float32"), np.mean) <= 0.5

    with rasterio.open(RAW / "pop.tif") as src:
        pop = src.read(1)
        r, c = np.nonzero(np.nan_to_num(pop) > 0)
        lon, lat = src.transform * (c + 0.5, r + 0.5)
    x, y = warp_points(WGS, UTM, lon, lat)
    population = add_points(district.shape, transform, x, y, pop[r, c])

    step = 20
    pts = shapely.line_interpolate_point
    xs, ys = [], []
    for line in roads.to_crs(UTM).geometry.explode():
        p = pts(line, np.arange(step / 2, line.length, step))
        xs.append(shapely.get_x(p)); ys.append(shapely.get_y(p))
    xs, ys = np.concatenate(xs), np.concatenate(ys)
    road_m = add_points(district.shape, transform, xs, ys, np.full(len(xs), step))

    cells = {"elevation": block(layers["elevation"], np.nanmedian), "slope": block(layers["slope"], np.nanmean),
             "stream_dist": block(layers["stream_dist"], np.nanmean), "hand": block(layers["hand"], np.nanmedian)}
    keep = (district > 0) & dry & np.isfinite(cells["elevation"]) & np.isfinite(cells["slope"])
    r, c = np.nonzero(keep)
    cx, cy = transform * ((c + 0.5) * BLOCK, (r + 0.5) * BLOCK)
    g = gpd.GeoDataFrame({
        "district_id": district[keep].astype(int),
        "elevation": cells["elevation"][keep].astype(float).round(1),
        "slope": cells["slope"][keep].astype(float).round(1),
        "stream_dist": cells["stream_dist"][keep].round().astype(int),
        "hand": cells["hand"][keep].astype(float).round(1),
        "population": population[keep].round(1),
        "road_m": road_m[keep].astype(int),
    }, geometry=gpd.points_from_xy(cx, cy), crs=UTM)
    g["row"], g["col"] = r, c
    return g


def assets(d, grid):
    p = read("place")
    lookup = {k: cat for cat, kinds in ASSET_CATEGORIES.items() for k in kinds}
    p["category"] = p.basic_category.map(lookup)
    p = p[p.category.notna() & (p.confidence > 0.6) & p.name.notna() & (p.operating_status != "closed")]
    i = read("infrastructure")
    i["category"] = i["class"].map(INFRASTRUCTURE)
    i = i[i.category.notna()]
    i["name"] = i.name.fillna(i["class"].map({"substation": "Substation", "bus_station": "Bus station"}))
    a = pd.concat([p[["name", "category", "geometry"]], i[["name", "category", "geometry"]]]).to_crs(UTM)
    a["geometry"] = a.representative_point()
    a = a.sjoin(d[["district_id", "geometry"]], predicate="within").drop(columns="index_right")
    # Directories list one site several times: drop repeats of a name and category within about 500 m.
    a["key"] = a.name.str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    a["bx"], a["by"] = (a.geometry.x // 500), (a.geometry.y // 500)
    a = a.drop_duplicates(["key", "category", "bx", "by"]).sort_values(["category", "key"]).reset_index(drop=True)
    a["asset_id"] = [f"OV-{n:05d}" for n in range(1, len(a) + 1)]
    for column in ("condition", "department"):
        a[column] = pd.Series([None] * len(a), dtype="object")
    a["value_ghs"] = np.nan
    a["source_system"] = "Overture Maps"
    a["version"] = 1
    a["updated_at"] = f"{date.today().isoformat()}T00:00:00Z"
    return a[["asset_id", "name", "category", "condition", "value_ghs", "department", "district_id",
              "source_system", "version", "updated_at", "geometry"]]


def base_layers(d):
    region = d.union_all()
    near = region.buffer(3000)
    region_wgs = gpd.GeoSeries([region], crs=UTM).to_crs(WGS).iloc[0]

    seg = read("segment")
    roads = seg[(seg.subtype == "road") & seg["class"].isin(["motorway", "trunk", "primary", "secondary"])]
    roads = roads.clip(region_wgs)[["name", "class", "geometry"]]
    roads = roads[roads.geom_type.isin(["LineString", "MultiLineString"])]
    merged = roads.fillna({"name": ""}).dissolve(["class", "name"]).reset_index()
    merged["geometry"] = shapely.line_merge(merged.geometry.values)
    merged["name"] = merged.name.replace("", None)

    water = read("water").to_crs(UTM)
    poly = water[water.geom_type.isin(["Polygon", "MultiPolygon"]) & water.subtype.isin(
        ["lake", "reservoir", "river", "water", "pond", "physical", "canal"]) | (water["class"] == "salt_pond")]
    poly = poly[(poly.area > 30_000) & poly.intersects(near)].clip(near)[["name", "class", "geometry"]]
    poly = poly[poly.geom_type.isin(["Polygon", "MultiPolygon"])]
    lines = water[water.geom_type.isin(["LineString", "MultiLineString"]) & water.subtype.isin(
        ["river", "stream", "canal"])].clip(region)[["name", "class", "geometry"]]
    lines = lines[lines.geom_type.isin(["LineString", "MultiLineString"]) & (lines.length > 100)]

    streams = gpd.read_parquet(WORK / "streams.parquet").clip(region)
    streams = streams[streams.geom_type.isin(["LineString", "MultiLineString"])]
    streams["stream_order"] = streams.strord.astype(int)

    places = read("division")
    places = places[places.name.notna() & places.within(region_wgs)
                    & places.subtype.isin(["locality", "macrohood", "neighborhood"])]
    places["kind"] = places["class"].fillna("suburb").replace({"hamlet": "village"})
    return (merged.to_crs(UTM), poly, lines, streams[["stream_order", "geometry"]],
            places[["name", "kind", "geometry"]].drop_duplicates("name").to_crs(UTM), roads)


def simplify(gdf, metres):
    gdf = gdf.copy()
    gdf["geometry"] = gdf.simplify(metres)
    return gdf[~gdf.is_empty]


SOURCES = [
    # layer, what it is, source, licence, resolution
    ("districts", "29 district assemblies of Greater Accra", "geoBoundaries GHA ADM2 (Ghana Statistical Service, 2019)", "CC BY 4.0", "simplified to about 40 m"),
    ("grid", "Analysis cells with terrain, population and road length", "Copernicus DEM GLO-30, Meta High Resolution Settlement Layer, Overture Maps roads", "Copernicus DEM licence, CC BY 4.0, ODbL", "240 m cells from 30 m pixels"),
    ("streams", "Drainage lines modelled from elevation (5,000-cell threshold)", "Derived from Copernicus DEM GLO-30", "Copernicus DEM licence", "30 m"),
    ("waterways", "Mapped rivers, streams, canals and drains", "Overture Maps (OpenStreetMap)", "ODbL", "as mapped"),
    ("water", "Lakes, lagoons, reservoirs, wide rivers and salt pans", "Overture Maps (OpenStreetMap)", "ODbL", "over 3 ha"),
    ("roads", "Motorway, trunk, primary and secondary roads", "Overture Maps (OpenStreetMap)", "ODbL", "as mapped"),
    ("places", "Towns, suburbs and villages", "Overture Maps", "ODbL", "points"),
    ("surroundings", "Region outlines, for map context", "geoBoundaries GHA ADM1", "CC BY 4.0", "simplified to about 150 m"),
    ("assets", "Health, education, emergency, fuel, power and transport sites", "Overture Maps places and infrastructure", "CDLA Permissive 2.0, ODbL", "points"),
]


def write_gpkg(layers):
    SEED.unlink(missing_ok=True)
    for name, gdf in layers.items():
        gdf.to_crs(WGS).rename_geometry("geom").to_file(SEED, layer=name, driver="GPKG")
    with connect(SEED) as db:
        db.executescript((ROOT / "web/shared/schema.sql").read_text())
        db.execute("CREATE TABLE source (layer TEXT PRIMARY KEY, description TEXT, origin TEXT, licence TEXT, resolution TEXT, built_on TEXT)")
        db.executemany("INSERT INTO source VALUES (?,?,?,?,?,?)", [(*s, date.today().isoformat()) for s in SOURCES])
        db.commit()
    db.close()
    db = sqlite3.connect(SEED)
    db.execute("VACUUM")
    db.close()


def write_snapshot(layers):
    SNAPSHOT.mkdir(exist_ok=True)
    for name, gdf in layers.items():
        if name == "grid":
            continue
        out = gdf.to_crs(WGS)
        out["geometry"] = shapely.set_precision(out.geometry.values, 1e-5, mode="pointwise")
        text = out.to_json(drop_id=True, ensure_ascii=False, separators=(",", ":"))
        (SNAPSHOT / f"{name}.json").write_text(re.sub(r"(\d+\.\d{5})\d+", r"\1", text), encoding="utf-8")
    g = layers["grid"]
    corner = g.to_crs(WGS).geometry
    columns = {c: g[c].tolist() for c in ("district_id", "elevation", "slope", "stream_dist", "hand", "population", "road_m")}
    columns["population"] = [int(v) if v == int(v) else v for v in columns["population"]]
    columns["lon"], columns["lat"] = corner.x.round(5).tolist(), corner.y.round(5).tolist()
    (SNAPSHOT / "grid.json").write_text(json.dumps({"cell_m": CELL, "columns": columns}, separators=(",", ":")))
    (SNAPSHOT / "source.json").write_text(json.dumps(
        [dict(zip(("layer", "description", "origin", "licence", "resolution", "built_on"), (*s, date.today().isoformat()))) for s in SOURCES], indent=1))


def write_sample(a):
    """A made-up asset-register export for practising imports, including rows that must be rejected."""
    rng = np.random.default_rng(7)
    a = a.to_crs(WGS)
    pick = a[a.category.isin(["health", "education", "emergency", "power"])].groupby("category").sample(9, random_state=7)
    departments = {"health": "Health Directorate", "education": "Education Directorate",
                   "emergency": "Public Safety", "power": "Works"}
    values = {"health": 9e6, "education": 3e6, "emergency": 2e6, "power": 14e6}
    rows = [[r.asset_id, r["name"], r.category, rng.choice(["good", "fair", "poor"]),
             int(round(values[r.category] * rng.uniform(.4, 2), -4)), departments[r.category],
             round(r.geometry.x, 5), round(r.geometry.y, 5)] for _, r in pick.iterrows()]
    rows += [
        ["AR-1001", "Sample pumping station", "water", "fair", 4200000, "Works", -0.21450, 5.58120],
        ["AR-1002", "Sample storm drain depot", "water", "poor", 1800000, "Works", -0.23310, 5.56480],
        ["AR-1003", "Swapped coordinates example", "health", "good", 2500000, "Health Directorate", 5.60370, -0.18700],
        ["AR-1004", "Missing coordinates example", "education", "good", 900000, "Education Directorate", "", ""],
        ["AR-1005", "Unknown condition example", "education", "excellent", 750000, "Education Directorate", -0.20100, 5.62000],
        ["AR-1001", "Repeated ID example", "water", "good", 100000, "Works", -0.21000, 5.58000],
    ]
    for target in (ROOT / "samples/asset_register_sample.csv", SNAPSHOT / "asset_register_sample.csv"):
        with open(target, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["AssetNo", "Description", "Class", "Condition", "ReplacementCost_GHS", "Department", "Longitude", "Latitude"])
            w.writerows(rows)


if __name__ == "__main__":
    d = districts()
    terrain.run(RAW, WORK)
    roads, water, waterways, streams, places, road_parts = base_layers(d)
    grid = analysis_grid(d, road_parts, water)
    a = assets(d, grid)
    d["area_km2"] = (d.area / 1e6).round(2)
    d["population"] = d.district_id.map(grid.groupby("district_id").population.sum()).round().astype(int)
    d["geometry"] = shapely.coverage_simplify(d.geometry.values, 40)
    layers = {
        "districts": d[["district_id", "name", "area_km2", "population", "geometry"]],
        "grid": grid.drop(columns=["row", "col"]),
        "streams": simplify(streams, 20), "waterways": simplify(waterways, 10), "water": simplify(water, 20),
        "roads": simplify(roads, 15), "places": places, "assets": a,
        "surroundings": simplify(surroundings(), 150),
    }
    write_gpkg(layers)
    write_snapshot(layers)
    write_sample(a)
    for name, gdf in layers.items():
        print(f"{name:10} {len(gdf):>7,}")
    print("population", int(d.population.sum()), " area km2", round(d.area_km2.sum()))
