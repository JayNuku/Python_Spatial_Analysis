"""HTTP API and web app. Run with:  python -m app"""
import csv
import hmac
import io
import os
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import risk, store
from .gpkg import connect


@asynccontextmanager
async def lifespan(_):
    store.prepare()
    store.grid()
    yield


app = FastAPI(title="Accra flood GIS", version="1.0", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2000)


def reader():
    db = connect(store.DB, readonly=True)
    try:
        yield db
    finally:
        db.close()


def writer():
    """One transaction per request: commit on success, roll back on any error."""
    db = connect(store.DB)
    db.isolation_level = None
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise
    finally:
        db.close()


def may_write(request: Request, x_api_key: Annotated[str | None, Header()] = None):
    """With GIS_API_KEY set, writes need it. Without it, only this computer may write."""
    key = os.environ.get("GIS_API_KEY")
    if key:
        if not hmac.compare_digest((x_api_key or "").encode(), key.encode()):
            raise HTTPException(401, "This action needs a valid API key.")
    elif request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Set GIS_API_KEY on the server to allow changes from other computers.")


Reader = Annotated[object, Depends(reader, scope="function")]
Writer = Annotated[object, Depends(writer, scope="function")]
Allowed = Depends(may_write)


@app.exception_handler(store.Invalid)
def invalid(_, e):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(store.Conflict)
def conflict(_, e):
    return JSONResponse({"detail": str(e)}, 409)


# ---------- dashboard ----------

@app.get("/api/meta", tags=["dashboard"])
def meta(db: Reader):
    return {"mode": "server", "needs_key": bool(os.environ.get("GIS_API_KEY")),
            "sources": [dict(r) for r in db.execute("SELECT * FROM source")]}


@app.get("/api/grid", tags=["dashboard"])
def grid():
    return JSONResponse(store.grid_json())


@app.get("/api/layers/{layer}", tags=["dashboard"])
def layer(layer: str, db: Reader):
    known(db, layer)
    return JSONResponse({"type": "FeatureCollection", "features": store.features(db, layer)[0]})


# ---------- database ----------

class Sql(BaseModel):
    sql: str = Field(min_length=1, max_length=10_000)


@app.get("/api/db/tables", tags=["database"])
def tables(db: Reader):
    return store.catalogue(db)


@app.post("/api/db/query", tags=["database"])
def query(body: Sql):
    return store.run_query(body.sql)


@app.get("/api/db/health", tags=["database"])
def health(db: Reader):
    return store.health(db)


@app.post("/api/db/backup", tags=["database"], dependencies=[Allowed], status_code=201)
def backup():
    return {"name": store.backup()}


# ---------- assets ----------

class Asset(BaseModel):
    name: str = Field(max_length=300)
    category: str
    condition: str | None = None
    value_ghs: float | None = None
    department: str | None = Field(None, max_length=200)
    lon: float
    lat: float
    version: int | None = Field(None, description="The version you edited. Omit it when creating.")


class Import(BaseModel):
    source_system: str = Field(min_length=1, max_length=100)
    rows: list[dict] = Field(max_length=20_000)
    dry_run: bool = True


@app.get("/api/assets/{asset_id}", tags=["assets"])
def get_asset(asset_id: str, db: Reader):
    row = store.current(db, asset_id)
    if row is None:
        raise HTTPException(404, "No asset has that ID.")
    return {k: row[k] for k in row.keys() if k not in ("geom", "fid")}


@app.put("/api/assets/{asset_id}", tags=["assets"], dependencies=[Allowed])
def put_asset(asset_id: str, body: Asset, db: Writer):
    if body.version is None and store.current(db, asset_id):
        raise store.Conflict("An asset with this ID already exists.")
    clean = store.clean_asset({**body.model_dump(), "asset_id": asset_id})
    store.upsert(db, clean, store.district_shapes(db), "Dashboard", body.version)
    return get_asset(asset_id, db)


@app.delete("/api/assets/{asset_id}", tags=["assets"], dependencies=[Allowed], status_code=204)
def delete_asset(asset_id: str, version: int, db: Writer):
    row = store.current(db, asset_id)
    if row is None:
        raise HTTPException(404, "No asset has that ID.")
    if row["version"] != version:
        raise store.Conflict("Someone else changed this asset. Reload it and try again.")
    db.execute("DELETE FROM assets WHERE fid = ?", (row["fid"],))


@app.post("/api/import/assets", tags=["integration"], dependencies=[Allowed])
def import_assets(body: Import, db: Writer):
    return store.import_rows(db, body.source_system.strip(), body.rows, body.dry_run)


# ---------- risk results for other systems ----------

Format = Literal["json", "csv"]


def chosen(scenario: Annotated[str, Query(description="drainage, equal or notebook")] = "drainage"):
    found = risk.scenario(scenario)
    if found is None:
        raise HTTPException(404, "No scenario has that ID.")
    return found


Scenario = Annotated[dict, Depends(chosen)]


