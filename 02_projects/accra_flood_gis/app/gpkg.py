"""Open the GeoPackage with the spatial SQL functions the app, triggers and R-trees need.

A GeoPackage is a SQLite file, so there is nothing to install and QGIS can open
the same database. SQLite has no spatial functions of its own; these are backed by Shapely.
"""
import math
import sqlite3
import struct
from functools import lru_cache

import shapely
from shapely import wkb
from shapely.affinity import scale

ENVELOPE_BYTES = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
M_PER_DEG = 111_195.08               # mean earth radius 6,371,008.8 m


@lru_cache(maxsize=4096)
def decode(blob):
    """GeoPackage geometry blob to Shapely geometry."""
    if blob is None:
        return None
    if blob[:2] != b"GP":
        raise ValueError("not a GeoPackage geometry")
    return wkb.loads(blob[8 + ENVELOPE_BYTES[(blob[3] >> 1) & 7]:])


def encode(geom, srid=4326):
    """Shapely geometry to GeoPackage blob (little endian, no envelope)."""
    return b"GP\x00" + bytes([0x11 if geom.is_empty else 0x01]) + struct.pack("<i", srid) + wkb.dumps(geom, byte_order=1)


def metric(geom, lat):
    """Local equirectangular metres around a latitude; under 0.1% error across Greater Accra."""
    return scale(geom, M_PER_DEG * math.cos(math.radians(lat)), M_PER_DEG, origin=(0, 0))


def null_safe(fn):
    def wrapped(*args):
        geoms = [decode(a) if isinstance(a, bytes) else a for a in args]
        return None if any(g is None for g in geoms) else fn(*geoms)
    return wrapped


def distance_m(a, b):
    lat = a.centroid.y
    return metric(a, lat).distance(metric(b, lat))


FUNCTIONS = {
    "ST_X": (1, lambda g: g.x), "ST_Y": (1, lambda g: g.y),
    "ST_MinX": (1, lambda g: g.bounds[0]), "ST_MinY": (1, lambda g: g.bounds[1]),
    "ST_MaxX": (1, lambda g: g.bounds[2]), "ST_MaxY": (1, lambda g: g.bounds[3]),
    "ST_IsEmpty": (1, lambda g: int(g.is_empty)), "ST_IsValid": (1, lambda g: int(g.is_valid)),
    "ST_GeometryType": (1, lambda g: g.geom_type), "ST_AsText": (1, lambda g: shapely.to_wkt(g, rounding_precision=5)),
    "ST_Within": (2, lambda a, b: int(a.within(b))),
    "ST_Area_km2": (1, lambda g: metric(g, g.centroid.y).area / 1e6),
    "ST_Length_km": (1, lambda g: metric(g, g.centroid.y).length / 1e3),
    "ST_Distance_m": (2, distance_m),
}


def connect(path, readonly=False):
    uri = f"{path.resolve().as_uri()}?mode={'ro' if readonly else 'rw'}"
    db = sqlite3.connect(uri, uri=True, timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    for name, (arity, fn) in FUNCTIONS.items():
        db.create_function(name, arity, null_safe(fn), deterministic=True)
    db.create_function("ST_MakePoint", 2, lambda x, y: None if x is None or y is None
                       else encode(shapely.Point(x, y)), deterministic=True)
    db.execute("PRAGMA foreign_keys = ON")
    return db
