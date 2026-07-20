import os
import glob
import geopandas as gpd
# Ensure the output directory exists

os.makedirs('data_output', exist_ok=True)
# Define the input folder path
input_folder = '/Users/jonathannuku/Documents/Jonathan Work Tree/🧠 Learning & Coding/💻 Python Projects/Python_Spatial_Analysis/03_data_library/Accra_files/Volta_Project'
# Search for all files in the folder
search_path = os.path.join(input_folder, "*.shp")
file_list = glob.glob(search_path)

print(f'Found {len(file_list)} files to process.')

for file_path in file_list:
    # Extract the file name for reporting 
    file_name = os.path.basename(file_path)

    # 1. Read the spatial data into a GeoDataFrame
    gdf = gpd.read_file(file_path)

    # 2. Ensure the CRS is projected 
    if gdf.crs != "EPSG:32630":
        gdf = gdf.to_crs("EPSG:32630")

    # 3. Calculate the area in square meters
    # We use the 'area' geometry attribute in GeoPandas
    gdf['area_sq_meters'] = gdf.geometry.area

    # 4. Calculate total area of all features in this specific file
    total_area = gdf['area_sq_meters'].sum()

    
    output_path = os.path.join('data_output',f'processed_{file_name}')
    gdf.to_file(output_path, driver='ESRI Shapefile')

    print(f'File: {file_name} | Total Area: {total_area},.2f')