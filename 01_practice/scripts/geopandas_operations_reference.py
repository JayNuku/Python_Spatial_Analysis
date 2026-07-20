"""
GeoPandas Common Operations & Visualizations - Reference Script

This script provides quick-access examples for common geospatial operations
and visualizations. Run individual sections as needed.
"""

import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import folium
import contextily as ctx
from shapely.geometry import Point, box
from shapely.ops import unary_union
import numpy as np
import warnings
warnings.filterwarnings('ignore')


# ============================================================================
# 1. LOADING & EXPLORING DATA
# ============================================================================

def load_spatial_data(filepath):
    """Load GeoPackage or GeoJSON"""
    gdf = gpd.read_file(filepath)
    print(f"Loaded: {gdf.shape[0]} features, {gdf.shape[1]} attributes")
    print(f"CRS: {gdf.crs}")
    print(f"Geometry types: {gdf.geometry.type.unique()}")
    return gdf

def explore_gdf(gdf, name="GeoDataFrame"):
    """Quick exploration of a GeoDataFrame"""
    print(f"\n=== {name} ===")
    print(f"Shape: {gdf.shape}")
    print(f"Columns: {gdf.columns.tolist()}")
    print(f"CRS: {gdf.crs}")
    print(f"Bounds: {gdf.total_bounds}")
    print(f"Geometry types: {gdf.geometry.type.unique()}")
    if 'area' not in gdf.columns:
        print(f"Total area: {gdf.geometry.area.sum():.2f}")
    print(f"\nFirst 3 rows:")
    print(gdf.head(3))


# ============================================================================
# 2. COORDINATE REFERENCE SYSTEM (CRS) MANAGEMENT
# ============================================================================

def align_crs(gdf1, gdf2):
    """Reproject GeoDataFrame to match another"""
    if gdf1.crs != gdf2.crs:
        print(f"Reprojecting {gdf1.crs} → {gdf2.crs}")
        return gdf1.to_crs(gdf2.crs)
    return gdf1

def to_wgs84(gdf):
    """Reproject to WGS84 (EPSG:4326) - standard for web mapping"""
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        return gdf.to_crs(epsg=4326)
    return gdf

def to_web_mercator(gdf):
    """Reproject to Web Mercator (EPSG:3857) - required for contextily"""
    if gdf.crs and gdf.crs.to_epsg() != 3857:
        return gdf.to_crs(epsg=3857)
    return gdf


# ============================================================================
# 3. BUFFER - Create zones around features
# ============================================================================

def buffer_example(gdf, distance=100):
    """Create buffer around all geometries"""
    buffered = gdf.copy()
    buffered['geometry'] = buffered.geometry.buffer(distance)
    return buffered

def buffer_by_attribute(gdf, distance_col):
    """Buffer with variable distance per feature"""
    gdf['buffer_geom'] = gdf.apply(
        lambda row: row.geometry.buffer(row[distance_col]),
        axis=1
    )
    return gdf


# ============================================================================
# 4. INTERSECTION - Find overlapping features
# ============================================================================

def find_intersections(gdf, geometry):
    """Find all features intersecting with a geometry"""
    return gdf[gdf.intersects(geometry)]

def get_intersection_geometry(gdf1, gdf2):
    """Get intersection geometries between two GeoDataFrames"""
    intersections = []
    for idx, row in gdf1.iterrows():
        for idx2, row2 in gdf2.iterrows():
            inter = row.geometry.intersection(row2.geometry)
            if not inter.is_empty:
                intersections.append(inter)
    return intersections


# ============================================================================
# 5. SPATIAL JOIN - Join attributes based on spatial relationships
# ============================================================================

def spatial_join_within(gdf_points, gdf_polygons):
    """Find points within polygons"""
    return gpd.sjoin(gdf_points, gdf_polygons, how='inner', predicate='within')

def spatial_join_intersects(gdf1, gdf2):
    """Find features that intersect"""
    return gpd.sjoin(gdf1, gdf2, how='inner', predicate='intersects')

def spatial_join_nearest(gdf_points, gdf_targets, k=1):
    """Find nearest feature(s) for each point"""
    return gpd.sjoin_nearest(gdf_points, gdf_targets, how='left', k=k)

