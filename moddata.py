import pandas as pd
df=pd.read_csv('data.csv')
df = df[df["status"].str.casefold() != "stopped"]
df.drop(columns=["rpm"], inplace=True, errors="ignore")
df.to_csv('data.csv', index=False)
