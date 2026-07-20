import pandas as pd
file_path = 'GREDSA.csv'
file_data = pd.read_csv(file_path)
#print(file_data.head())

# Check how big the dataset is 
print('Shape:',file_data.shape)

# View column names
print('\nColunms:', file_data.columns.tolist())

# Check for missing values
print('\nMissing values:',file_data.isnull().sum())

# Quick summary statistics(numbers only)
print('\nSummary:\n',file_data.describe())

# General info
print('\nInfo:')
print(file_data.info())