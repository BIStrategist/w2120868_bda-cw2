# Databricks notebook source
# CW2 config: shared by every notebook via %run ./00_config
# The real storage key is NOT committed. Paste it locally, or use a Databricks secret scope:
#   KEY = dbutils.secrets.get("cw2", "storage-key")

ACCOUNT = "stw2120868bda"
KEY = "<STORAGE_ACCOUNT_KEY - not committed>"

spark.conf.set(f"fs.azure.account.key.{ACCOUNT}.dfs.core.windows.net", KEY)

def path(container, sub=""):
    """Build the ADLS Gen2 address, e.g. path('bronze', 'landing/')"""
    return f"abfss://{container}@{ACCOUNT}.dfs.core.windows.net/{sub}"

SEED = 42
SOURCE_URL = "https://www.kaggle.com/datasets/colabsss/warehouse-iot-multi-source-operations-data"
SOURCE_DATASET = "colabsss/warehouse-iot-multi-source-operations-data"

display(dbutils.fs.ls(path("bronze", "landing/")))
