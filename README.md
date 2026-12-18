# 6DATA006W CW2 — GlobalMart Omnichannel Intelligence Platform

| Item | Value |
|---|---|
| Student ID | w2120868 |
| Last digit (D0) | 8 |
| Allocated track | EVEN — Warehouse IoT & Multi-Source Operations |

## Dataset (Kaggle source)

| Item | Value |
|---|---|
| Dataset | Warehouse IoT Multi-Source Operations Data |
| URL | https://www.kaggle.com/datasets/colabsss/warehouse-iot-multi-source-operations-data |
| Publisher | colabsss |
| Version | Version 1 (240.75 kB) |
| Date accessed | 2026-12-04 |
| File name(s) | warehouse_iot_dataset.csv |
| Row count | 2,500 (excluding header) |
| Column count | 18 |
| Licence | CC0: Public Domain |

### Native columns
Timestamp, Warehouse_ID, Section_ID, Shelf_ID, Product_ID, RFID_Tag_ID,
Current_Stock_Level, Stock_Capacity, Temperature_C, Humidity_%, Order_ID,
Order_Quantity, Order_Fulfillment_Time_sec, Picking_Route_ID, Agent_ID,
Transport_Delay_sec, Actual_Demand, Target

Publisher's label definition: `Target` — 0 = stable stock, 1 = stock at risk.
The publisher does not state the rule used to assign `Target`.

Timestamp format: `yyyy-MM-dd HH:mm:ss` (e.g. `2024-01-01 00:00:00`), one record every 10 minutes.

The original files are kept unmodified in `data/raw/` (not committed, because of .gitignore).
To re-download them, use the URL above: Download → Download dataset as zip → extract into `data/raw/`.

## Derived and synthetic data

### Phase 1 — Lakehouse (Azure Databricks, ADLS Gen2 `stw2120868bda`)

| Layer | Location | Rows | Notes |
|---|---|---|---|
| Landing (original file) | `bronze/landing/warehouse_iot_dataset.csv` | 2,500 | Unmodified Kaggle file |
| Bronze (Delta) | `bronze/warehouse_iot` | 2,500 | All native columns kept as strings + `source_file`, `source_row_number`, `ingest_timestamp`, `source_url`, `source_dataset` |
| Silver (Delta, partitioned by `category`) | `silver/warehouse_iot` | 2,500 | 0 rejected (empty `product_id`), 0 unparseable timestamps |
| Gold (Delta) | `gold/product_warehouse_kpis` | 300 | Per warehouse × product: record count, avg stock (units), avg fulfilment time (s), at-risk rate |
| SCD2 dimension (Delta) | `gold/dim_product_state` | 195 | 103 current, 92 closed |

**Derived Silver fields (Table 3 mapping, Track EVEN)**

| Field | Derivation |
|---|---|
| `record_id` | SHA-256 of `source_file` + `source_row_number` (no native unique key: `Order_ID` and `RFID_Tag_ID` repeat) |
| `product_id` | `Product_ID` cast to string, trimmed |
| `category` | `Warehouse_ID` (operational grouping, not a merchandise category) |
| `primary_metric` | `Current_Stock_Level` (units) |
| `secondary_metric` | `Order_Fulfillment_Time_sec` (seconds) |
| `target_label` | `Target` cast to int (original label) |
| `event_timestamp` | Original `Timestamp` parsed with `yyyy-MM-dd HH:mm:ss` |
| `scd_value` | `Current_Stock_Level` (stock history) |
| `summary_context` | **GENERATED** sentence from warehouse, section, stock, capacity, temperature, humidity, transport delay and Target |

**Synthetic data (clearly not Kaggle observations)**
- `gold/scd_change_batch_synthetic`: 103 rows (all 100 products + 3 new IDs `SYN-NEW-001..003`), generated deterministically with `hash(product_id, SEED=42)`; ~10% unchanged, others shifted −10..+10 units (floored at 0); change time `2024-01-19 00:00:00`. Base Kaggle data is not modified.
- SCD business-key rule: initial dimension uses each product's latest `event_timestamp` (ties → highest `record_id`).

### Phase 2–4
(Added as each phase is completed.)
## Video demonstration
(Link added on 18 Dec.)
