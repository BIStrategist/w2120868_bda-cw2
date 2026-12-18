# Databricks notebook source
# MAGIC %run ./00_config

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

from pyspark.sql import functions as F

# 1. Read the original CSV exactly as published: every column stays a string (no type guessing)
raw = (spark.read.option("header", True).option("inferSchema", False)
       .csv(path("bronze", "landing/"))
       .select("*", F.col("_metadata.file_path").alias("source_file")))

# 2. Add a stable row number (0, 1, 2 ...) in file order -> used later to build record_id
indexed = raw.rdd.zipWithIndex().map(lambda p: (*p[0], p[1]))
schema = raw.schema.add("source_row_number", "long")

bronze = (spark.createDataFrame(indexed, schema)
          .withColumn("ingest_timestamp", F.current_timestamp())
          .withColumn("source_url", F.lit(SOURCE_URL))
          .withColumn("source_dataset", F.lit(SOURCE_DATASET)))

bronze.write.format("delta").mode("overwrite").save(path("bronze", "warehouse_iot"))

print("raw rows:", raw.count(), "| bronze rows:", bronze.count())
display(bronze.limit(5))

# COMMAND ----------

b = spark.read.format("delta").load(path("bronze", "warehouse_iot"))
TS_FORMAT = "yyyy-MM-dd HH:mm:ss"          # confirmed on Day 1 (e.g. 2024-01-01 00:00:00)
num = lambda c: F.col(c).cast("double")

silver_all = (b
  .withColumn("record_id", F.sha2(F.concat_ws("|", "source_file", "source_row_number"), 256))
  .withColumn("product_id", F.trim(F.col("Product_ID").cast("string")))
  .withColumn("category", F.col("Warehouse_ID").cast("string"))        # warehouse, NOT a product category
  .withColumn("primary_metric", num("Current_Stock_Level"))            # units
  .withColumn("secondary_metric", num("Order_Fulfillment_Time_sec"))   # seconds
  .withColumn("target_label", F.col("Target").cast("int"))
  .withColumn("event_timestamp", F.to_timestamp("Timestamp", TS_FORMAT))  # ORIGINAL source time
  .withColumn("scd_value", num("Current_Stock_Level"))
  .withColumn("summary_context", F.concat_ws(" ",
        F.lit("Warehouse"), F.col("Warehouse_ID"), F.lit("section"), F.col("Section_ID"),
        F.lit("stock"), F.col("Current_Stock_Level"), F.lit("of"), F.col("Stock_Capacity"),
        F.lit("units, temperature"), F.col("Temperature_C"), F.lit("C, humidity"), F.col("Humidity_%"),
        F.lit("percent, transport delay"), F.col("Transport_Delay_sec"), F.lit("seconds, status"),
        F.when(F.col("Target") == "1", F.lit("at-risk")).otherwise(F.lit("normal"))))
  .withColumn("summary_context_origin", F.lit("GENERATED from native fields")))

valid = F.col("product_id").isNotNull() & (F.col("product_id") != "")
silver = silver_all.where(valid)
rejected = silver_all.where(~valid).count()

assert silver.select("record_id").distinct().count() == silver.count(), "record_id not unique!"
print("silver rows:", silver.count(), "| rejected:", rejected,
      "| bad timestamps:", silver.where(F.col("event_timestamp").isNull()).count())

(silver.write.format("delta").mode("overwrite")
   .option("overwriteSchema", "true")
   .partitionBy("category").save(path("silver", "warehouse_iot")))

display(silver.select("record_id", "product_id", "category", "primary_metric", "secondary_metric",
                      "target_label", "event_timestamp", "summary_context").limit(5))

# COMMAND ----------

# GOLD: one row per (warehouse, product) with business KPIs
gold = (silver.groupBy("category", "product_id")
        .agg(F.count("*").alias("record_count"),
             F.round(F.avg("primary_metric"), 2).alias("avg_stock_units"),
             F.round(F.avg("secondary_metric"), 2).alias("avg_fulfilment_sec"),
             F.round(F.avg("target_label"), 4).alias("at_risk_rate")))

(gold.write.format("delta").mode("overwrite")
     .option("overwriteSchema", "true")
     .save(path("gold", "product_warehouse_kpis")))

print("gold rows:", gold.count())
display(gold.orderBy(F.desc("at_risk_rate"), F.desc("record_count")).limit(10))

# Export Silver as ONE CSV file for later phases (streaming producer, Cosmos, ADX)
(silver.coalesce(1).write.mode("overwrite").option("header", True)
       .csv(path("silver", "export_csv")))
print("Silver CSV exported to silver/export_csv/")

# COMMAND ----------

