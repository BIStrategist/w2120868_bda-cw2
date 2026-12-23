"""Phase 4.1 - Leakage check: is Target a deterministic rule of the input features?
Finding: Target == (Current_Stock_Level < Actual_Demand) on 100% of the 2,500 native rows."""
import pandas as pd

df = pd.read_csv("data/raw/warehouse_iot_dataset.csv")
rules = {
    "stock < demand": df.Current_Stock_Level < df.Actual_Demand,
    "stock <= demand": df.Current_Stock_Level <= df.Actual_Demand,
    "stock/capacity < 0.25": df.Current_Stock_Level / df.Stock_Capacity < 0.25,
}
for name, rule in rules.items():
    print(f"{name:24s} matches Target on {(rule.astype(int) == df.Target).mean():.2%} of {len(df)} rows")
print("\nstock - demand by Target:")
print((df.Current_Stock_Level - df.Actual_Demand).groupby(df.Target).describe()[["min", "50%", "max"]])
