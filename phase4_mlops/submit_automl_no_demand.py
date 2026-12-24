"""Phase 4.1 (ablation) - AutoML run 2 WITHOUT Actual_Demand, to measure the leakage effect.

Run 1 (submit_automl.py) used all 10 brief features and reached AUC 0.9999 because the native label
is exactly Target = (Current_Stock_Level < Actual_Demand). Actual_Demand is only known after the
period, so this run drops it and keeps the other 9 features, the same chronological 70/15/15 rows
and identical AutoML settings. The AUC difference between run 1 and run 2 is the leakage effect.

Steps: read data/automl/{train,valid,test}.csv -> drop Actual_Demand -> write MLTable folders to
data/automl_nodemand/ -> register data assets warehouse-nd-{train,valid,test}:1 -> submit the job.
Auth: interactive browser sign-in. Run: python phase4_mlops/submit_automl_no_demand.py
"""
from pathlib import Path

import pandas as pd
from azure.ai.ml import Input, automl
from azure.ai.ml.automl import ClassificationPrimaryMetrics
from azure.ai.ml.constants import AssetTypes
from azure.ai.ml.entities import Data
from submit_automl import COMPUTE, RESOURCE_GROUP, SUBSCRIPTION, TENANT, WORKSPACE

DROP = "Actual_Demand"
SRC, OUT = Path("data/automl"), Path("data/automl_nodemand")
MLTABLE = """paths:
  - file: ./{part}.csv
transformations:
  - read_delimited:
      delimiter: ','
      encoding: 'utf8'
      header: all_files_same_headers
"""


def build_folders():
    for part in ("train", "valid", "test"):
        df = pd.read_csv(SRC / f"{part}.csv").drop(columns=[DROP])
        folder = OUT / part
        folder.mkdir(parents=True, exist_ok=True)
        df.to_csv(folder / f"{part}.csv", index=False)
        (folder / "MLTable").write_text(MLTABLE.format(part=part), encoding="utf-8")
        print(f"[data] {folder}: {len(df)} rows, {df.shape[1] - 1} features (no {DROP})")


def main():
    from azure.ai.ml import MLClient
    from azure.identity import InteractiveBrowserCredential

    build_folders()
    ml_client = MLClient(InteractiveBrowserCredential(tenant_id=TENANT), SUBSCRIPTION, RESOURCE_GROUP, WORKSPACE)

    inputs = {}
    for part in ("train", "valid", "test"):
        asset = ml_client.data.create_or_update(Data(
            name=f"warehouse-nd-{part}", version="1", type=AssetTypes.MLTABLE, path=str(OUT / part),
            description=f"Chronological {part} split without {DROP} (leakage ablation)",
        ))
        inputs[part] = Input(type=AssetTypes.MLTABLE, path=f"azureml:{asset.name}:{asset.version}")
        print(f"[asset] registered {asset.name}:{asset.version}")

    job = automl.classification(
        compute=COMPUTE,
        experiment_name="automl-warehouse-target",
        display_name="automl-target-no-actual-demand",
        description=f"Leakage ablation: same as run 1 but without {DROP}.",
        training_data=inputs["train"], validation_data=inputs["valid"], test_data=inputs["test"],
        target_column_name="Target",
        primary_metric=ClassificationPrimaryMetrics.AUC_WEIGHTED,
        enable_model_explainability=True,
        tags={"track": "EVEN", "split": "chronological-70-15-15", "ablation": f"no-{DROP}"},
    )
    job.set_limits(timeout_minutes=15, trial_timeout_minutes=5, max_trials=20,
                   max_concurrent_trials=1, max_nodes=1, enable_early_termination=True)
    job.set_training(enable_stack_ensemble=False, enable_vote_ensemble=True)

    submitted = ml_client.jobs.create_or_update(job)
    print(f"[submitted] job name : {submitted.name}")
    print(f"[submitted] studio   : {submitted.studio_url}")


if __name__ == "__main__":
    main()
