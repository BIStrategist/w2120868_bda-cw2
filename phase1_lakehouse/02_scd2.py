# Databricks notebook source
# MAGIC %run ./00_config
# MAGIC

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.window import Window
from delta.tables import DeltaTable

silver = spark.read.format("delta").load(path("silver", "warehouse_iot"))
DIM = path("gold", "dim_product_state")
CHG = path("gold", "scd_change_batch_synthetic")

# Rule: one row per product = its stock at the LATEST event_timestamp (ties -> highest record_id)
w = Window.partitionBy("product_id").orderBy(F.col("event_timestamp").desc(), F.col("record_id").desc())

dim0 = (silver.withColumn("rn", F.row_number().over(w)).where("rn = 1")
        .select("product_id", "scd_value", F.col("event_timestamp").alias("valid_from"))
        .withColumn("valid_to", F.lit(None).cast("timestamp"))
        .withColumn("is_current", F.lit(True)))

dim0.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(DIM)

print("products in dimension:", dim0.count())
display(dim0.orderBy("product_id").limit(5))

# COMMAND ----------

# Synthetic change time = the day AFTER the dataset ends (last reading 2024-01-18 08:30)
CHANGE_TS = "2024-01-19 00:00:00"

base = dim0.select("product_id", "scd_value").orderBy("product_id")        # all 100 products
h = F.abs(F.hash("product_id", F.lit(SEED))) % 100                           # fixed 0-99 per product

changed_existing = base.withColumn(
    "scd_value",
    F.when(h < 10, F.col("scd_value"))                                       # ~10% keep same value
     .otherwise(F.greatest(F.lit(0.0), F.col("scd_value") + (h % 21) - 10))  # others move -10..+10 units
)

new_products = spark.createDataFrame(
    [("SYN-NEW-001", 40.0), ("SYN-NEW-002", 75.0), ("SYN-NEW-003", 120.0)],
    ["product_id", "scd_value"])

changes = (changed_existing.unionByName(new_products)
           .withColumn("change_ts", F.to_timestamp(F.lit(CHANGE_TS)))
           .withColumn("origin", F.lit(f"SYNTHETIC change batch, seed={SEED}")))

changes.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(CHG)

# Summary of what the batch contains
cmp = changes.alias("c").join(dim0.alias("d"), "product_id", "left")
print("rows in batch:", changes.count())
print("  changed:  ", cmp.where("d.scd_value IS NOT NULL AND c.scd_value <> d.scd_value").count())
print("  unchanged:", cmp.where("d.scd_value IS NOT NULL AND c.scd_value = d.scd_value").count())
print("  new:      ", cmp.where("d.scd_value IS NULL").count())
display(changes.orderBy("product_id").limit(5))

# COMMAND ----------

dim = DeltaTable.forPath(spark, DIM)
current = dim.toDF().where("is_current = true")
changes = spark.read.format("delta").load(CHG)

# 1. Products whose value REALLY changed -> these need a NEW version inserted
changed = (changes.alias("c").join(current.alias("d"), "product_id")
           .where("c.scd_value <> d.scd_value").select("c.*"))

# 2. Staged updates: changed rows with NULL key (always INSERT) + every row keyed by product_id (to CLOSE old)
staged = (changed.withColumn("merge_key", F.lit(None).cast("string"))
          .unionByName(changes.withColumn("merge_key", F.col("product_id"))))

# 3. One atomic Delta MERGE
(dim.alias("t")
   .merge(staged.alias("s"), "t.product_id = s.merge_key AND t.is_current = true")
   .whenMatchedUpdate(condition="t.scd_value <> s.scd_value",
                      set={"is_current": "false", "valid_to": "s.change_ts"})
   .whenNotMatchedInsert(values={"product_id": "s.product_id", "scd_value": "s.scd_value",
                                 "valid_from": "s.change_ts",
                                 "valid_to": "cast(null as timestamp)", "is_current": "true"})
   .execute())

after = spark.read.format("delta").load(DIM)
print("total rows:", after.count(),
      "| current:", after.where("is_current").count(),
      "| closed:", after.where("NOT is_current").count())

# COMMAND ----------

# One example of each case: changed (P101), unchanged (P100), brand-new (SYN-NEW-001)
examples = ["P101", "P100", "SYN-NEW-001"]
display(spark.read.format("delta").load(DIM)
        .where(F.col("product_id").isin(examples))
        .orderBy("product_id", "valid_from"))

# COMMAND ----------

display(spark.sql(f"DESCRIBE HISTORY delta.`{DIM}`")
        .select("version", "timestamp", "operation", "operationMetrics"))

# COMMAND ----------

