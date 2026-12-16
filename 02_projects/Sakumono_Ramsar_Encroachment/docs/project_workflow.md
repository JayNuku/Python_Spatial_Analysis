# Project Workflow: Step-by-Step Procedures

**Project:** Monitoring Urban Encroachment on the Sakumono Ramsar Site, Ghana (1991–2025)

This guide takes you through the whole project, from setup to final presentation. Each phase lists:
- **Steps**: what to do
- **Procedure**: how to do it, including which notebook cell or tool to use
- **Check**: how to know the step worked before you move on
- **Output**: what you should have at the end

Section numbers such as §4.7 refer to the CCRS *Fundamentals of Remote Sensing* textbook.

---

## Overview

| Phase | Name | Weeks | Main output |
|---|---|---|---|
| 0 | Planning and proposal | 1 | Approved proposal |
| 1 | Literature review and site background | 1–2 | Background notes and reference list |
| 2 | Software and data setup | 2 | Working Earth Engine connection |
| 3 | Study area definition | 2 | Boundary and buffer maps |
| 4 | Image acquisition and preprocessing | 3–4 | Quality-checked composites for 4 years |
| 5 | Spectral indices and exploration | 4 | Index maps and first-look land cover |
| 6 | Training and validation data | 5–7 | Reference points for each year |
| 7 | Supervised classification | 8 | Land-cover maps for each year |
| 8 | Accuracy assessment | 9 | Confusion matrices, accuracy and kappa |
| 9 | Change detection and encroachment analysis | 10 | Change matrices, encroachment and hotspot maps |
| 10 | Radar analysis (optional) | 10–11 | Sentinel-1 comparison |
| 11 | Field validation (optional) | 11 | Field photos and checked points |
| 12 | Cartography and figures | 12 | Final maps and charts |
| 13 | Report writing | 12–13 | Final report |
| 14 | Presentation | 14 | Slides and talk |

---

## Phase 0: Planning and proposal (Week 1)

**Steps**
1. Confirm with your instructor that the topic, scope and expected deliverables are acceptable.
2. Fill in your name and date in `docs/proposal.md` and submit it.
3. Agree on the study years. The defaults are 1991, 2002, 2013 and 2025: just before
   designation, then roughly every 11 years.

**Check:** The instructor has approved the proposal, or you have noted the changes they asked for.

**Output:** Approved proposal and a fixed list of study years.

---

## Phase 1: Literature review and site background (Weeks 1–2)

**Steps**
1. Read the Ramsar Information Sheet for Sakumo (site 565). Note the boundary, the ecological
   features, the threats it lists and who manages the site.
2. Find 5–10 studies on:
   - wetland loss or urban growth in Accra and Tema
   - land-cover change detection with Landsat in West Africa
   - Random Forest classification in Earth Engine
3. Note the methods and accuracy levels these studies report, so you can compare your results with them later.
4. Find out who manages the site (Ghana Wildlife Division, Forestry Commission) and which local
   assemblies border it (Tema Metropolitan, Krowor, Ledzokuku).

**Procedure:** Use Google Scholar with keywords such as *Sakumo lagoon*, *Sakumono wetland*,
*Accra urban expansion Landsat*, *wetland encroachment Ghana remote sensing*. Keep a reference
list in Zotero or a simple spreadsheet.

**Check:** You can explain in two or three sentences why the site matters and what threatens it.

**Output:** A 1–2 page background summary and a reference list. These become the report's introduction.

---

## Phase 2: Software and data setup (Week 2)

**Steps**
1. **Register for Earth Engine** at https://code.earthengine.google.com/register. Choose
   *noncommercial / academic* use, then create or select a Google Cloud project and note its **project ID**.
2. **Install the Python packages** from the workspace folder:
   ```bash
   source .venv/bin/activate
   pip install -r 02_projects/Sakumono_Ramsar_Encroachment/requirements.txt
   ```
3. **Install QGIS** (free) for the final map layouts.
4. **Install Google Earth Pro** (free). You will need its historical imagery slider for training points.
5. Open `notebooks/01_explore_imagery.ipynb`, set `EE_PROJECT = "your-project-id"` in the
   setup cell and run that cell. Log in when the browser window opens.

