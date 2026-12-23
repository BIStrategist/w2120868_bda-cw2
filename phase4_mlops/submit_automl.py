"""Phase 4.1 - Submit the AutoML classification job with the Azure ML Python SDK v2.

Used instead of the Studio wizard (its Next button stayed disabled with valid settings).
Same configuration as the wizard would have produced:
  task            : classification, label = Target (native 0/1)
  data            : warehouse-train / warehouse-valid / warehouse-test (chronological 70/15/15 MLTables)
  primary metric  : AUC weighted (ROC-AUC); best model explained (feature importance)
  limits          : 15-minute experiment cap, 5-minute trial cap, 20 trials, 1 concurrent, early stop
  compute         : cpu-cluster-cw2 (Standard_DS3_v2, min 0 / max 1 nodes)
Auth: interactive browser sign-in (no keys stored). Run: python phase4_mlops/submit_automl.py
"""
import os

from azure.ai.ml import Input, MLClient, automl
from azure.ai.ml.automl import ClassificationPrimaryMetrics
from azure.ai.ml.constants import AssetTypes
from azure.identity import InteractiveBrowserCredential

SUBSCRIPTION = os.getenv("AZURE_SUBSCRIPTION_ID", "0a414fdc-9f32-4616-9d59-97a9aea18675")
TENANT = os.getenv("AZURE_TENANT_ID", "bb3c97ff-11b5-4b37-92cf-1897b2d8766b")
RESOURCE_GROUP = os.getenv("AML_RESOURCE_GROUP", "w2120868_rg_bda_cw2")
WORKSPACE = os.getenv("AML_WORKSPACE", "aml-w2120868-cw2")
COMPUTE = os.getenv("AML_COMPUTE", "cpu-cluster-cw2")


def table(name):
    return Input(type=AssetTypes.MLTABLE, path=f"azureml:{name}:1")


def main():
    ml_client = MLClient(InteractiveBrowserCredential(tenant_id=TENANT),
                         SUBSCRIPTION, RESOURCE_GROUP, WORKSPACE)

    job = automl.classification(
        compute=COMPUTE,
        experiment_name="automl-warehouse-target",
        display_name="automl-target-chrono-split",
        description="EVEN Track: predict native Target from 10 native features; "
                    "chronological 70/15/15 split (train/valid/test).",
        training_data=table("warehouse-train"),
        validation_data=table("warehouse-valid"),
        test_data=table("warehouse-test"),
        target_column_name="Target",
        primary_metric=ClassificationPrimaryMetrics.AUC_WEIGHTED,
        enable_model_explainability=True,
        tags={"track": "EVEN", "split": "chronological-70-15-15", "student": "w2120868"},
    )
    job.set_limits(
        timeout_minutes=15,          # brief: cap training to 15 minutes
        trial_timeout_minutes=5,
        max_trials=20,
        max_concurrent_trials=1,
        max_nodes=1,
        enable_early_termination=True,
    )
    job.set_training(enable_stack_ensemble=False, enable_vote_ensemble=True)

    submitted = ml_client.jobs.create_or_update(job)
    print(f"[submitted] job name : {submitted.name}")
    print(f"[submitted] status   : {submitted.status}")
    print(f"[submitted] studio   : {submitted.studio_url}")


if __name__ == "__main__":
    main()
