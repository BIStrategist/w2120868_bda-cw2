"""Phase 4.1 - Build chronological train / validation / test files for Azure ML AutoML.

Input : data/raw/warehouse_iot_dataset.csv  (original Kaggle file, 2,500 native rows)
Output: data/automl/train.csv, valid.csv, test.csv  + evidence/p4_automl_split.json

Rules (brief 4.1, Tutorial 11 "Chronological Split"):
  * label            : Target (native 0/1, 1 = at-risk inventory)
  * features         : the 10 native pre-outcome fields listed in the brief only
  * excluded         : Target from features, all row/entity IDs (Shelf_ID, Product_ID, RFID_Tag_ID,
                       Order_ID, Picking_Route_ID, Agent_ID) and Timestamp itself
  * split            : sorted by original Timestamp -> 70% train / 15% validation / 15% test,
                       so the model is always evaluated on records later than it trained on
"""
import json
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/warehouse_iot_dataset.csv")
OUT = Path("data/automl")
LABEL = "Target"
FEATURES = [
    "Warehouse_ID", "Section_ID", "Current_Stock_Level", "Stock_Capacity",
    "Temperature_C", "Humidity_%", "Order_Quantity", "Order_Fulfillment_Time_sec",
    "Transport_Delay_sec", "Actual_Demand",
]


def class_split(df):
    counts = df[LABEL].value_counts().sort_index()
    return {str(k): int(v) for k, v in counts.items()} | {
        "positive_rate": round(float(df[LABEL].mean()), 4)}


def main():
    df = pd.read_csv(RAW)
    missing = [c for c in FEATURES + [LABEL, "Timestamp"] if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing columns in raw file: {missing}")

    df["Timestamp"] = pd.to_datetime(df["Timestamp"])
    df = df.sort_values("Timestamp", kind="stable").reset_index(drop=True)

    n = len(df)
    i_train, i_valid = int(n * 0.70), int(n * 0.85)
    parts = {"train": df.iloc[:i_train], "valid": df.iloc[i_train:i_valid], "test": df.iloc[i_valid:]}

    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"source": str(RAW), "native_rows": n, "label": LABEL, "features": FEATURES,
               "split": "chronological 70/15/15 on original Timestamp", "parts": {}}
    for name, part in parts.items():
        part[FEATURES + [LABEL]].to_csv(OUT / f"{name}.csv", index=False)
        summary["parts"][name] = {
            "rows": len(part),
            "from": str(part["Timestamp"].min()),
            "to": str(part["Timestamp"].max()),
            "class_counts": class_split(part),
        }
        print(f"[{name}] rows={len(part)} {part['Timestamp'].min()} -> {part['Timestamp'].max()} "
              f"classes={class_split(part)}")

    # Leakage check: how well does stock/capacity alone separate the classes?
    util = df["Current_Stock_Level"] / df["Stock_Capacity"].where(df["Stock_Capacity"] > 0)
    by_class = util.groupby(df[LABEL]).describe()[["mean", "min", "50%", "max"]].round(3)
    print("\n[leakage check] stock/capacity by Target:\n", by_class.to_string())
    summary["leakage_check_utilisation_by_target"] = by_class.to_dict(orient="index")

    Path("evidence").mkdir(exist_ok=True)
    with open("evidence/p4_automl_split.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print("\n[saved] data/automl/{train,valid,test}.csv and evidence/p4_automl_split.json")


if __name__ == "__main__":
    main()