**Check:** The setup cell prints `Earth Engine ready`.

**Output:** A working environment. If you see a permissions error, the Cloud project probably
doesn't have the Earth Engine API enabled. Enable it in the Google Cloud console.

---

## Phase 3: Study area definition (Week 2)

**Steps**
1. Load the official Ramsar boundary from the World Database on Protected Areas (WDPA ID 67968).
2. Create a 1 km buffer around the boundary as the analysis area, so that pressure at the edges is captured.
3. Check the boundary over satellite imagery.

**Procedure:** Run Section 2 of notebook 01. It prints the area of the site and of the buffered study area.

**Check**
- The reported Ramsar area should be close to **1,364 ha**. A small difference is normal.
- The yellow outline should follow the lagoon and its surrounding wetland.
- If the area is far off, or you only see a box, the WDPA polygon didn't load. The code then falls
  back to a rectangle. Report this and download the boundary manually from protectedplanet.net.

**Output:** A study-area map. Take a screenshot for the report's "Study area" section.

---

## Phase 4: Image acquisition and preprocessing (Weeks 3–4) — §4.4

**Steps**
1. Build one **dry-season** median composite for each study year.
2. Record how many scenes went into each composite.
3. Check each composite visually for cloud, haze, stripes and gaps.

**Procedure**
- Run Section 3 of notebook 01. For each year, `sk.landsat_composite(year, aoi)`:
  1. collects Landsat 5, 7, 8 and 9 surface-reflectance images that cover the site
  2. keeps only **November–March** images, from the dry season before the target year through the dry season after it
  3. masks clouds, cirrus and cloud shadow using the `QA_PIXEL` quality band
  4. applies the Collection 2 scale factors, so pixel values become surface reflectance from 0 to 1
  5. takes the per-pixel **median**, which removes leftover clouds and outliers
- Which sensors cover each year:

  | Year | Sensors in the window | Things to watch |
  |---|---|---|
  | 1991 | Landsat 5 only | Few archived scenes for West Africa in the early 1990s |
  | 2002 | Landsat 5 and 7 | Good; this is before Landsat 7's scan-line fault (May 2003) |
  | 2013 | Landsat 7 (striped) and 8 | Landsat 5 ended in 2011; Landsat 8 data starts in April 2013 |
  | 2025 | Landsat 8 and 9 | Best quality |

**Check**
- **Scene count.** If a year has fewer than about 3 scenes, widen the window:
  `sk.landsat_composite(1991, aoi, widen_years=2)`. Report the final window in your methods.
- **True-colour view.** Look for white cloud patches, black holes (no clear pixels) and diagonal
  stripes (Landsat 7 gaps).
- **Harmattan haze.** Dry-season images from December to February can look washed out because of
  Harmattan dust. The median usually handles this, but if a composite looks hazy, compare it with
  a November-only or March-only composite.

**Output:** Four checked composites and a table for your methods section listing year, date
window, sensors and number of scenes.

---

## Phase 5: Spectral indices and exploration (Week 4) — §4.6

**Steps**
1. Compute NDVI, MNDWI and NDBI for each composite.
2. Map them and describe what each one shows at Sakumono.
3. Chart the mean index values inside the Ramsar site over time.
4. Run the rule-based "first look" classification.

**Procedure:** Run Sections 4 and 5 of notebook 01.

| Index | Formula | What a high value means |
|---|---|---|
| NDVI | (NIR − Red) / (NIR + Red) | Green vegetation |
| MNDWI | (Green − SWIR1) / (Green + SWIR1) | Open water |
| NDBI | (SWIR1 − NIR) / (SWIR1 + NIR) | Built-up and bare surfaces |

**Check**
- The lagoon should have high MNDWI.
- Marsh and grassland should have high NDVI.
- Housing estates should have high NDBI.
- Note where the first-look map is clearly wrong. Wet sand, beaches and cleared plots are often
  labelled built-up. **These are the places where you most need training points.**

**Output**
- Index maps and the `index_trend.png` chart
- A list of confused areas
- A rough first idea of the trend, which you will confirm in Phase 9

