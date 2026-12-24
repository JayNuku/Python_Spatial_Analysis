# Accra flood GIS

An interactive dashboard for flood risk in Greater Accra, built on the workflow in
`01_practice/notebooks/accra_flood_risk_mapping_project.ipynb` and on open data.

| Area | Where |
|---|---|
| Web map and dashboard | Map |
| Geospatial risk analysis | Risk |
| Spatial database management | Database |
| Integration with other systems | Systems, plus the REST and OGC APIs |
| Documentation and training | Guide |

## Run it

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app
```

Then open http://localhost:8000.

## Read more

- [User guide](web/docs/user-guide.md), including the limits of the model
- [Technical reference](web/docs/technical.md)
- [Administration](web/docs/admin.md)

This is a screening model. It has not been checked against recorded floods.
`samples/asset_register_sample.csv` contains made-up conditions, values and departments for practice.
