"""Inspect the original Kaggle file. Read-only: the raw file is never changed."""
import pandas as pd

PATH = "data/raw/warehouse_iot_dataset.csv"
df = pd.read_csv(PATH)

print("FILE:", PATH)
print("ROWS:", len(df), "| COLUMNS:", df.shape[1])
print("\nCOLUMN TYPES:\n", df.dtypes.to_string())

print("\nTarget counts:\n", df["Target"].value_counts().to_string())
print("\nDistinct Product_ID:", df["Product_ID"].nunique())
print("Distinct Warehouse_ID:", df["Warehouse_ID"].nunique(), sorted(df["Warehouse_ID"].unique()))
print("Distinct Section_ID:", df["Section_ID"].nunique())
print("Order_ID unique per row?", df["Order_ID"].is_unique)
print("RFID_Tag_ID unique per row?", df["RFID_Tag_ID"].is_unique)
print("Empty Product_ID rows:", df["Product_ID"].isna().sum())
print("Zero Stock_Capacity rows:", (df["Stock_Capacity"] == 0).sum())

ts = pd.to_datetime(df["Timestamp"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
print("Unparseable timestamps:", ts.isna().sum())
print("Time range:", ts.min(), "->", ts.max())

# Leakage check: does Target simply follow stock / capacity?
df["utilisation"] = df["Current_Stock_Level"] / df["Stock_Capacity"]
print("\nUtilisation (stock/capacity) by Target:")
print(df.groupby("Target")["utilisation"].describe().round(3).to_string())
