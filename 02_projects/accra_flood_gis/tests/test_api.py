import csv
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    os.environ["GIS_DB"] = str(tmp_path_factory.mktemp("db") / "test.gpkg")
    os.environ.pop("GIS_API_KEY", None)
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, client=("127.0.0.1", 1)) as client:
        yield client


def sample_rows():
    names = dict(AssetNo="asset_id", Description="name", Class="category", Condition="condition",
                 ReplacementCost_GHS="value_ghs", Department="department", Longitude="lon", Latitude="lat")
    with open(ROOT / "samples/asset_register_sample.csv", encoding="utf-8") as f:
        return [{names[k]: v for k, v in r.items()} for r in csv.DictReader(f)]


def query(api, sql):
    return api.post("/api/db/query", json={"sql": sql})


def test_every_shared_query_and_check_runs(api):
    shared = json.loads((ROOT / "web/shared/queries.json").read_text())
    for item in shared["queries"] + shared["checks"]:
        r = query(api, item["sql"])
        assert r.status_code == 200, (item["name"], r.text)


@pytest.mark.parametrize("sql", [
    "DELETE FROM assets", "DROP TABLE assets", "PRAGMA journal_mode = DELETE", "ATTACH '/tmp/x.db' AS x",
    "SELECT load_extension('x')", "SELECT 1; DELETE FROM assets", "VACUUM INTO '/tmp/x.gpkg'",
    "WITH x AS (SELECT 1) DELETE FROM assets"])
def test_console_refuses_writes(api, sql):
    assert query(api, sql).status_code == 422
    assert query(api, "SELECT count(*) FROM assets").json()["rows"][0][0] > 1000


def test_console_stops_runaway_queries_and_caps_rows(api):
    slow = query(api, "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT sum(i) FROM n")
    assert slow.status_code == 422 and "Stopped after" in slow.json()["detail"]
    many = query(api, "SELECT fid FROM grid").json()
    assert many["truncated"] and len(many["rows"]) == 500


def test_edit_cycle_versions_history_and_rtree(api):
    asset = dict(name="Test depot", category="other", lon=-0.2, lat=5.6)
    made = api.put("/api/assets/T-1", json=asset).json()
    assert made["version"] == 1 and made["district_id"]
    assert api.put("/api/assets/T-1", json=asset).status_code == 409
    moved = api.put("/api/assets/T-1", json={**asset, "lon": -0.05, "lat": 5.68, "version": 1}).json()
    assert moved["version"] == 2
    assert api.put("/api/assets/T-1", json={**asset, "version": 1}).status_code == 409
    box = api.get("/ogc/collections/assets/items", params={"bbox": "-0.0501,5.6799,-0.0499,5.6801"}).json()
    assert "T-1" in [f["properties"]["asset_id"] for f in box["features"]]
    assert api.delete("/api/assets/T-1", params={"version": 1}).status_code == 409
    assert api.delete("/api/assets/T-1", params={"version": 2}).status_code == 204
    actions = query(api, "SELECT action FROM asset_history WHERE asset_id = 'T-1' ORDER BY id").json()["rows"]
    assert actions == [["created"], ["updated"], ["deleted"]]


def test_import_previews_then_writes_then_is_idempotent(api):
    before = query(api, "SELECT count(*) FROM assets").json()["rows"]
    body = {"source_system": "Asset register", "rows": sample_rows()}
    preview = api.post("/api/import/assets", json=body).json()
    assert preview["counts"] == {"created": 2, "updated": 36, "unchanged": 0, "rejected": 4}
    reasons = [r["reason"] for r in preview["rows"] if r["status"] == "rejected"]
    assert reasons[0] == "Longitude and latitude look swapped"
    assert reasons[1] == "Coordinates are missing"
    assert "excellent" in reasons[2]
    assert reasons[3] == "This asset ID appears earlier in the file"
    assert query(api, "SELECT count(*) FROM assets").json()["rows"] == before
    assert api.post("/api/import/assets", json={**body, "dry_run": False}).json()["counts"] == preview["counts"]
    again = api.post("/api/import/assets", json={**body, "dry_run": False}).json()["counts"]
    assert again["created"] == again["updated"] == 0


def test_risk_outputs(api):
    rows = api.get("/api/risk/districts").json()
    assert len(rows) == 29 and 500_000 < sum(r["people_exposed"] for r in rows) < 800_000
    circle = api.get("/api/risk/point", params={"lon": -0.2076, "lat": 5.57}).json()
    legon = api.get("/api/risk/point", params={"lon": -0.187, "lat": 5.651}).json()
    assert circle["exposed"] and not legon["exposed"]
    assert api.get("/api/risk/point", params={"lon": -0.1, "lat": 5.4}).status_code == 404
    text = api.get("/api/risk/assets", params={"format": "csv", "exposed_only": True})
    assert text.text.startswith("\ufeffasset_id,") and "attachment" in text.headers["content-disposition"]


def test_ogc_paging(api):
    first = api.get("/ogc/collections/places/items", params={"limit": 200}).json()
    follow = next(l["href"] for l in first["links"] if l["rel"] == "next")
    second = api.get(follow).json()
    assert first["numberMatched"] == second["numberMatched"]
    assert not {f["id"] for f in first["features"]} & {f["id"] for f in second["features"]}


def test_write_access(api, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    body = {"source_system": "x", "rows": []}
    away = TestClient(app, client=("10.0.0.9", 1))
    assert away.post("/api/import/assets", json=body).status_code == 403
    monkeypatch.setenv("GIS_API_KEY", "secret")
    assert api.post("/api/import/assets", json=body).status_code == 401
    assert away.post("/api/import/assets", json=body, headers={"X-API-Key": "secret"}).status_code == 200


def test_backup_is_a_complete_database(api):
    from app import store
    from app.gpkg import connect
    name = api.post("/api/db/backup").json()["name"]
    copy = connect(store.DB.parent / name, readonly=True)
    assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert name in [b["name"] for b in api.get("/api/db/health").json()["backups"]]


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js is not installed")
def test_browser_model_matches_server(api):
    from app import risk, store
    script = """
      const fs = require('fs'), {score} = require('./web/risk.js');
      const g = JSON.parse(fs.readFileSync('web/snapshot/grid.json')).columns;
      const m = JSON.parse(fs.readFileSync('web/shared/model.json'));
      console.log(JSON.stringify(m.scenarios.map(s => { const x = score(g, s, m); return [x.length, x.reduce((a, b) => a + b, 0), x[500], x[40000]]; })));
    """
    js = json.loads(subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    for s, (n, total, a, b) in zip(risk.MODEL["scenarios"], js):
        py = risk.score(store.grid(), s)
        assert len(py) == n and total == pytest.approx(py.sum(), rel=1e-6)
        assert (a, b) == pytest.approx((py[500], py[40000]), abs=1e-3)
