# 6DATA006W CW2 — GlobalMart Omnichannel Intelligence Platform



| Item | Value |

|---|---|

| Student ID | w2120868 |

| Last digit (D0) | 8 |

| Allocated track | EVEN — Warehouse IoT \& Multi-Source Operations |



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

(Added as each phase is completed.)



## Video demonstration

(Link added on 18 Dec.)

