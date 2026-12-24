# Administration

## Install and run

You need Python 3.11 or newer. From the `02_projects/accra_flood_gis` folder:

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m app
```

Open `http://localhost:8000`. The first start copies `seed/accra.gpkg` to `work/accra_live.gpkg`. All edits go to that copy.

## Share it on a network

By default only your own computer can connect. To serve others, set a key and listen on all addresses:

```bash
GIS_API_KEY='choose-a-long-random-key' .venv/bin/python -m app --host 0.0.0.0
```

Anyone who can reach the server can read everything, including the SQL console. The key protects changes only. For use beyond a trusted office network, put it behind a reverse proxy that provides HTTPS and sign-in.

| Setting | Effect |
|---|---|
| `GIS_API_KEY` | Required in the `X-API-Key` header for every change |
| `GIS_DB` | Path to the live database, if not `work/accra_live.gpkg` |

## Back up and restore

**Back up now** in Database writes a complete copy next to the live file, safely, while people are working. To schedule it:

```bash
curl -X POST -H "X-API-Key: $GIS_API_KEY" http://localhost:8000/api/db/backup
```

Copy backups to another machine. To restore, stop the server, delete `accra_live.gpkg-wal` and `accra_live.gpkg-shm` if they exist, replace `accra_live.gpkg` with the backup, and start again.

## Open the database in QGIS

For viewing, connect to `http://localhost:8000/ogc` as an OGC API Features layer. You can also open the GeoPackage directly. Make asset edits in the dashboard: it checks them, updates the district and records versions. QGIS edits skip those steps.

## Refresh the data

Install the development packages, then download and rebuild. This fetches about 180 MB and takes a few minutes.

```bash
.venv/bin/pip install -r requirements-dev.txt
```

```bash
.venv/bin/python etl/fetch.py
```

```bash
.venv/bin/python etl/build.py
```

This replaces the seed, not your live database. To start from the new seed, back up, then remove the live file. Asset edits do not carry over, so import your register again.

## Test

```bash
.venv/bin/python -m pytest
```

## If something goes wrong

| Problem | Fix |
|---|---|
| "Set GIS_API_KEY on the server" | You are editing from another computer. Set a key as above. |
| "This action needs a valid API key" | Enter the key under Systems. |
| "Someone else changed this asset" | Reopen the asset and make your change again. |
| Every import row says "Location is outside Greater Accra" | Longitude and latitude must be decimal degrees, not UTM metres. |
| Port 8000 is busy | Add `--port 8010`. |
