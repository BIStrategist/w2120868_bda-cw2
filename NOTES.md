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

## 2026-12-18 — Phase 1 sessions 2-3 (SCD2 + RDD vs Catalyst)
- SCD2: Dim_ProductState built from Silver, 100 products (rule: latest event_timestamp, ties -> highest record_id).
- Synthetic change batch (seed 42, change_ts 2024-01-19): 103 rows = 92 changed, 8 unchanged, 3 new (SYN-NEW-001..003).
- MERGE result: 195 total | 103 current | 92 closed. Re-run gave same counts (idempotent).
- DESCRIBE HISTORY: v0 WRITE, v1 MERGE (single atomic version), v2 OPTIMIZE (automatic compaction).
- RDD vs DataFrame (low utilisation < 0.25, grouped by warehouse+section): both 60 groups.
  Timings (3 runs): RDD 1.39/0.76/0.75 s, DataFrame 1.85/0.91/0.97 s -> overhead dominates at 2,500 rows.
- RDD lineage: FileScan -> javaToPython -> PythonRDD (map) -> shuffle boundary -> ShuffledRDD -> PythonRDD (reduceByKey).
- DataFrame final plan: *(1) Filter+Project+partial HashAggregate | Exchange hashpartitioning(200) | AQEShuffleRead coalesced | *(2) final HashAggregate.
- Column pruning: ReadSchema = 3 data columns of ~35; PushedFilters = IsNotNull only (ratio on string columns not pushed).
- Spark UI rows: 2,500 scanned -> 688 low-stock -> 60 after partial aggregation; stage 166 (3 tasks, shuffle write 4.8 KiB), stage 168 (1 task after AQE).
- Issue: notebook state lost after 3 days -> re-run %run ./00_config first; Genie "quick fix" suggested wrong /mnt path -> rejected.
- Phase 1 video clip recorded (82 s, silent; trim to ~40 s and add captions in final edit).

## 2026-12-19 — Phase 2 setup (free parts)
- producer.py written; dry run 50 events OK (7-field contract + original_timestamp, replay_start, origin labels).
- Note: Spark case-insensitive withColumn merged native Product_ID into derived product_id (values unchanged).
- Linux Consumption no longer offered for new Function Apps -> used Flex Consumption (Linux, Python 3.12, UAE North).
- Flex requires Event Grid-based blob trigger: source=func.BlobSource.EVENT_GRID.
- App Insights could not be auto-enabled -> created appi-w2120868-cw2 and linked via APPLICATIONINSIGHTS_CONNECTION_STRING.
- App settings: SINK_CONN (data lake connection) + App Insights connection string.
- Registered resource providers: Microsoft.EventGrid (needed for system topic), EventHub, StreamAnalytics (+ others for later phases).
- Event Grid subscription evgs-streaming-sink: Blob Created only, subject filter /blobServices/default/containers/streaming-sink/, Web Hook to blobs extension.
- Manual test file (2 windows: W1 0.82, W2 0.41) -> Event Grid matched 1 / delivered 1 -> function succeeded (123 ms):
  1 LOW_CAPACITY_ALERT (W1), 1 window_ok (W2), file_summary windows=2 alerts=1 bad_lines=0. Test file deleted afterwards.
