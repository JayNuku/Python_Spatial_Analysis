# Training data

Put one GeoJSON file per year in this folder:

```
training_1991.geojson
training_2002.geojson
training_2013.geojson
training_2025.geojson
```

Each point must have an integer `class` property:

| class | Land cover | What it looks like |
|---|---|---|
| 1 | Open water | The lagoon itself, dark in all bands |
| 2 | Wetland / marsh | Wet, grassy fringe around the lagoon; dark green, often flooded |
| 3 | Vegetation / grass / scrub | Drier grassland, shrubs, farms |
| 4 | Built-up | Roofs, roads, compounds, paved areas |
| 5 | Bare soil / sand | Beach, cleared plots, sand-winning pits, dumpsites |

## How to make the points

**Option A: geojson.io (easiest).** Open https://geojson.io, zoom to Sakumono, switch to the
satellite basemap and drop points. For each point add a property `class` with a number from 1 to 5.
Save as GeoJSON.

**Option B: QGIS.** Create a point layer with an integer `class` field, digitise over a
basemap or your exported Landsat composite, and export it as GeoJSON in EPSG:4326.

## Tips

- Use **Google Earth Pro historical imagery** (clock icon) to check what a spot was in older years.
  For 1991 and 2002 the high-resolution archive is thin, so use the Landsat false-colour composite
  from notebook 01 as your main guide.
- Put at least **30-50 points per class per year**, spread across the whole site rather than clustered.
- Points must sit in **pure** 30 m pixels. Avoid edges between two classes.
- Points that never changed (lagoon centre, old Tema housing) can be copied between years.
- See `training_template.geojson` for the expected format.
