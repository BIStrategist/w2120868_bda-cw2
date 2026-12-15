## 2026-12-04 — Setup
- Track EVEN confirmed (UoW ID w2120868, last digit 8).
- Deleted old Lab 5 Databricks workspace + resource group to protect credit.
- Budget $100 with Actual-cost alerts at 20/50/75%; resource group w2120868_rg_bda_cw2 in UAE North.
- Private repo w2120868_bda-cw2 with brief's folder structure; .gitignore protects .env, raw data, .venv.
- Dataset: warehouse_iot_dataset.csv, 2,500 rows, 18 cols, CC0, Version 1.
- Inspection: Target 1702/798; 100 products, 3 warehouses, 20 sections; Order_ID and RFID_Tag_ID not unique;
  no empty IDs, zero capacities or bad timestamps; 1 Jan–18 Jan 2024 at 10-min intervals.
- Target vs utilisation: mean 0.19 (at-risk) vs 0.59 (stable), overlapping -> possible partial label leakage.
- Some rows have stock > capacity (max utilisation 1.307) -> data-quality note.
- Issue: Notepad "Formatted" mode broke README tables -> fixed via GitHub editor.

## 2026-12-15 — Phase 1 session 1 (Bronze/Silver/Gold)
- Storage account stw2120868bda (ADLS Gen2, hierarchical namespace ON, UAE North, LRS).
- Containers: bronze, silver, gold, streaming-sink. Raw CSV uploaded to bronze/landing (235.11 KiB, matches local).
- Databricks workspace dbw-w2120868-cw2: Hybrid type (Serverless blocks RDD API), Secure Cluster Connectivity = No (avoids always-on NAT gateway cost).
- Cluster cw2-cluster: 18 LTS (Spark 4.1.0), single node Standard_D4ds_v4, Dedicated access mode, Photon OFF, auto-terminate 20 min.
- Row counts: raw 2,500 | bronze 2,500 | silver 2,500 (0 rejected, 0 bad timestamps) | gold 300 (3 warehouses x 100 products).
- Bronze keeps all native columns as strings + provenance columns; Silver casts types and adds Table 3 fields.
- Gold note: most warehouse-product pairs have only 2-10 records -> at_risk_rate is noisy.
- Issue: notebook saved in home folder -> %run ./00_config failed -> moved notebook into cw2 folder.
