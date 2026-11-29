# Project Proposal

**Title:** Monitoring Urban Encroachment on the Sakumono Ramsar Site, Ghana (1991–2025) Using Multi-temporal Satellite Imagery

**Course:** Remote Sensing
**Student:** _[Your name]_
**Date:** _[Date]_

---

## 1. Background

The Sakumo Ramsar Site (Ramsar site no. 565) is a coastal lagoon and wetland in Greater Accra,
between Tema and Teshie–Nungua. It was designated a Wetland of International Importance on
14 August 1992 and covers about 1,364 ha. The wetland supports migratory and resident waterbirds,
fisheries, and natural flood storage for the surrounding communities.

The site sits inside one of the fastest-growing urban corridors in Ghana. Housing, roads, waste
dumping and sand winning have pushed into the wetland and its buffer zone. Because these changes
happen gradually and across a large area, they are hard to track on the ground. Satellite imagery
gives a consistent, repeatable record going back to before the site was designated.

## 2. Objectives

1. Map land cover inside the Ramsar site and a 1 km buffer for 1991, 2002, 2013 and 2025.
2. Measure how much wetland, open water and vegetation became built-up land in each period.
3. Identify where encroachment is concentrated (hotspots) and whether it is accelerating.
4. Assess how well optical (Landsat, Sentinel-2) and radar (Sentinel-1) data separate built-up
   land from wetland in this cloudy coastal setting.

## 3. Research questions

- How much of the Sakumono Ramsar Site has become built-up land since 1991?
- Which parts of the site are under the most pressure?
- Has the rate of encroachment changed over time?
- Has the open water area of the lagoon changed?

## 4. Data

| Dataset | Period | Resolution | Purpose |
|---|---|---|---|
| Landsat 5 TM, 7 ETM+, 8/9 OLI (Collection 2, Level 2) | 1986–present | 30 m | Long-term land-cover change |
| Sentinel-2 MSI (surface reflectance) | 2017–present | 10 m | Detailed recent mapping |
| Sentinel-1 SAR (VV, VH) | 2015–present | ~10 m | Cloud-independent built-up and water detection |
| WDPA boundary (ID 67968) | — | — | Official Ramsar site boundary |
| Google Earth historical imagery | Various | < 1 m | Training and validation points |
| Field photos (optional site visit) | 2025/26 | GPS points | Ground truth |

All data are free and accessed through Google Earth Engine.

## 5. Methodology

1. **Preprocessing (textbook §4.4).** Select dry-season (November–March) scenes to limit cloud
   cover, mask clouds and shadows using the quality band, and build median composites.
2. **Spectral indices (§4.6).** Compute NDVI (vegetation), MNDWI (water) and NDBI (built-up).
3. **Supervised classification (§4.7).** Classify each year into five classes (open water,
   wetland/marsh, vegetation, built-up, bare soil/sand) using a Random Forest classifier trained on
   points interpreted from high-resolution imagery.
4. **Accuracy assessment.** Hold back 30% of the points for testing and report the confusion
   matrix, overall accuracy, producer's and user's accuracy, and kappa.
5. **Change detection (§5.7).** Use post-classification comparison to build from–to change
   matrices. Encroachment is defined as any pixel that changed from water, wetland or vegetation
   to built-up.
6. **Radar comparison (Chapter 3).** Compare Sentinel-1 backscatter with the optical results for
   recent years. Built-up areas show strong double-bounce returns and calm water appears dark.

Processing is done in Python with the Earth Engine API and `geemap`. Final maps are laid out in QGIS.

## 6. Expected outputs

- Land-cover maps for 1991, 2002, 2013 and 2025
- A table and chart of area per class over time
- From–to change matrices and an encroachment hotspot map
- Accuracy assessment tables for each year
- A final report and presentation discussing the results against Ramsar conservation obligations

## 7. Timeline

| Weeks | Task |
|---|---|
| 1–2 | Literature review; Earth Engine setup; obtain boundary |
| 3–4 | Build composites; explore indices and first-look maps |
| 5–7 | Collect training points for each year |
| 8–9 | Classification and accuracy assessment |
| 10–11 | Change detection; radar comparison; optional site visit |
| 12–13 | Map layout in QGIS; write report |
| 14 | Final presentation |

## 8. Limitations

- At 30 m, Landsat mixes small buildings with vegetation and will likely underestimate early,
  scattered encroachment.
- High-resolution reference imagery for the early 1990s is limited, so older training points rely
  more on interpretation of the Landsat composites themselves.
- Landsat 7 scan-line gaps after 2003 and persistent coastal cloud reduce the number of clear
  observations in some years.
- Wet sand, bare plots and dumpsites can be spectrally similar to built-up surfaces.

## 9. Significance

The results give a measured, mapped record of how much of a protected wetland has been lost and
where. This evidence can support the Ghana Wildlife Division, the Tema Metropolitan Assembly and
local conservation groups in enforcing the site boundary and planning restoration. The same
method can be repeated cheaply every year as new imagery arrives.

## References

- Canada Centre for Remote Sensing. *Fundamentals of Remote Sensing* (tutorial).
- Ramsar Sites Information Service. *Sakumo, Ramsar Site no. 565*. https://rsis.ramsar.org/ris/565
- UNEP-WCMC & IUCN. *Protected Planet: Sakumo Ramsar Site (WDPA ID 67968)*. https://www.protectedplanet.net/67968
- Gorelick, N. et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, 202, 18–27.
- Wu, Q. (2020). geemap: A Python package for interactive mapping with Google Earth Engine. *Journal of Open Source Software*, 5(51), 2305.