---

## Phase 6: Training and validation data (Weeks 5–7) — §4.7

This is the most time-consuming phase, and the one that matters most for your results.

**Steps**
1. Confirm the five classes and write a one-line definition for each:

   | Code | Class | Definition for this project |
   |---|---|---|
   | 1 | Open water | Permanent lagoon water surface |
   | 2 | Wetland / marsh | Seasonally flooded vegetation around the lagoon |
   | 3 | Vegetation | Dry grassland, scrub, farms and trees |
   | 4 | Built-up | Buildings, roads, paved areas and compounds |
   | 5 | Bare soil / sand | Beach, cleared plots, sand-winning pits and dumpsites |

2. Collect reference points for each year.
3. Keep part of the points aside for validation. The code holds back 30% at random.

**Procedure**
- **Sample design.** Use stratified sampling: a minimum of **30–50 points per class per year**,
  with more points for classes that cover more area, such as built-up. Spread the points across
  the whole site; don't cluster them.
- **Where to digitise.** Use geojson.io or QGIS. See `training_data/README.md` for the steps.
  Save each year as `training_<year>.geojson` with an integer `class` property.
- **Deciding what a point was in a past year**
  - **2025 and 2013:** Google Earth Pro historical imagery (clock icon) gives clear high-resolution views.
  - **2002 and 1991:** high-resolution archive images are rare. Use the Landsat **false-colour
    composite** (NIR-Red-Green) from notebook 01 and the 1990s Ghana topographic sheets if your
    department has them. Only label points you are confident about.
- **Pure pixels.** Each point should sit in the middle of an area at least 3×3 Landsat pixels
  (90 × 90 m) of one class. Avoid edges.
- **Reuse stable points.** Places that never changed, such as the lagoon centre or old Tema
  Community housing, can be copied between years. Check each one in every year first.
- **Keep a log.** For each file, record the date, the image source used and the number of points per class.

**Check:** Notebook 02, Section 2, prints the number of points per class for each year. No class
should have fewer than 30.

**Output:** Four GeoJSON files and a short sampling log for your methods section.

---

## Phase 7: Supervised classification (Week 8) — §4.7

**Steps**
1. Train a Random Forest classifier for each year using the composite bands plus the three indices.
2. Classify each composite into the five classes.
3. Check the maps visually.

**Procedure:** Run Section 3 of notebook 02. For each year, `sk.train_and_classify()`:
- samples the 9 input layers (6 reflectance bands and 3 indices) at each training point
- splits the points into 70% training and 30% testing
- trains a 200-tree Random Forest and classifies the whole study area

**Check**
- Compare each map side by side with the true-colour composite. Obvious errors usually mean
  there are too few or poorly placed training points for that class.
- **If it needs improving,** add 10–20 points where the errors are and re-run. Two or three
  rounds of this are normal.
- If the map looks speckled ("salt and pepper"), smooth it with
  `classified[y] = classified[y].focalMode(1)` and say in your methods that you did this.

**Output:** Four land-cover maps.

---

## Phase 8: Accuracy assessment (Week 9) — §4.7

**Steps**
1. Produce a confusion matrix for each year from the 30% test points.
2. Report overall accuracy, kappa, producer's accuracy and user's accuracy.
3. Interpret the errors.

**Procedure:** Notebook 02, Section 3 prints overall accuracy and kappa. The next cell shows the
confusion matrix. Copy all four matrices into a spreadsheet for the report.

**Check:** Use these targets as a guide.

| Measure | Acceptable | Good |
|---|---|---|
| Overall accuracy | ≥ 75% | ≥ 85% |
| Kappa | ≥ 0.70 | ≥ 0.80 |
| Built-up: producer's and user's accuracy | ≥ 75% | ≥ 85% |

The built-up class matters most, because the encroachment figure depends on it. If its accuracy
is low, go back to Phase 6.

**How to interpret errors**
- **Producer's accuracy** answers: of the real built-up points, how many did the map find? A low
  value means built-up area is underestimated.
- **User's accuracy** answers: of the pixels mapped as built-up, how many really are built-up? A
  low value means built-up area is overestimated.