def count_features_per_polygon(gdf_points, gdf_polygons):
    """Count points in each polygon"""
    joined = gpd.sjoin(gdf_points, gdf_polygons, how='inner')
    counts = joined.groupby(joined.index_right).size()
    result = gdf_polygons.copy()
    result['count'] = counts
    return result


# ============================================================================
# 6. CLIP - Extract features within boundary
# ============================================================================

def clip_to_mask(gdf, mask_gdf):
    """Clip GeoDataFrame to polygon mask"""
    if len(mask_gdf) == 0:
        return gdf
    return gpd.clip(gdf, mask_gdf)

def clip_to_bbox(gdf, minx, miny, maxx, maxy):
    """Clip to bounding box"""
    mask = box(minx, miny, maxx, maxy)
    mask_gdf = gpd.GeoDataFrame(geometry=[mask], crs=gdf.crs)
    return gpd.clip(gdf, mask_gdf)


# ============================================================================
# 7. DISSOLVE - Aggregate geometries by attribute
# ============================================================================

def dissolve_by_attribute(gdf, by_column, agg_dict=None):
    """Merge geometries grouped by column value"""
    return gdf.dissolve(by=by_column, aggfunc=agg_dict or 'first')

def dissolve_all(gdf):
    """Merge all geometries into one"""
    single_geom = unary_union(gdf.geometry)
    return gpd.GeoDataFrame(
        geometry=[single_geom],
        crs=gdf.crs
    )

def dissolve_with_aggregation(gdf, by_column):
    """Dissolve and aggregate numeric columns"""
    return gdf.dissolve(
        by=by_column,
        aggfunc={
            col: 'sum' if gdf[col].dtype in ['int64', 'float64'] else 'first'
            for col in gdf.columns if col != 'geometry'
        }
    )


# ============================================================================
# 8. DISTANCE & NEAREST NEIGHBOR
# ============================================================================

def distance_to_point(gdf, point):
    """Calculate distance from all features to a point"""
    return gdf.geometry.distance(point)

def distance_matrix(gdf1, gdf2):
    """Calculate distance matrix between two GeoDataFrames"""
    from scipy.spatial.distance import cdist
    coords1 = np.array([[g.x, g.y] for g in gdf1.geometry])
    coords2 = np.array([[g.x, g.y] for g in gdf2.geometry])
    return cdist(coords1, coords2)

def find_nearest(gdf_points, gdf_targets):
    """Find nearest target for each point"""
    return gpd.sjoin_nearest(gdf_points, gdf_targets, how='left')

def points_within_distance(gdf, geometry, distance):
    """Find all points within distance of a geometry"""
    buffer = geometry.buffer(distance)
    return gdf[gdf.intersects(buffer)]


# ============================================================================
# 9. ATTRIBUTE OPERATIONS
# ============================================================================

def add_area_column(gdf):
    """Add area calculation as new column"""
    gdf['area'] = gdf.geometry.area
    return gdf

def add_length_column(gdf):
    """Add length calculation (for line features)"""
    gdf['length'] = gdf.geometry.length
    return gdf

def add_centroid_column(gdf):
    """Add centroid coordinates as columns"""
    gdf['centroid_x'] = gdf.geometry.centroid.x
    gdf['centroid_y'] = gdf.geometry.centroid.y
    return gdf

def add_bounds_columns(gdf):
    """Add bounding box coordinates"""
    bounds = gdf.geometry.bounds
    gdf['minx'] = bounds['minx']
    gdf['miny'] = bounds['miny']
    gdf['maxx'] = bounds['maxx']
    gdf['maxy'] = bounds['maxy']
    return gdf


# ============================================================================
# 10. VISUALIZATION - STATIC MAPS (Matplotlib)
# ============================================================================

def simple_map(gdf, title="Map", figsize=(12, 10)):
    """Basic map"""
    fig, ax = plt.subplots(figsize=figsize)
    gdf.plot(ax=ax, alpha=0.6, edgecolor='k')
    ax.set_title(title, fontweight='bold')
    plt.tight_layout()
    return fig, ax

