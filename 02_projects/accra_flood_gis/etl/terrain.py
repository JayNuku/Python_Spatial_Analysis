"""Terrain factors on a 30 m UTM grid: elevation, slope, distance to drainage and HAND.

This is the accra_flood_risk_mapping_project notebook workflow (fill, D8,
accumulation, 5,000-cell stream threshold) with one factor added: HAND, the
height of each cell above the drainage cell it flows into.
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyflwdir
import rasterio
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds
from scipy import ndimage

CRS = "EPSG:32630"
PIXEL = 30
STREAM_CELLS = 5000          # upstream cells that make a stream, about 4.5 km2
NODATA = -9999.0
# Wider than the region so rivers such as the Densu arrive with their catchments.
DOMAIN = (-0.75, 5.42, 0.75, 6.35)


def run(raw: Path, work: Path):
    """Return (factor arrays, affine transform, stream mask, accumulation), cached in work/."""
    cache = work / "terrain.npz"
    west, south, east, north = transform_bounds("EPSG:4326", CRS, *DOMAIN)
    transform = from_origin(west, north, PIXEL, PIXEL)
    shape = (int((north - south) / PIXEL), int((east - west) / PIXEL))

    if cache.exists():
        saved = np.load(cache)
        layers = {k: saved[k] for k in ("elevation", "slope", "stream_dist", "hand")}
        return layers, transform, saved["streams"], saved["accumulation"]

    tiles = [rasterio.open(p) for p in sorted(raw.glob("N0*.tif"))]
    mosaic, mosaic_transform = merge(tiles)
    dem = np.full(shape, NODATA, "float32")
    reproject(mosaic[0], dem, src_transform=mosaic_transform, src_crs="EPSG:4326",
              dst_transform=transform, dst_crs=CRS, dst_nodata=NODATA, resampling=Resampling.bilinear)

    # Sea: cells at or below 0 m that connect to the southern edge. Rivers drain into it.
    labels, _ = ndimage.label((dem <= 0))
    sea_ids = np.setdiff1d(np.unique(labels[-20:]), [0])
    sea = np.isin(labels, sea_ids)
    dem[sea] = NODATA

    flow = pyflwdir.from_dem(dem, nodata=NODATA, transform=transform, latlon=False, outlets="edge")
    accumulation = flow.upstream_area(unit="cell")
    streams = accumulation >= STREAM_CELLS
    hand = flow.hand(drain=streams, elevtn=dem)
    rise_y, rise_x = np.gradient(np.where(dem == NODATA, np.nan, dem), PIXEL)
    slope = np.degrees(np.arctan(np.hypot(rise_x, rise_y)))
    distance = ndimage.distance_transform_edt(~streams) * PIXEL

    land = dem != NODATA
    layers = {
        "elevation": np.where(land, dem, np.nan),
        "slope": slope,
        "stream_dist": np.where(land, distance, np.nan),
        # Cells that reach the sea without crossing a mapped stream have no HAND;
        # their height above the sea is the equivalent quantity.
        "hand": np.where(land, np.where(hand < 0, np.maximum(dem, 0), hand), np.nan),
    }
    layers = {k: v.astype("float32") for k, v in layers.items()}
    work.mkdir(exist_ok=True)
    lines = flow.streams(mask=streams, strord=flow.stream_order(mask=streams))
    gpd.GeoDataFrame.from_features(lines, crs=CRS).to_parquet(work / "streams.parquet")
    np.savez(cache, streams=streams, accumulation=accumulation, **layers)
    return layers, transform, streams, accumulation
