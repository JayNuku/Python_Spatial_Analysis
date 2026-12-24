# Technical reference

## How it fits together

1. `etl/fetch.py` downloads open data to `raw/`.
2. `etl/build.py` writes two outputs: the database `seed/accra.gpkg`, and `web/snapshot/` for the hosted demo, which needs no server.
3. `app/` serves the database to the browser, QGIS, Excel and other systems.

| Part | Role |
|---|---|
| `etl/terrain.py` | Fills the elevation model and derives slope, streams and height above drainage |
| `etl/build.py` | Aggregates to the grid, prepares layers, writes the database and snapshot |
| `app/gpkg.py` | Opens the GeoPackage and adds spatial SQL functions |
| `app/store.py` | Queries, edits, imports, backups |
| `app/main.py` | HTTP API |
| `app/risk.py`, `web/risk.js` | The same risk model in Python and JavaScript |
| `web/shared/` | Scenarios, SQL schema, saved queries and checks used by both sides |

## Terrain method

1. Merge four Copernicus GLO-30 tiles and project them to UTM zone 30N at 30 m.
2. Treat sea cells as the outlet, fill depressions and route flow in eight directions.
3. Mark a stream where 5,000 or more cells drain through, about 4.5 km².
4. Compute slope, distance to a stream, and height above nearest drainage (HAND): each cell's height minus that of the stream cell it flows into.
5. Aggregate to 240 m cells: median elevation and HAND, mean slope and stream distance, summed population and road length. Cells that are more than half open water are left out.

Steps 1 to 3 follow `accra_flood_risk_mapping_project.ipynb`. HAND is the addition: elevation alone misses low ground beside inland drains.

## Risk score

For the weighted method, each factor scores

```
max(0, 1 − value ÷ (2 × threshold))
```

which is 1 at zero, 0.5 at the threshold and 0 at twice the threshold. The score is the weighted mean, out of 100. Classes start at 40 (moderate), 60 (high) and 75 (very high). These cut-offs are judgement, not calibration.

For the "all conditions" method, a cell is high risk when every active factor is at or below its threshold.

## Spatial SQL

The database is SQLite in GeoPackage format. These functions are available:

`ST_X` `ST_Y` `ST_MinX` `ST_MinY` `ST_MaxX` `ST_MaxY` `ST_AsText` `ST_GeometryType` `ST_IsValid` `ST_IsEmpty` `ST_Within(a, b)` `ST_Distance_m(a, b)` `ST_Area_km2(a)` `ST_Length_km(a)` `ST_MakePoint(lon, lat)`

Distances and areas use a local flat-earth approximation that is accurate to about 0.1% here. On the server each layer also has an R-tree, which keeps box searches fast:

```sql
SELECT a.* FROM assets a
JOIN rtree_assets_geom r ON r.id = a.fid
WHERE r.minx > -0.25 AND r.maxx < -0.20
  AND r.miny > 5.55 AND r.maxy < 5.60
```

The console opens the file read-only, accepts one `SELECT`, stops after 5 seconds and returns up to 500 rows.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/risk/districts` | Exposure by district. Add `format=csv`, `scenario=equal` |
| `GET /api/risk/assets` | Score per asset. Add `exposed_only=true` |
| `GET /api/risk/point?lon=&lat=` | Score at one location |
| `GET /api/assets/{id}` | One asset |
| `PUT /api/assets/{id}` | Create, or update when `version` is sent |
| `DELETE /api/assets/{id}?version=` | Delete |
| `POST /api/import/assets` | Batch create and update. `dry_run` is true unless you set it to false |
| `POST /api/db/query` | Read-only SQL |
| `GET /ogc` | OGC API Features, for GIS software |

The full reference is at `/docs` on a running server. API results always use the published scenarios, not slider changes made in someone's browser.

A stale `version` returns 409, so two people cannot overwrite each other. Import rows carry no version: the source system wins.

## Data sources

| Data | Source | Licence |
|---|---|---|
| Elevation | Copernicus DEM GLO-30 | Copernicus DEM licence |
| Population | Meta High Resolution Settlement Layer | CC BY 4.0 |
| Districts | geoBoundaries, Ghana Statistical Service 2019 | CC BY 4.0 |
| Roads, water, places, assets | Overture Maps, OpenStreetMap contributors | ODbL and CDLA Permissive 2.0 |
