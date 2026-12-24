# User guide

## What this dashboard answers

Where in Greater Accra is water likely to collect, who and what is there, and which records need attention. It covers 29 districts in 62,370 cells of 240 m.

## Map

- **Click the map** to see the score and the four factors behind it.
- **Click an asset** to view or edit it. Dark red dots stand on high-risk ground.
- **Staff gauge.** Drag it to a height in metres. Blue marks ground up to that height above the drain it flows into. It replaces the risk colours until you return it to zero.
- **Area** limits the figures to one district.
- **Measure** adds up distance along the points you click.

## Risk

Pick a scenario, then move the sliders. The map, ranking and asset scores update at once.

| Scenario | How it decides |
|---|---|
| Drainage-led | Weighted score. Height above drainage counts most. |
| Equal weights | Weighted score. All four factors count the same. |
| Notebook rule | High risk only where elevation is up to 10 m, slope up to 5° and a stream is within 1,000 m. |

People exposed means people living in cells that score 60 or more, or that meet every condition under the notebook rule.

## Database

Browse tables, run read-only SQL and review the quality checks. If a result includes the `geom` column, **Show on map** draws it.

## Systems

Import a CSV from another system, or copy an address that Excel, Power BI, QGIS or another application can read. **Check rows** never changes anything. **Load rows** does.

## Read results with care

- This is a **screening model**. It shows where terrain favours flooding. It does not simulate rainfall, drain capacity, blocked culverts, tides or flood depth.
- It has **not been checked against recorded flood events**. Do that before using it for decisions about people or property.
- The elevation data includes rooftops and treetops, so dense built-up areas can look higher and safer than they are.
- Population is modelled, not counted. The total here is 5.30 million.
- Asset locations come from open directories. Some are missing, misplaced or closed.