def spreadsheet_safe(v):
    """Names come from open directories; stop a spreadsheet from running one as a formula."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def as_table(rows, fmt, name):
    if fmt == "json":
        return JSONResponse(rows)
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, rows[0].keys())
        w.writeheader()
        w.writerows({k: spreadsheet_safe(v) for k, v in r.items()} for r in rows)
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


@app.get("/api/risk/districts", tags=["integration"])
def risk_districts(params: Scenario, db: Reader, format: Format = "json"):
    return as_table(store.district_risk(db, params), format, "district_risk")


@app.get("/api/risk/assets", tags=["integration"])
def risk_assets(params: Scenario, db: Reader, exposed_only: bool = False, format: Format = "json"):
    rows = [r for r in store.asset_risk(db, params) if r["exposed"] or not exposed_only]
    return as_table(rows, format, "asset_risk")


@app.get("/api/risk/point", tags=["integration"])
def risk_point(params: Scenario, db: Reader, lon: float, lat: float):
    found = store.point_risk(db, lon, lat, params)
    if found is None:
        raise HTTPException(404, "That point is on open water or outside Greater Accra.")
    return found


# ---------- OGC API - Features, read only: QGIS, ArcGIS and GDAL connect here ----------

GEOJSON = "application/geo+json"


def known(db, layer):
    if layer not in store.spatial_layers(db):
        raise HTTPException(404, "No layer has that name.")


def link(request, path, rel, kind="application/json"):
    return {"href": f"{str(request.base_url).rstrip('/')}{path}", "rel": rel, "type": kind}


def collection(request, db, name):
    about = db.execute("SELECT description FROM source WHERE layer = ?", (name,)).fetchone()
    box = db.execute("SELECT min_x, min_y, max_x, max_y FROM gpkg_contents WHERE table_name = ?", (name,)).fetchone()
    return {"id": name, "title": name.capitalize(), "description": about[0] if about else "", "itemType": "feature",
            "extent": {"spatial": {"bbox": [list(box)], "crs": "http://www.opengis.net/def/crs/OGC/1.3/CRS84"}},
            "crs": ["http://www.opengis.net/def/crs/OGC/1.3/CRS84"],
            "links": [link(request, f"/ogc/collections/{name}", "self"),
                      link(request, f"/ogc/collections/{name}/items", "items", GEOJSON)]}


@app.get("/ogc", tags=["ogc"])
@app.get("/ogc/", include_in_schema=False)
def ogc_landing(request: Request):
    return {"title": app.title, "description": "Flood risk layers for Greater Accra", "links": [
        link(request, "/ogc", "self"), link(request, "/openapi.json", "service-desc", "application/vnd.oai.openapi+json;version=3.0"),
        link(request, "/ogc/conformance", "conformance"), link(request, "/ogc/collections", "data")]}


@app.get("/ogc/conformance", tags=["ogc"])
def ogc_conformance():
    base = "http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/"
    return {"conformsTo": [base + "core", base + "geojson"]}


@app.get("/ogc/collections", tags=["ogc"])
def ogc_collections(request: Request, db: Reader):
    return {"links": [link(request, "/ogc/collections", "self")],
            "collections": [collection(request, db, n) for n in store.spatial_layers(db)]}


@app.get("/ogc/collections/{name}", tags=["ogc"])
def ogc_collection(name: str, request: Request, db: Reader):
    known(db, name)
    return collection(request, db, name)


@app.get("/ogc/collections/{name}/items", tags=["ogc"])
def ogc_items(name: str, request: Request, db: Reader, bbox: str | None = None,
              limit: Annotated[int, Query(ge=1)] = 100, offset: Annotated[int, Query(ge=0)] = 0):
    known(db, name)
    box = None
    if bbox:
        try:
            box = [float(v) for v in bbox.split(",")]
            box = {4: box, 6: [*box[:2], *box[3:5]]}[len(box)]
        except (ValueError, KeyError):
            raise HTTPException(400, "bbox must be west,south,east,north.") from None
    limit = min(limit, 5000)
    found, total = store.features(db, name, box, limit, offset)
    links = [link(request, f"/ogc/collections/{name}/items", "self", GEOJSON)]
    if offset + len(found) < total:
        extra = f"&bbox={','.join(map(str, box))}" if box else ""
        links.append(link(request, f"/ogc/collections/{name}/items?limit={limit}&offset={offset + limit}{extra}", "next", GEOJSON))
    return JSONResponse({"type": "FeatureCollection", "features": found, "numberMatched": total,
                         "numberReturned": len(found), "links": links}, media_type=GEOJSON)


@app.get("/ogc/collections/{name}/items/{fid}", tags=["ogc"])
def ogc_item(name: str, fid: int, db: Reader):
    known(db, name)
    row = db.execute(f"SELECT * FROM {store.quote(name)} WHERE fid = ?", (fid,)).fetchone()
    if row is None:
        raise HTTPException(404, "No feature has that ID.")
    return JSONResponse(store.to_feature(row), media_type=GEOJSON)


app.mount("/", StaticFiles(directory=store.ROOT / "web", html=True), name="web")
