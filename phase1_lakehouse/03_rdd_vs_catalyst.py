# Databricks notebook source
# MAGIC %run ./00_config

# COMMAND ----------

from pyspark.sql import functions as F
from operator import add
import time

silver = spark.read.format("delta").load(path("silver", "warehouse_iot"))
stock = F.col("Current_Stock_Level").cast("double")
cap   = F.col("Stock_Capacity").cast("double")
low   = silver.where((cap > 0) & (stock / cap < 0.25))        # low-utilisation records

def rdd_version():
    """Low-level RDD: Spark cannot see inside the Python lambdas"""
    return (low.select("category", "Section_ID").rdd
            .map(lambda r: ((r.category, r.Section_ID), 1))     # narrow: 1 row in -> 1 pair out
            .reduceByKey(add))                                   # wide: shuffle by key

def df_version():
    """DataFrame: declarative, optimised by Catalyst"""
    return low.groupBy("category", "Section_ID").count()

for name, fn in [("RDD", rdd_version), ("DataFrame", df_version)]:
    times = []
    for _ in range(3):
        t0 = time.perf_counter()
        result = fn().collect()
        times.append(round(time.perf_counter() - t0, 3))
    print(f"{name:10s} groups={len(result)}  seconds per run={times}")

# COMMAND ----------

print(rdd_version().toDebugString().decode())

# COMMAND ----------

df_version().explain(extended=True)

# COMMAND ----------

df_version().explain(mode="formatted")

# COMMAND ----------

q = df_version()
q.collect()          # run it first, so AQE can finalise the plan
q.explain()

# COMMAND ----------

