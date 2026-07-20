import pandas as pd
file_path = 'GREDSA.csv'

try:
    df = pd.read_csv(file_path)
    print('Data loaded successfully!')
    print(df.head())

except FileNotFoundError:
    print(f'Error: The file was not found at the path: {file_path}')