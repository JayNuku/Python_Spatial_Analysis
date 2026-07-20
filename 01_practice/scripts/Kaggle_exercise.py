"""
Plot NYC parks on top of Neighborhood Tabulation Area boundaries.

This file is written like a mini GeoPandas lesson. Run it from this folder:

    python3 Kaggle_exercise.py

The map will be saved to outputs/nyc_parks_on_nta_boundaries.png.
"""

from pathlib import Path
import os

os.environ.setdefault("MPLCONFIGDIR", str(Path(".matplotlib_cache").resolve()))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
VECTOR_DIR = WORKSPACE_ROOT / "03_data_library" / "vector"
OUTPUT_DIR = WORKSPACE_ROOT / "05_archived" / "old_outputs" / "kaggle_exercise"

BOUNDARIES_FILE = VECTOR_DIR / "Neighborhood_Tabulation_Areas.geojson"
PARKS_FILE = VECTOR_DIR / "Parks_Properties.geojson"
OUTPUT_FILE = OUTPUT_DIR / "nyc_parks_on_nta_boundaries.png"


def load_layers():
    """Read the two GeoJSON files into GeoDataFrames."""
    neighborhoods = gpd.read_file(BOUNDARIES_FILE)
    parks = gpd.read_file(PARKS_FILE)
    parks["acres"] = pd.to_numeric(parks["acres"], errors="coerce")

    print("Neighborhoods")
    print("-------------")
    print(neighborhoods[["boroname", "ntaname", "geometry"]].head())
    print("Rows:", len(neighborhoods))
    print("CRS:", neighborhoods.crs)
    print()

    print("Parks")
    print("-----")
    print(parks[["name311", "borough", "acres", "geometry"]].head())
    print("Rows:", len(parks))
    print("CRS:", parks.crs)
    print()

    return neighborhoods, parks


def prepare_layers(neighborhoods, parks):
    """
    Keep both layers in the same Coordinate Reference System.

    GeoPandas can only overlay layers correctly when their CRS matches.
    EPSG:2263 is a projected CRS commonly used for NYC mapping and measurement.
    """
    nyc_crs = "EPSG:2263"
    neighborhoods = neighborhoods.to_crs(nyc_crs)
    parks = parks.to_crs(nyc_crs)

    return neighborhoods, parks


def plot_parks_on_boundaries(neighborhoods, parks):
    """Draw NTA boundaries first, then parks on top using the same axes."""
    OUTPUT_FILE.parent.mkdir(exist_ok=True)

    fig, ax = plt.subplots(figsize=(12, 12))

    neighborhoods.boundary.plot(
        ax=ax,
        color="#555555",
        linewidth=0.35,
        alpha=0.8,
    )

    parks.plot(
        ax=ax,
        color="#2ca25f",
        edgecolor="#0b5d1e",
        linewidth=0.15,
        alpha=0.75,
    )

    ax.set_title("NYC Parks Over Neighborhood Tabulation Area Boundaries", fontsize=14)
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(OUTPUT_FILE, dpi=200)
    plt.close(fig)

    print(f"Saved map to: {OUTPUT_FILE}")


def count_parks_by_neighborhood(neighborhoods, parks):
    """
    Bonus GeoPandas skill: spatial join.

    This asks: which NTA polygon does each park intersect?
    """
    joined = gpd.sjoin(
        parks[["name311", "acres", "geometry"]],
        neighborhoods[["ntaname", "boroname", "geometry"]],
        how="inner",
        predicate="intersects",
    )

    summary = (
        joined.groupby(["boroname", "ntaname"])
        .agg(number_of_parks=("name311", "count"), total_park_acres=("acres", "sum"))
        .sort_values("number_of_parks", ascending=False)
        .head(10)
    )

    print()
    print("Top 10 neighborhoods by number of intersecting park polygons")
    print("------------------------------------------------------------")
    print(summary)


def main():
    neighborhoods, parks = load_layers()
    neighborhoods, parks = prepare_layers(neighborhoods, parks)
    plot_parks_on_boundaries(neighborhoods, parks)
    count_parks_by_neighborhood(neighborhoods, parks)


if __name__ == "__main__":
    main()