def choropleth_map(gdf, column, title="Choropleth Map", cmap='viridis'):
    """Colored map by attribute value"""
    fig, ax = plt.subplots(figsize=(12, 10))
    gdf.plot(
        ax=ax,
        column=column,
        cmap=cmap,
        edgecolor='black',
        alpha=0.8,
        legend=True,
        legend_kwds={'label': column, 'orientation': 'vertical'}
    )
    ax.set_title(title, fontweight='bold')
    plt.tight_layout()
    return fig, ax

def multi_layer_map(layers_dict, title="Multi-Layer Map"):
    """Map with multiple layers"""
    fig, ax = plt.subplots(figsize=(14, 12))
    
    for name, (gdf, style) in layers_dict.items():
        gdf.plot(ax=ax, label=name, **style)
    
    ax.legend(loc='upper right')
    ax.set_title(title, fontweight='bold')
    plt.tight_layout()
    return fig, ax

def map_with_basemap(gdf, title="Map with Basemap"):
    """Static map with OpenStreetMap basemap"""
    gdf_web = to_web_mercator(gdf)
    
    fig, ax = plt.subplots(figsize=(14, 12))
    ctx.add_basemap(
        ax,
        crs=gdf_web.crs,
        source=ctx.providers.OpenStreetMap.Mapnik,
        zoom=13,
        alpha=0.5
    )
    gdf_web.plot(ax=ax, color='red', alpha=0.6, edgecolor='darkred')
    ax.set_title(title, fontweight='bold')
    plt.tight_layout()
    return fig, ax


# ============================================================================
# 11. VISUALIZATION - INTERACTIVE MAPS (Folium)
# ============================================================================

def create_folium_map(gdf, zoom_start=12, tiles='OpenStreetMap'):
    """Create basic Folium map"""
    gdf_wgs84 = to_wgs84(gdf)
    bounds = gdf_wgs84.total_bounds
    center_lat = (bounds[1] + bounds[3]) / 2
    center_lon = (bounds[0] + bounds[2]) / 2
    
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom_start,
        tiles=tiles
    )
    
    # Add GeoJSON
    folium.GeoJson(
        gdf_wgs84.to_json(),
        style_function=lambda x: {
            'fillColor': 'blue',
            'color': 'black',
            'weight': 0.5,
            'fillOpacity': 0.5
        }
    ).add_to(m)
    
    return m

def add_point_markers(m, gdf, popup_field=None, color='red'):
    """Add point markers to Folium map"""
    gdf_wgs84 = to_wgs84(gdf)
    
    for idx, row in gdf_wgs84.iterrows():
        lat, lon = row.geometry.y, row.geometry.x
        popup_text = str(row[popup_field]) if popup_field else f"Point {idx}"
        
        folium.CircleMarker(
            location=[lat, lon],
            radius=8,
            popup=popup_text,
            color=color,
            fill=True,
            fillColor=color,
            fillOpacity=0.7
        ).add_to(m)
    
    return m

def add_polygon_layer(m, gdf, name="Polygons", color='blue', fill_opacity=0.3):
    """Add polygon layer to Folium map"""
    gdf_wgs84 = to_wgs84(gdf)
    
    folium.GeoJson(
        gdf_wgs84.to_json(),
        style_function=lambda x: {
            'fillColor': color,
            'color': 'black',
            'weight': 1,
            'fillOpacity': fill_opacity
        },
        name=name
    ).add_to(m)
    
    folium.LayerControl().add_to(m)
    return m


# ============================================================================
# 12. ANALYSIS WORKFLOWS
# ============================================================================

