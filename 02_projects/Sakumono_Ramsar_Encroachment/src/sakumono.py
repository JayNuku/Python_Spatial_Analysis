"""
Helper functions for the Sakumono Ramsar Site encroachment project.

All heavy processing runs on Google Earth Engine (GEE). The notebooks import
these functions so that each notebook stays short and readable.

Textbook links (CCRS "Fundamentals of Remote Sensing"):
    - Preprocessing / cloud masking ........ Section 4.4
    - Spectral indices (transformations) ... Section 4.6
    - Supervised classification ............ Section 4.7
    - Urban change detection ............... Section 5.7
    - Radar backscatter (Sentinel-1) ....... Chapter 3 (3.5 target interaction)
"""

import ee

# ---------------------------------------------------------------------------
# 1. Study area
# ---------------------------------------------------------------------------

# Sakumo Ramsar Site (Ramsar site no. 565, designated 14 Aug 1992, ~1,364 ha).
# The official boundary is in the World Database on Protected Areas, ID 67968.
WDPA_ID = 67968

# Centre from the 2024 Ramsar Information Sheet: 05°38'23"N, 00°02'27"W.
SITE_CENTRE = (-0.0408, 5.6397)  # (lon, lat)

# Fallback box around the lagoon and its catchment, used only if the WDPA
# polygon cannot be found.
FALLBACK_BBOX = [-0.075, 5.605, -0.005, 5.675]  # [xmin, ymin, xmax, ymax]

# Land-cover classes used throughout the project.
CLASSES = {
    1: "Open water",
    2: "Wetland / marsh",
    3: "Vegetation / grass / scrub",
    4: "Built-up",
    5: "Bare soil / sand",
}
CLASS_COLOURS = ["1f78b4", "33a02c", "b2df8a", "e31a1c", "fdbf6f"]


def get_ramsar_boundary():
    """Return the official Sakumo Ramsar Site polygon as an ee.Geometry."""
    wdpa = ee.FeatureCollection("WCMC/WDPA/current/polygons")
    site = wdpa.filter(ee.Filter.eq("WDPAID", WDPA_ID))
    fallback = ee.Geometry.Rectangle(FALLBACK_BBOX)
    return ee.Geometry(
        ee.Algorithms.If(site.size().gt(0), site.geometry(), fallback)
    )


def get_study_area(buffer_m=1000):
    """Ramsar boundary plus an outer buffer, so we can see pressure at the edges."""
    return get_ramsar_boundary().buffer(buffer_m)


# ---------------------------------------------------------------------------
# 2. Landsat (1986 to present, 30 m)
# ---------------------------------------------------------------------------

# Landsat Collection 2 Level-2 band names differ between sensors.
# We rename them to common names so every year is processed the same way.
_L57_BANDS = ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"]
_L89_BANDS = ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]
COMMON_BANDS = ["blue", "green", "red", "nir", "swir1", "swir2"]


def _mask_and_scale_landsat(image):
    """Cloud/shadow mask from QA_PIXEL, then apply the C2 scale factors (4.4)."""
    qa = image.select("QA_PIXEL")
    # Bit 1 dilated cloud, bit 2 cirrus, bit 3 cloud, bit 4 cloud shadow
    mask = (
        qa.bitwiseAnd(1 << 1).eq(0)
        .And(qa.bitwiseAnd(1 << 2).eq(0))
        .And(qa.bitwiseAnd(1 << 3).eq(0))
        .And(qa.bitwiseAnd(1 << 4).eq(0))
    )
    optical = image.select("SR_B.").multiply(0.0000275).add(-0.2)
    return image.addBands(optical, None, True).updateMask(mask)


def dry_season_filter():
    """Keep only November-March images (built lazily, after ee.Initialize)."""
    return ee.Filter.Or(
        ee.Filter.calendarRange(11, 12, "month"),
        ee.Filter.calendarRange(1, 3, "month"),
    )


def _landsat_collection(collection_id, bands, aoi, start, end):
    return (
        ee.ImageCollection(collection_id)
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(dry_season_filter())  # keep only Nov-Mar, even across several years
        .filter(ee.Filter.lt("CLOUD_COVER", 60))
        .map(_mask_and_scale_landsat)
        .select(bands, COMMON_BANDS)
    )


def dry_season_window(year):
    """Ghana's coastal dry season: November of the previous year to March."""
    return f"{year - 1}-11-01", f"{year}-03-31"


