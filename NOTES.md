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