def transit_accessibility(buildings, transit_stations, buffer_distance=500):
    """
    Find buildings within distance of transit stations.
    Returns: buildings near transit, visualization
    """
    # Ensure same CRS
    if buildings.crs != transit_stations.crs:
        transit_stations = transit_stations.to_crs(buildings.crs)
    
    # Buffer stations
    station_buffers = transit_stations.copy()
    station_buffers['geometry'] = station_buffers.geometry.buffer(buffer_distance)
    
    # Find buildings within buffers
    buildings_near_transit = gpd.sjoin(
        buildings,
        station_buffers,
        how='inner',
        predicate='within'
    )
    
    print(f"Total buildings: {len(buildings)}")
    print(f"Buildings near transit: {len(buildings_near_transit)}")
    print(f"Coverage: {len(buildings_near_transit)/len(buildings)*100:.1f}%")
    
    # Visualize
    fig, ax = plt.subplots(figsize=(12, 10))
    buildings.plot(ax=ax, color='lightgray', edgecolor='k', alpha=0.3)
    buildings_near_transit.plot(ax=ax, color='green', edgecolor='darkgreen', alpha=0.7)
    station_buffers.plot(ax=ax, color='none', edgecolor='red', linewidth=2, alpha=0.8)
    transit_stations.plot(ax=ax, color='red', markersize=100, marker='*')
    ax.set_title('Transit Accessibility Analysis', fontweight='bold')
    plt.tight_layout()
    
    return buildings_near_transit, fig, ax

def density_analysis(features, zones, name="Feature"):
    """
    Calculate density of features within zones.
    Returns: zones GeoDataFrame with density column
    """
    # Ensure same CRS
    if features.crs != zones.crs:
        features = features.to_crs(zones.crs)
    
    # Spatial join
    joined = gpd.sjoin(features, zones, how='inner')
    
    # Count per zone
    counts = joined.groupby('index_right').size()
    
    # Add to zones
    result = zones.copy()
    result[f'{name}_count'] = counts
    result[f'{name}_count'] = result[f'{name}_count'].fillna(0)
    
    # Calculate density
    result['area_km2'] = result.geometry.area / 1e6
    result[f'{name}_density_per_km2'] = result[f'{name}_count'] / result['area_km2']
    
    # Visualize
    fig, ax = plt.subplots(figsize=(14, 12))
    result.plot(
        ax=ax,
        column=f'{name}_density_per_km2',
        cmap='RdYlGn_r',
        edgecolor='black',
        alpha=0.7,
        legend=True,
        legend_kwds={'label': f'{name} Density (per km²)', 'orientation': 'vertical'}
    )
    ax.set_title(f'{name} Density Analysis', fontsize=14, fontweight='bold')
    plt.tight_layout()
    
    return result, fig, ax

def find_isolated_features(gdf, min_distance=1000, neighbors=5):
    """Find features with few neighbors within distance"""
    from scipy.spatial.distance import cdist
    
    coords = np.array([[g.x, g.y] for g in gdf.geometry])
    distances = cdist(coords, coords)
    
    # Count neighbors within distance
    neighbor_counts = (distances < min_distance).sum(axis=1) - 1  # Exclude self
    
    gdf['neighbor_count'] = neighbor_counts
    isolated = gdf[gdf['neighbor_count'] < neighbors]
    
    return isolated


# ============================================================================
# 13. DATA QUALITY CHECKS
# ============================================================================

def check_validity(gdf):
    """Check geometric validity"""
    invalid = gdf[~gdf.geometry.is_valid]
    if len(invalid) > 0:
        print(f"⚠️  {len(invalid)} invalid geometries found")
        return invalid
    else:
        print("✓ All geometries are valid")
    return None

def fix_invalid_geometries(gdf):
    """Attempt to fix invalid geometries"""
    gdf['geometry'] = gdf.geometry.buffer(0)
    return gdf

def remove_duplicates(gdf):
    """Remove duplicate geometries"""
    gdf_dedup = gdf[~gdf.geometry.duplicated(keep='first')]
    if len(gdf_dedup) < len(gdf):
        print(f"Removed {len(gdf) - len(gdf_dedup)} duplicate geometries")
    return gdf_dedup


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

if __name__ == "__main__":
    print("GeoPandas Operations Reference Script")
    print("=" * 50)
    print("\nImport this module and call functions as needed:")
    print("\nExample:")
    print("  gdf = gpd.read_file('data.gpkg')")
    print("  explore_gdf(gdf)")
    print("  gdf_buffered = buffer_example(gdf, distance=100)")
    print("  fig, ax = simple_map(gdf_buffered, title='Buffered Features')")
    print("\nSee function docstrings for more details.")