- Name the classes that get confused (usually bare soil and built-up, or wetland and vegetation)
  and explain why. Similar reflectance and mixed 30 m pixels are the usual causes.

**For a stronger project:** collect a separate validation set with *stratified random* points
generated over the classified map, not reused training points. Use it to report
**area-adjusted estimates with confidence intervals** (Olofsson et al., 2014). This is the
standard for land-change reporting.

**Output:** An accuracy table and four confusion matrices.

---

## Phase 9: Change detection and encroachment analysis (Week 10) — §5.7

**Steps**
1. Calculate the area of each class for each year.
2. Build a from–to change matrix for the full period (1991–2025) and for each sub-period.
3. Map encroachment, meaning pixels that changed from water, wetland or vegetation to built-up.
4. Calculate the rate of encroachment for each period.
5. Identify hotspots.

**Procedure**
- Run Sections 4 and 5 of notebook 02. They save:
  - `class_areas_ha.csv` and the area-over-time chart
  - `change_matrix_<y0>_<y1>.csv`
  - `encroachment_by_period.csv` (hectares and hectares per year)
- **Read the change matrix.** Rows are the earlier year and columns the later year; the diagonal
  shows land that didn't change. Focus on these cells:
  - **Wetland → Built-up**
  - **Vegetation → Built-up**
  - **Open water → Built-up or Bare** (land reclamation or infilling)
  - **Wetland → Bare** (often the first stage of building)
- **Hotspots**
  - Export the encroachment GeoTIFF from Section 6 of notebook 02 and open it in QGIS.
  - Either overlay a 250 m grid and count encroached pixels per cell, or convert the pixels to
    points and run a **Heatmap** (kernel density).
  - Describe which edges (north, east, south, west) and which neighbourhoods carry most of the change.
- **Inside the site or in the buffer?** Calculate encroachment separately inside the Ramsar
  boundary and in the 1 km buffer. Change inside the boundary is a direct violation of the protected area.

**Check**
- Built-up area shouldn't go *down* between years unless you can see demolitions on the imagery.
  A drop usually means a classification error.
- Totals across classes should add up to the site area each year.

**Output**
- Area table and chart
- Change matrices
- Encroachment rates
- Hotspot map

---

## Phase 10: Radar analysis (optional, Weeks 10–11) — Chapter 3

**Steps**
1. Create Sentinel-1 VV/VH composites for 2016 and 2025.
2. Compare backscatter for water, wetland and built-up areas.
3. Optionally, add the radar bands to the classification for 2016 onwards and check whether accuracy improves.

**Procedure**
- Run Section 6 of notebook 01.
- To test whether radar improves the classification, stack the bands before classifying:
  `image = composites[2025].addBands(sk.sentinel1_composite(2025, aoi))`. Also add `"VV", "VH"`
  to `FEATURE_BANDS` in `src/sakumono.py`.

**Check:** Water should be dark (about −20 dB or lower) and built-up areas bright (about −5 dB or
higher) in VV.

**Output:** A comparison figure, plus a short discussion of how radar helps in cloudy coastal areas
(double bounce from buildings, specular reflection from water; §3.5).

---

## Phase 11: Field validation (optional, Week 11)

**Steps**
1. Prepare a list of 20–40 check points from your 2025 map. Include points from every class and
   from the hotspots.
2. Visit the site and record the actual land cover at each point.
3. Compare what you recorded with what the map says.

**Procedure**
- Load the points onto your phone. QField, Google My Maps and Avenza Maps all work offline.
- At each point, take a GPS-tagged photo facing north and note the class and anything relevant,
  such as new construction, dumping, sand winning or fencing.

**Safety and permissions**
- Go with a partner, in daylight.
- Carry your student ID and a letter from the department.
- Don't enter private compounds or construction sites.
- Ask permission from community leaders if needed.

**Output:** A field photo log, a field accuracy figure, and photos to illustrate the report.

---

## Phase 12: Cartography and figures (Week 12)

