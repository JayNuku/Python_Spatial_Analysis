"""Download the open source data for Greater Accra into raw/ (about 180 MB).

Usage:  python etl/fetch.py
Files already present are kept, so delete raw/ to force a refresh.
"""
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import pyarrow.parquet as pq
import rasterio
from rasterio.windows import from_bounds

RAW = Path(__file__).resolve().parent.parent / "raw"
WEST, SOUTH, EAST, NORTH = -0.56, 5.45, 0.72, 6.13

# Overture keeps only recent releases online; if this one has expired, use a
# newer one from https://docs.overturemaps.org/release/latest/
OVERTURE = "2026-12-16.0"
OVERTURE_LAYERS = {
    "place": ("places", "id,names,basic_category,confidence,operating_status,geometry"),
    "division": ("divisions", "id,names,subtype,class,geometry"),
    "water": ("base", "id,names,subtype,class,geometry"),
    "infrastructure": ("base", "id,names,subtype,class,geometry"),
    "segment": ("transportation", "id,names,subtype,class,geometry"),
}
BOUNDARIES = "https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/GHA"
DEM = "https://copernicus-dem-30m.s3.amazonaws.com"
POPULATION = ("/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/"
              "hrsl-cogs/hrsl_general/hrsl_general-latest.vrt")


def fetch_url(url, target):
    if not target.exists():
        print("fetch", target.name)
        part = target.with_suffix(".part")
        urlretrieve(url, part)
        part.rename(target)


def fetch_overture(kind, theme, columns):
    target = RAW / f"{kind}.parquet"
    if target.exists():
        return
    print("fetch", target.name)
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
    data = ds.dataset(
        f"overturemaps-us-west-2/release/{OVERTURE}/theme={theme}/type={kind}", filesystem=s3)
    box = ((pc.field("bbox", "xmin") < EAST) & (pc.field("bbox", "xmax") > WEST)
           & (pc.field("bbox", "ymin") < NORTH) & (pc.field("bbox", "ymax") > SOUTH))
    pq.write_table(data.to_table(columns=columns.split(","), filter=box), target)


def fetch_population():
    target = RAW / "pop.tif"
    if target.exists():
        return
    print("fetch", target.name)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(POPULATION) as src:
        window = from_bounds(WEST, SOUTH, EAST, NORTH, src.transform).round_offsets().round_lengths()
        data = src.read(1, window=window).astype("float32")
        profile = dict(driver="GTiff", height=data.shape[0], width=data.shape[1], count=1,
                       dtype="float32", crs="EPSG:4326", nodata=np.nan, compress="deflate",
                       transform=src.window_transform(window))
    with rasterio.open(target, "w", **profile) as dst:
        dst.write(data, 1)


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    for level in ("ADM1", "ADM2"):
        fetch_url(f"{BOUNDARIES}/{level}/geoBoundaries-GHA-{level}.geojson", RAW / f"{level.lower()}.geojson")
    for tile in ("N05_00_W001_00", "N05_00_E000_00", "N06_00_W001_00", "N06_00_E000_00"):
        name = f"Copernicus_DSM_COG_10_{tile}_DEM"
        fetch_url(f"{DEM}/{name}/{name}.tif", RAW / f"{tile}.tif")
    fetch_population()
    for kind, (theme, columns) in OVERTURE_LAYERS.items():
        fetch_overture(kind, theme, columns)
    print("raw data ready in", RAW)
