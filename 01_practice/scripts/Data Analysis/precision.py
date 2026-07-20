import pandas as pd
from pathlib import Path
file_path = Path('GREDSA.csv')
data = pd.read_csv(file_path)
print('This is the content from the file',data.head())
print('\nNumber of rows and columns:')
print(data.shape)

print('\nColumn names:')
print(data.columns)

print('\nSummary of numerical clumns:')
print(data.describe())

print('\nInformation about each column:')
print(data.info())