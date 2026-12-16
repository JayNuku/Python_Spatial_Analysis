# Monitoring Encroachment on the Sakumono Ramsar Site, Ghana

Remote sensing course project. It uses free satellite imagery to measure how much of the
Sakumono (Sakumo) Ramsar Site has been lost to urban development since the site was
designated in 1992.

- **Site:** Sakumo Ramsar Site no. 565, Greater Accra, between Tema and Teshie-Nungua
- **Size:** about 1,364 ha (Ramsar Information Sheet, 2024)
- **Data:** Landsat 5/7/8/9 (1986+, 30 m), Sentinel-2 (10 m), Sentinel-1 radar
- **Tools:** Google Earth Engine via Python (`earthengine-api`, `geemap`)

See [`docs/proposal.md`](docs/proposal.md) for the full project proposal and [`docs/project_workflow.md`](docs/project_workflow.md) for the step-by-step procedures.

## Folder layout

```
Sakumono_Ramsar_Encroachment/
├── docs/proposal.md                        Project proposal for the instructor
├── src/sakumono.py                         Reusable functions (composites, indices, classification, change)
├── notebooks/
│   ├── 01_explore_imagery.ipynb            Boundary, composites, indices, first-look map, radar
│   └── 02_classify_and_detect_change.ipynb Random Forest, accuracy, areas, change matrix, encroachment
├── training_data/                          Your training points (one GeoJSON per year)
└── Output/                                 Generated maps/CSVs (ignored by git)
```

## Getting started

1. **Register for Earth Engine** (free for students):
   https://code.earthengine.google.com/register. Create or choose a Google Cloud project
   and note its project ID.
2. **Install packages** from the workspace root:

   ```bash
   source .venv/bin/activate
   ```

   ```bash
   pip install -r 02_projects/Sakumono_Ramsar_Encroachment/requirements.txt
   ```

3. **Set your project ID** in the setup cell of each notebook (`EE_PROJECT = "..."`).
   The first run opens a browser so you can log in.
4. Run `notebooks/01_explore_imagery.ipynb` to explore the site.
5. Collect training points (see `training_data/README.md`), then run notebook 02.

## Method in one line per step

| Step | What | Textbook section |
|---|---|---|
| Preprocessing | Dry-season (Nov-Mar) median composites with cloud/shadow masking | 4.4 |
| Indices | NDVI, MNDWI, NDBI | 4.6 |
| Classification | Random Forest, 5 classes, 70/30 train/test split | 4.7 |
| Accuracy | Confusion matrix, overall accuracy, kappa | 4.7 |
| Change detection | From-to matrix; natural to built-up = encroachment | 5.7 |
| Radar | Sentinel-1 VV/VH: water dark, buildings bright (double bounce) | 3.5 |

## Known limitations

- Landsat 7 images after 2003 have striping (SLC-off). Median compositing across several
  scenes fills most gaps, but check the 2002/2013 composites visually.
- 30 m pixels mix small houses with vegetation, so Landsat tends to **underestimate**
  scattered early-stage encroachment. Sentinel-2 at 10 m helps for recent years.
- Wet sand and bright bare soil can be confused with built-up land. Training points on
  the beach and on cleared plots reduce this.
