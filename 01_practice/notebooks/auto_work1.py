import os
import glob
import geopandas as gpd
input_folder = '/Users/jonathannuku/Documents/Jonathan Work Tree/🧠 Learning & Coding/💻 Python Projects/Python_Spatial_Analysis/02_projects/Flood_Project/Data/Admin'
search_path = os.path.join(input_folder, "*.shp")
file_list = glob.glob(search_path)

print(f'Found {len(file_list)} files to process')

for file_path in file_list:
    file_name = os.path.basename(file_path)
    # 1. Read the spatial data into a GeoDataFrame
    gdf = gpd.read_file(file_path)
    # 2. Ensure the CRS is projected 
    # If your data is in degress, reproject it to meters first
    if gdf.crs != "EPSG:32630":
        gdf = gdf.to_crs("EPSG:32630")

    gdf['area_sq_meters'] = gdf.geometry.area
    total_area = gdf['area_sq_meters'].sum()
    print(f'File: {file_name} | Total Area: {total_area:,.2f} sq meters')