def landsat_composite(year, aoi, widen_years=1):
    """
    Median dry-season Landsat composite for a target year.

    Coastal Ghana is cloudy, so the window is widened by `widen_years` on
    each side to collect enough clear pixels. Landsat 5, 7, 8 and 9 are merged
    so that any year from 1986 onwards works.
    """
    start, _ = dry_season_window(year - widen_years)
    _, end = dry_season_window(year + widen_years)

    merged = (
        _landsat_collection("LANDSAT/LT05/C02/T1_L2", _L57_BANDS, aoi, start, end)
        .merge(_landsat_collection("LANDSAT/LE07/C02/T1_L2", _L57_BANDS, aoi, start, end))
        .merge(_landsat_collection("LANDSAT/LC08/C02/T1_L2", _L89_BANDS, aoi, start, end))
        .merge(_landsat_collection("LANDSAT/LC09/C02/T1_L2", _L89_BANDS, aoi, start, end))
    )
    return merged.median().clip(aoi).set("year", year, "n_scenes", merged.size())


def count_landsat_scenes(year, aoi, widen_years=1):
    """How many scenes went into a composite (useful to report in the methods)."""
    return landsat_composite(year, aoi, widen_years).get("n_scenes")


# ---------------------------------------------------------------------------
# 3. Sentinel-2 (2017 to present for surface reflectance, 10 m)
# ---------------------------------------------------------------------------

def sentinel2_composite(year, aoi, cloud_score_threshold=0.6):
    """Median dry-season Sentinel-2 composite, cloud-masked with Cloud Score+."""
    start, end = dry_season_window(year)
    s2 = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(aoi).filterDate(start, end)
    cs = ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED")

    def mask(img):
        return img.updateMask(img.select("cs_cdf").gte(cloud_score_threshold))

    composite = (
        s2.linkCollection(cs, ["cs_cdf"])
        .map(mask)
        .select(["B2", "B3", "B4", "B8", "B11", "B12"], COMMON_BANDS)
        .median()
        .divide(10000)
    )
    return composite.clip(aoi).set("year", year)


# ---------------------------------------------------------------------------
# 4. Sentinel-1 radar (2015 to present, ~10 m), sees through cloud
# ---------------------------------------------------------------------------

def sentinel1_composite(year, aoi):
    """
    Median VV/VH backscatter (dB) for a year.

    Calm water is dark (specular reflection). Buildings are bright because
    walls and the ground form corner reflectors (double bounce; textbook 3.5).
    """
    s1 = (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterBounds(aoi)
        .filterDate(f"{year}-01-01", f"{year}-12-31")
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
        .select(["VV", "VH"])
    )
    composite = s1.median()
    ratio = composite.select("VV").subtract(composite.select("VH")).rename("VV_minus_VH")
    return composite.addBands(ratio).clip(aoi)


# ---------------------------------------------------------------------------
# 5. Spectral indices (textbook 4.6 Transformations)
# ---------------------------------------------------------------------------

def add_indices(image):
    """
    NDVI  - vegetation (healthy plants reflect strongly in NIR)
    MNDWI - open water (water absorbs SWIR)
    NDBI  - built-up (roofs/concrete reflect more SWIR than NIR)
    """
    ndvi = image.normalizedDifference(["nir", "red"]).rename("NDVI")
    mndwi = image.normalizedDifference(["green", "swir1"]).rename("MNDWI")
    ndbi = image.normalizedDifference(["swir1", "nir"]).rename("NDBI")
    return image.addBands([ndvi, mndwi, ndbi])


def rule_based_first_look(image):
    """
    A quick threshold map from the indices, before you have training data.

    This is only a first look to understand the site. The thresholds are
    rough starting values; the real results come from the supervised
    classification in notebook 02.
    """
    img = add_indices(image)
    ndvi, mndwi, ndbi = img.select("NDVI"), img.select("MNDWI"), img.select("NDBI")
    classes = (
        ee.Image(5)  # default: bare soil / sand
        .where(ndvi.gt(0.2), 3)                         # vegetation
        .where(ndvi.gt(0.2).And(mndwi.gt(-0.2)), 2)     # wet vegetation (marsh)
        .where(ndbi.gt(0.0).And(ndvi.lt(0.2)), 4)       # built-up
        .where(mndwi.gt(0.1), 1)                        # open water
    )
    return classes.rename("class").updateMask(image.select("red").mask())


