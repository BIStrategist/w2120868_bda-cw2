# 6DATA006W CW2 — GlobalMart Omnichannel Intelligence Platform

| Item | Value |
|---|---|
| Student ID | w2120868 |
| Last digit (D0) | 8 |
| Allocated track | EVEN — Warehouse IoT & Multi-Source Operations |
| Video demonstration | https://universityofwestminster-my.sharepoint.com/:v:/r/personal/w2120868_westminster_ac_uk/_layouts/15/stream.aspx?id=%2Fpersonal%2Fw2120868_westminster_ac_uk%2FDocuments%2FBDA_CW2_demo_w2120868.mp4&share=cQp7nX-1ZKTLSYUigQhX_1C6EgUDYMW5chDq_x_Iek8NLfoMCw |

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
The publisher does not state the rule used to assign `Target`. In Phase 4 we found that
`Target == (Current_Stock_Level < Actual_Demand)` on 100.00% of the 2,500 rows
(`phase4_mlops/label_rule_check.py`, `evidence/p4_label_rule_check.txt`).

Timestamp format: `yyyy-MM-dd HH:mm:ss` (e.g. `2024-01-01 00:00:00`), one record every 10 minutes
(2024-01-01 00:00 to 2024-01-18 08:30).

### Download and preparation guide
1. Open the URL above → **Download** → *Download dataset as zip*, or with the Kaggle CLI:
   `kaggle datasets download -d colabsss/warehouse-iot-multi-source-operations-data --unzip -p data/raw`
2. Keep the file unmodified as `data/raw/warehouse_iot_dataset.csv` (not committed, see `.gitignore`).
3. `python phase1_lakehouse/inspect_raw.py` profiles the raw file (output in `evidence/inspect.txt`).
4. Upload the file to ADLS `bronze/landing/` and run the Phase 1 notebooks (raw → Bronze → Silver → Gold).
5. Export Silver to `data/silver_export.csv` (from `silver/export_csv`) for the Phase 2 producer and Phase 3 loader.

## Repository structure

```
phase1_lakehouse/   inspect_raw.py, 00_config.py (sanitised), 01_bronze_silver_gold.py, 02_scd2.py,
                    03_rdd_vs_catalyst.py  (Databricks notebook exports)
phase2_streaming/   producer.py (async Event Hubs replay), asa_query.sql (Stream Analytics),
                    function_app/ (blob-trigger validation Function), appinsights_summary.kql
phase3_serving/     cosmos_load.py, cosmos_benchmark.py, adx_queries.kql, app.py (Streamlit dashboard)
phase4_mlops/       prepare_automl_data.py, make_mltables.sh, submit_automl.py, submit_automl_no_demand.py,
                    label_rule_check.py, llm_inference.py, grounding.py, prompts/, schema/,
                    safety.py, content_safety_tests.py
tests/              21 offline pytest tests (schema, grounding, prompt script, safety guardrail)
.github/workflows/  evaluate.yml (ruff + pytest on every push and pull request)
evidence/           screenshots, logs and JSON outputs referenced in the report
NOTES.md            dated work diary with the measured results of every phase
```

## Azure resources (resource group `w2120868_rg_bda_cw2`)

| Phase | Service | Name | Region / tier | Status |
|---|---|---|---|---|
| 1 | ADLS Gen2 (HNS) | `stw2120868bda` (bronze, silver, gold, streaming-sink) | UAE North, LRS | kept |
| 1 | Azure Databricks (Premium, Hybrid, SCC off) | `dbw-w2120868-cw2`, cluster `cw2-cluster` | UAE North, 1 node D4ds_v4, 20-min auto-terminate | kept (terminated) |
| 2 | Event Hubs | `evhns-w2120868-cw2` / `warehouse-events` (2 partitions) | UAE North, Basic 1 TU | deleted after run |
| 2 | Stream Analytics | `asa-w2120868-cw2` | UAE North, StandardV2 1 SU | deleted after run |
| 2 | Function App + Event Grid + App Insights | `func-w2120868-cw2`, `evgs-streaming-sink`, `appi-w2120868-cw2` | UAE North, Flex Consumption | kept (idle) |
| 3 | Cosmos DB for NoSQL | `cosmos-w2120868-cw2` / `warehouse_db` / `products` | Indonesia Central, Serverless | kept |
| 3 | Azure Data Explorer | free cluster `w2120868-adx` / `WarehouseAnalytics` | North Europe, free | kept |
| 4 | Azure Machine Learning | `aml-w2120868-cw2`, cluster `cpu-cluster-cw2` | UAE North, DS3_v2 min 0 / max 1 | kept (0 nodes) |
| 4 | Microsoft Foundry | `proj-w2120868-cw2`, deployment `gpt-4.1-mini` | UAE North, Global Standard | kept (pay per token) |

