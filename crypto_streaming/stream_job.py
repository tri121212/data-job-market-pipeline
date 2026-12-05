"""Aggregate public trade events into finalized one-minute candles."""

import os

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DecimalType, LongType, StringType, StructField, StructType

SCHEMA = StructType(
    [
        StructField("symbol", StringType()),
        StructField("trade_id", LongType()),
        StructField("trade_time_ms", LongType()),
        StructField("price", StringType()),
        StructField("quantity", StringType()),
    ]
)


def candles(messages):
    trades = (
        messages.select(F.from_json(F.col("value").cast("string"), SCHEMA).alias("v"))
        .select("v.*")
        .select(
            "symbol",
            "trade_id",
            F.timestamp_millis("trade_time_ms").alias("event_time"),
            F.col("price").cast(DecimalType(28, 8)).alias("price"),
            F.col("quantity").cast(DecimalType(28, 8)).alias("quantity"),
        )
        .where(
            "symbol IS NOT NULL AND trade_id IS NOT NULL AND event_time IS NOT NULL AND price > 0 AND quantity > 0"
        )
    )
    order = F.struct("event_time", "trade_id")
    return (
        trades.withWatermark("event_time", "2 minutes")
        .groupBy(F.window("event_time", "1 minute").alias("w"), "symbol")
        .agg(
            F.min_by("price", order).alias("open"),
            F.max("price").alias("high"),
            F.min("price").alias("low"),
            F.max_by("price", order).alias("close"),
            F.sum("quantity").alias("volume"),
            F.count("*").alias("trades"),
        )
        .select(
            "symbol",
            F.col("w.start").alias("window_start"),
            F.col("w.end").alias("window_end"),
            "open",
            "high",
            "low",
            "close",
            "volume",
            "trades",
        )
        .withColumn("dt", F.date_format("window_start", "yyyy-MM-dd"))
        .withColumn("hour", F.date_format("window_start", "HH"))
    )


def main():
    spark = (
        SparkSession.builder.appName("trade-candles")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.hadoop.fs.s3a.endpoint", os.environ["STREAM_S3_ENDPOINT"])
        .config("spark.hadoop.fs.s3a.access.key", os.environ["STREAM_S3_ACCESS_KEY"])
        .config("spark.hadoop.fs.s3a.secret.key", os.environ["STREAM_S3_SECRET_KEY"])
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .config(
            "spark.hadoop.fs.s3a.aws.credentials.provider",
            "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
        )
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    messages = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", os.getenv("STREAM_KAFKA", "kafka:9092"))
        .option("subscribe", "crypto.trades")
        .option("startingOffsets", "earliest")
        .load()
    )
    query = (
        candles(messages)
        .writeStream.format("parquet")
        .outputMode("append")
        .option("path", os.environ["STREAM_OUTPUT"])
        .option("checkpointLocation", os.environ["STREAM_CHECKPOINT"])
        .partitionBy("dt", "hour")
        .trigger(processingTime="10 seconds")
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