**Steps**
1. Export the GeoTIFFs (notebook 02, Section 6) and open them in QGIS.
2. Make these maps:
   - **Study area:** location in Ghana, inset map, boundary and buffer
   - **Land cover:** one map per year, or four panels on one page with a shared legend
   - **Encroachment:** new built-up area for each period, in graded colours
   - **Hotspots:** heatmap or grid map
3. Include on every map: a title, legend, scale bar, north arrow, coordinate grid or reference
   system, data source and date, and your name.

**Procedure:** Use the QGIS Print Layout. Keep the same class colours as the notebooks
(water blue, wetland dark green, vegetation light green, built-up red, bare soil tan) so that
maps and charts match.

**Output:** 5–7 finished maps and 2–3 charts: area over time, encroachment rate per period and
the index trend.

---

## Phase 13: Report writing (Weeks 12–13)

**Suggested structure** (adjust to your course's requirements):

1. **Introduction:** wetlands, the Ramsar Convention, why Sakumono matters, and your objectives (Phases 0–1)
2. **Study area:** location, size, history and threats, with the study-area map (Phase 3)
3. **Data and methods**
   - Data table: sensors, years, resolution and scene counts (Phase 4)
   - Preprocessing (Phase 4)
   - Indices (Phase 5)
   - Training data design (Phase 6)
   - Classification (Phase 7)
   - Accuracy assessment (Phase 8)
   - Change detection (Phase 9)
   - Radar analysis, if done (Phase 10)
   - A workflow flowchart
4. **Results**
   - Land-cover maps and area table
   - Accuracy tables
   - Change matrix
   - Encroachment rates and hotspots
5. **Discussion**
   - Answer each research question.
   - Compare your results with published studies.
   - Explain the limitations: 30 m mixed pixels, sparse 1990s reference data, Landsat 7 gaps, bare-soil confusion.
   - Discuss what the results mean for managing the site.
6. **Conclusion and recommendations:** for example, annual monitoring and boundary demarcation
7. **References**
8. **Appendix:** confusion matrices, training-point counts, and a link to the code repository

**Tip:** Write the methods section while you work, not at the end. Record every parameter you
change, such as the date window, the number of trees or any smoothing.

---

## Phase 14: Presentation (Week 14)

**Suggested slides, about 10–12 minutes:**
1. Title, with a striking before/after image of the site
2. Why Sakumono matters
3. Objectives and research questions
4. Data and workflow (flowchart)
5. Land-cover maps, one per year
6. Accuracy summary
7. Change: area chart and change matrix highlights
8. Encroachment hotspot map
9. Radar or field evidence (optional)
10. Conclusions and recommendations
11. Limitations and future work

**Tip:** The split-screen map in notebook 01 (1991 vs 2025) makes a strong opening visual.
Take a screenshot or a short screen recording.

---

## Quality checklist before submission

- [ ] Ramsar boundary checked (about 1,364 ha)
- [ ] Every composite checked visually; scene counts recorded
- [ ] At least 30 reference points per class per year
- [ ] Overall accuracy and kappa reported for every year
- [ ] Built-up accuracy discussed specifically
- [ ] Class areas add up to the site area each year
- [ ] Change matrix and encroachment rates reported
- [ ] All maps have a legend, scale bar, north arrow and data source
- [ ] Limitations section written
- [ ] Code and training data committed to the repository

## Key references for methods

- Canada Centre for Remote Sensing. *Fundamentals of Remote Sensing*.
- Congalton, R. G. & Green, K. (2019). *Assessing the Accuracy of Remotely Sensed Data* (3rd ed.). CRC Press.
- Olofsson, P. et al. (2014). Good practices for estimating area and assessing accuracy of land change. *Remote Sensing of Environment*, 148, 42–57.
- Xu, H. (2006). Modification of normalised difference water index (MNDWI). *International Journal of Remote Sensing*, 27(14), 3025–3033.
- Zha, Y., Gao, J. & Ni, S. (2003). Use of normalized difference built-up index in automatically mapping urban areas from TM imagery. *International Journal of Remote Sensing*, 24(3), 583–594.
- Belgiu, M. & Drăguţ, L. (2016). Random forest in remote sensing: A review of applications and future directions. *ISPRS Journal of Photogrammetry and Remote Sensing*, 114, 24–31.