Deviations from the brief and why:
- **Flex Consumption** Function App: Linux Consumption is no longer offered for new apps (Tutorial 9 also uses Flex).
- **Cosmos DB in Indonesia Central**: the Azure for Students allowed-regions policy permits eastasia, austriaeast,
  uaenorth, malaysiawest and indonesiacentral; Cosmos DB account creation was not offered in UAE North or East Asia.
- **gpt-4.1-mini instead of gpt-5-mini**: gpt-5-mini and gpt-5-nano returned "insufficient quota" (Global Standard)
  and Data Zone Standard is unsupported in UAE North; GitHub Models was retired on 30 July 2026.
- **AutoML submitted with the Python SDK v2**: the Studio wizard's *Next* button stayed disabled with valid settings.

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

Note: Spark resolves column names case-insensitively, so the native `Product_ID` and the derived `product_id`
appear as one column in the Silver export.

**Synthetic data (clearly not Kaggle observations)**
- `gold/scd_change_batch_synthetic`: 103 rows (all 100 products + 3 new IDs `SYN-NEW-001..003`), generated deterministically with `hash(product_id, SEED=42)`; ~10% unchanged, others shifted −10..+10 units (floored at 0); change time `2024-01-19 00:00:00`. Base Kaggle data is not modified.
- SCD business-key rule: initial dimension uses each product's latest `event_timestamp` (ties → highest `record_id`).

### Phase 2 — Streaming (Event Hubs → Stream Analytics → ADLS → Function)

Events are **replayed** Kaggle records (`origin = "replayed-from-kaggle"`), not live sensor data.
Source: `data/silver_export.csv`. Live run: 19 Dec 2026, 1,500 events sent, 0 failed.

| Event field | Derivation |
|---|---|
| `event_id` | `uuid5(NAMESPACE_URL, record_id)` — deterministic, so a replay produces the same IDs |
| `product_id`, `category` | From Silver (`category` = warehouse) |
| `metric_value` | Risk ratio `1 − stock / capacity`, clipped to [0, 1] (capacity ≤ 0 → 1.0) |
| `event_type` | Rules: `alert` if risk > 0.75; `pack` if fulfilment time > median; `pick` if `Order_Quantity` > 0; else `rfid_scan` |
| `latency_ms` | `Transport_Delay_sec × 1000` |
| `event_timestamp` | **Replay time** (UTC, now) — used by `TIMESTAMP BY` in Stream Analytics |
| `original_timestamp`, `replay_start`, `origin` | Provenance: the original 2024 timestamp is kept alongside the replay time |

- Event order: rows are replayed in original `Timestamp` order (ties by `record_id`). A product_id that appears in several rows produces one event per row. `event_id` = uuid5(`record_id`), so a re-run produces identical IDs and duplicates can be dropped downstream by `event_id`.
- Stream Analytics: 10-second tumbling windows per `category` → JSON lines in `streaming-sink/YYYY/MM/DD/HH/`.
- Function `validate_window`: flags a window as `LOW_CAPACITY_ALERT` when its average risk > **0.75**
  (a coursework threshold, not an operational standard) and logs structured telemetry to Application Insights.

### Phase 3 — Serving

| Store | Content | Rows |
|---|---|---|
| Cosmos DB `warehouse_db/products` (partition key `/product_id`) | The 1,000 earliest Silver records by `event_timestamp` (ties by `record_id`); `id` = `record_id` | 1,000 |
| ADX `WarehouseAnalytics.WarehouseSilver` | Silver export ingested from `silver/export_csv` via a read-only SAS URL | 2,500 |
| `data/cosmos_snapshot.parquet` (local, not committed) | Written by `app.py` after each successful Cosmos read; dashboard fallback after teardown | 1,000 |

