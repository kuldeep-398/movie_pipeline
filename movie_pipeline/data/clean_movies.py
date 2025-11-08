import pandas as pd
import numpy as np
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
csv_path = os.path.join(BASE_DIR, "movies_enriched.csv")

df = pd.read_csv(csv_path)

# Drop fully empty rows
df = df.dropna(how='all')

# Fill missing director or plot with defaults
df['director'] = df['director'].fillna('Unknown')
df['plot'] = df['plot'].fillna('No plot available')

# Convert box_office to numeric
def parse_box_office(x):
    try:
        return int(str(x).replace('$', '').replace(',', '').strip())
    except:
        return np.nan

df['box_office'] = df['box_office'].apply(parse_box_office)

# Split multiple directors into separate rows
df = df.assign(director=df['director'].str.split(',')).explode('director')
df['director'] = df['director'].str.strip()

# Save cleaned CSV
output_path = os.path.join(BASE_DIR, "movies_cleaned.csv")
df.to_csv(output_path, index=False)

print(f" Data cleaned and saved to {output_path}")