# ---------------------------------------------------------------------------
# 6. Supervised classification (textbook 4.7)
# ---------------------------------------------------------------------------

FEATURE_BANDS = COMMON_BANDS + ["NDVI", "MNDWI", "NDBI"]


def load_training_points(geojson_path):
    """
    Load training points from a GeoJSON file with an integer `class` property
    (1-5, see CLASSES). Draw these in geemap or QGIS over Google Earth imagery.
    """
    import json

    with open(geojson_path) as f:
        data = json.load(f)
    return ee.FeatureCollection(data)


def train_and_classify(image, training_points, scale=30, n_trees=200, seed=42):
    """
    Random Forest classification with a 70/30 train/test split.

    Returns (classified_image, accuracy_dict) where accuracy_dict holds the
    confusion matrix, overall accuracy and kappa for the test points.
    """
    img = add_indices(image).select(FEATURE_BANDS)
    samples = img.sampleRegions(
        collection=training_points, properties=["class"], scale=scale, geometries=False
    ).randomColumn("rand", seed)

    train = samples.filter(ee.Filter.lt("rand", 0.7))
    test = samples.filter(ee.Filter.gte("rand", 0.7))

    classifier = ee.Classifier.smileRandomForest(numberOfTrees=n_trees, seed=seed).train(
        features=train, classProperty="class", inputProperties=FEATURE_BANDS
    )
    classified = img.classify(classifier).rename("class")

    matrix = test.classify(classifier).errorMatrix("class", "classification")
    accuracy = {
        "confusion_matrix": matrix.array(),
        "overall_accuracy": matrix.accuracy(),
        "kappa": matrix.kappa(),
        "producers_accuracy": matrix.producersAccuracy(),
        "users_accuracy": matrix.consumersAccuracy(),
        "n_train": train.size(),
        "n_test": test.size(),
    }
    return classified, accuracy


# ---------------------------------------------------------------------------
# 7. Area statistics and change detection (textbook 5.7)
# ---------------------------------------------------------------------------

def class_areas_ha(classified, region, scale=30):
    """Area of each class in hectares, as a plain Python dict {class: ha}."""
    area = ee.Image.pixelArea().divide(10000).addBands(classified.rename("class"))
    stats = area.reduceRegion(
        reducer=ee.Reducer.sum().group(groupField=1, groupName="class"),
        geometry=region,
        scale=scale,
        maxPixels=1e10,
    )
    groups = stats.getInfo()["groups"]
    return {int(g["class"]): round(g["sum"], 2) for g in groups}


def change_image(before, after):
    """
    Encode 'from-to' change as a two-digit code: from*10 + to.
    Example: 24 means Wetland (2) became Built-up (4).
    """
    return before.multiply(10).add(after).rename("change")


def encroachment_mask(before, after):
    """Pixels that were natural (water, wetland, vegetation) and became built-up."""
    natural_before = before.lte(3)
    built_after = after.eq(4)
    return natural_before.And(built_after).selfMask().rename("encroachment")


def change_matrix_ha(before, after, region, scale=30):
    """From-to change matrix in hectares as a pandas DataFrame."""
    import pandas as pd

    codes = class_areas_ha(change_image(before, after), region, scale)
    names = list(CLASSES.values())
    df = pd.DataFrame(0.0, index=names, columns=names)
    for code, ha in codes.items():
        frm, to = divmod(code, 10)
        if frm in CLASSES and to in CLASSES:
            df.loc[CLASSES[frm], CLASSES[to]] = ha
    df.index.name = "From \\ To"
    return df


# ---------------------------------------------------------------------------
# 8. Visualisation presets for geemap
# ---------------------------------------------------------------------------

VIS_TRUE_COLOUR = {"bands": ["red", "green", "blue"], "min": 0.0, "max": 0.25}
VIS_FALSE_COLOUR = {"bands": ["nir", "red", "green"], "min": 0.0, "max": 0.4}
VIS_CLASSES = {"min": 1, "max": 5, "palette": CLASS_COLOURS}
VIS_NDVI = {"min": -0.2, "max": 0.8, "palette": ["8c510a", "f6e8c3", "1a9850"]}
VIS_MNDWI = {"min": -0.6, "max": 0.6, "palette": ["f7f7f7", "2166ac"]}
VIS_NDBI = {"min": -0.4, "max": 0.3, "palette": ["f7f7f7", "b2182b"]}
VIS_S1_VV = {"bands": ["VV"], "min": -25, "max": 0}
