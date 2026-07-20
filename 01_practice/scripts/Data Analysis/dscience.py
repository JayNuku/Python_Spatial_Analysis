import pandas as pd
data = pd.read_csv('GREDSA.csv')
print('\nThis is from the file:',data)

# Check for missing values
#print(data.isnull().sum())
# Check for duplicates
#print('\nDuplicates:', data.duplicated().sum())
# Clean columns names
data.columns = data.columns.str.strip()

# Confirm cleaned column names
print(data.columns)

# Convert all text to lowercase for consistency
data['Committee'] = data['Committee'].str.lower().str.strip()
data['Level'] = data['Level'].str.strip()