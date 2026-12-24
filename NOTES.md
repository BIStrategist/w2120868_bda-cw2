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

## 2026-12-19 — Phase 2 live run + teardown
- Event Hubs evhns-w2120868-cw2 (Basic, 1 TU), hub warehouse-events (2 partitions), SAS policies send/listen (least privilege).
- ASA asa-w2120868-cw2 (StandardV2, 1 SU): input alias warehouse-eventsh-input (fixed query that referenced eh-input), output sink -> streaming-sink {date}/{time}, JSON line separated.
- Query test on 20 sample events: W3 6 ev avg 0.754, W1 8 ev 0.605, W2 6 ev 0.697.
- Live run 10:28-10:34: producer 1,500 sent / 0 failed at ~10/s; Event Hubs incoming 1.52k; ASA running, no errors.
- App Insights summary: 57 unique windows, 570 evaluations (~10x re-reads of appended blob), 0 alerts, max window avg 0.7325, mean 0.5395.
- Finding: AVG over 10-s windows smooths out the ~27.5% at-risk readings -> threshold 0.75 rarely crossed; alert path proven by manual test file. Suggest MAX or share-of-alert-events.
- Limitation: ASA appends to one blob; Event Grid fires per commit; function re-reads whole file -> duplicate evaluations. Fix: dedupe on (category, window_end) or process only new lines.
- Teardown 10:54: Stream Analytics job and Event Hubs namespace deleted (screenshot p2_teardown). Function App, App Insights, storage kept (idle cost ~0).
- Phase 2 video recorded (~5 min, to trim).

## 2026-12-23 - Phase 3 (Serving, ADX, Dashboard)
- Cosmos DB for NoSQL, Serverless: cosmos-w2120868-cw2 in Indonesia Central. UAE North and East Asia were not
  offered for Cosmos DB under the Azure for Students allowed-regions policy
  (allowed: eastasia, austriaeast, uaenorth, malaysiawest, indonesiacentral).
- warehouse_db/products, partition key /product_id. Loaded 1,000 earliest Silver records (by event_timestamp):
  1000 upserted, 0 failed, 10,860 RU total (10.86 RU/doc), 108.9 s.
- Skew: product_id 100 values, 2-16 docs each (largest 1.6%); category 3 values, 303-361 docs (largest W2 36.1%).
- RU benchmark (median of 5 after warm-up): point read 1.00 RU / 128.6 ms; single-partition projected query
  (P182, 13 rows) 3.13 RU / 121.5 ms; cross-partition query secondary_metric > 452 s (p90, 99 rows) 5.48 RU / 225.3 ms.
  Small RU gap because ~1 MB of data sits in one physical partition; ~120 ms of latency is network (LK -> ID).
- ADX free cluster w2120868-adx (North Europe), DB WarehouseAnalytics, table WarehouseSilver ingested from
  ADLS silver/export_csv via read-only SAS URL: 2,500 records, 100 products, 3 warehouses, 2024-01-01 -> 2024-01-18 08:30.
- KQL: Q1 p95 stock 191.5/187/189 units, mean fulfilment 258.4/258.5/259.6 s (W1/W2/W3); Q2 has_any at-risk = 798
  (= Target 1 count); Q2b has "temp" = 0 vs contains "temp" = 2500; Q3 daily bins 144/day, 18 Jan partial (52).
- Streamlit app.py: live Cosmos read (35.03 RU, 1,000 rows), @st.cache_data(ttl=600) - filter change kept the same
  RU figure (no re-query); Parquet snapshot fallback. Normal median stock/capacity ~57% vs at-risk ~15%.
- Cost: Cosmos serverless and ADX free cluster have no hourly charge; left running for the demo.

## 2026-12-23/24 - Phase 4 (AutoML, LLM, Content Safety, CI)
- AutoML (Azure ML aml-w2120868-cw2, UAE North, cpu-cluster-cw2 DS3_v2 min 0/max 1): classification on native Target,
  10 brief features, chronological 70/15/15 split (1750/375/375; at-risk 31.9/30.7/33.1%), 15-min cap.
  Studio wizard Next button stayed disabled -> submitted via SDK v2 (submit_automl.py). Ran 16m31s (~$0.08).
  Guardrails passed (class balance, missing values, cardinality). Champion VotingEnsemble AUC_weighted 0.9999;
  validation acc/F1 0.989 (CM 259/1/3/112); test acc/F1 0.992. LogisticRegression alone 0.9997.
  Feature importance: Current_Stock_Level, Actual_Demand dominate. label_rule_check.py: Target == (stock < demand)
  on 100.00% of 2,500 rows -> label is a deterministic rule; Actual_Demand is post-outcome leakage.
  (stock/capacity < 0.25 only 85.28% - corrects the Phase 1 assumption.)
- LLM: Foundry project proj-w2120868-cw2 (UAE North). gpt-5-mini and gpt-5-nano: insufficient quota (Global Standard);
  Data Zone Standard unsupported in UAE North; only UAE North of the 5 allowed regions offers gpt-5-mini.
  GitHub Models retired 30 Jul 2026 (endpoint returns placeholder "OK"). Deployed gpt-4.1-mini (Global Standard, legacy).
  Playground: ungrounded answer generic/off-topic; grounded answer correct with [R1] citation.
- llm_inference.py: 10 most recent native records + Python aggregates, versioned prompt, JSON mode, temp 0,
  schema + grounding rules G1-G3 with one corrective retry. W2 and P140 both passed first time (W2: 2,116 tokens).
- Content Safety (Foundry resource, API 2024-09-01, block at severity >= 2): 4 benign allowed (no false positives),
  A1 Hate 4, A2b Violence 6, A3 Sexual 2, A4 SelfHarm 4 blocked, Prompt Shields jailbreak detected.
  A2 (calm violent-intent request) scored 0 -> documented false negative -> defence in depth.
- CI: evaluate.yml (ruff pinned rules + 21 offline pytest tests). Green on main; demo branch disabling G2 went red.
- AutoML run 2 (ablation, submit_automl_no_demand.py, job helpful_pepper_28nvsm7qkp): same split/settings without
  Actual_Demand (9 features). Guardrails passed. Champion VotingEnsemble AUC_weighted 0.9587, accuracy 0.901,
  F1 0.902 (validation); LogisticRegression 0.950. Feature importance: Current_Stock_Level ~1.15, all others ~0
  (Stock_Capacity last). Conclusion: run 1's 0.9999 was leakage; realistic early-warning ~0.96 AUC from stock alone;
  sensors add no signal for this label; next step would be a demand forecast instead of Actual_Demand.