ADX time-series queries use the **original 2024 `Timestamp`** (`event_timestamp` in Silver), not the Phase 2 replay time.

### Phase 4 — MLOps

| Artefact | Derivation |
|---|---|
| `data/automl/{train,valid,test}` (not committed) | Original Kaggle file, 10 brief features + `Target`, sorted by original `Timestamp`, chronological 70/15/15 split (1,750 / 375 / 375 rows); regenerate with `prepare_automl_data.py` + `make_mltables.sh` |
| `data/automl_nodemand/` (not committed) | Same rows without `Actual_Demand` (leakage ablation); regenerated by `submit_automl_no_demand.py` |
| LLM evidence | 10 most recent native records for one warehouse or product, plus aggregates computed in Python (`grounding.py`) |
| Content Safety test prompts | **Constructed test strings** (4 benign, 5 adversarial, 1 jailbreak) in `content_safety_tests.py`; not dataset content |
| `tests/conftest.py` fixture | **Synthetic** 12-row dataset for offline CI tests (CI has no access to the raw file) |

## Setup instructions

### Local environment (Windows, Git Bash)
```bash
git clone https://github.com/BIStrategist/w2120868_bda-cw2.git
cd w2120868_bda-cw2
py -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
```

### Secrets (`.env`, never committed)
Create `.env` in the repository root with these names (values from the Azure portal / Foundry):
```
COSMOS_ENDPOINT=...            # Phase 3
COSMOS_KEY=...
EVENTHUB_CONN=...              # Phase 2 (send policy connection string)
EVENTHUB_NAME=warehouse-events
AZURE_OPENAI_BASE_URL=https://<foundry-resource>.services.ai.azure.com/openai/v1/   # Phase 4
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
```
`phase2_streaming/function_app/local.settings.json` is also excluded from Git. The Databricks `00_config`
notebook holds the storage key in the workspace only; the committed `00_config.py` is sanitised.

### Running each phase
| Phase | Command / action |
|---|---|
| 1 | Import the `phase1_lakehouse/*.py` notebooks into Databricks, set the storage key in `00_config`, run 01 → 02 → 03 |
| 2 | `python phase2_streaming/producer.py` (env `RATE`, `MAX_EVENTS`, `DRY_RUN`); deploy `function_app/` with VS Code / `func`; ASA query in `asa_query.sql` |
| 3 | `python phase3_serving/cosmos_load.py`, `python phase3_serving/cosmos_benchmark.py`; run `adx_queries.kql` in the ADX web UI; `streamlit run phase3_serving/app.py` (Git Bash: prefix with `winpty`) |
| 4 | `python phase4_mlops/prepare_automl_data.py && bash phase4_mlops/make_mltables.sh`, `python phase4_mlops/submit_automl.py`, `python phase4_mlops/submit_automl_no_demand.py`, `python phase4_mlops/llm_inference.py --warehouse W2` (add `--dry-run` to see the prompt without an API call), `python phase4_mlops/content_safety_tests.py` |
| Tests | `ruff check .` and `pytest -v` (the same checks GitHub Actions runs) |

## Cost control (FinOps)
- $100 subscription budget with alerts at 20 / 50 / 75%. Total spend 1–28 December 2026: USD 2.47 (about 2.5% of the budget), of which USD 1.80 was Phase 1; see `evidence/cost_by_service.csv`.
- Hourly services (Event Hubs, Stream Analytics) were created, used and deleted within one session.
- Databricks cluster auto-terminates after 20 minutes; the Azure ML cluster scales to 0 nodes after 120 s.
- Cosmos DB Serverless, the ADX free cluster, the Flex Function App and the gpt-4.1-mini deployment have no idle hourly charge.
- The whole resource group is deleted after assessment.

## Video demonstration
https://universityofwestminster-my.sharepoint.com/:v:/r/personal/w2120868_westminster_ac_uk/_layouts/15/stream.aspx?id=%2Fpersonal%2Fw2120868_westminster_ac_uk%2FDocuments%2FBDA_CW2_demo_w2120868.mp4&share=cQp7nX-1ZKTLSYUigQhX_1C6EgUDYMW5chDq_x_Iek8NLfoMCw
