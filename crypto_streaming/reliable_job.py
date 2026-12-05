"""Consume Kafka in micro-batches and persist deduplicated minute aggregates."""

import os
from urllib.parse import quote

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DecimalType
from reliable_sink import initialize, write_events
from stream_job import SCHEMA


def main():
    dsn = (
        "postgresql://stream:"
        + quote(os.environ["STREAM_DB_PASSWORD"], safe="")
        + "@stream-db:5432/stream"
    )
    initialize(dsn)
    spark = (
        SparkSession.builder.appName("reliable-stream")
        .config("spark.sql.session.timeZone", "UTC")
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
    stream = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", "kafka:9092")
        .option("subscribe", "crypto.trades")
        .option("startingOffsets", "earliest")
        .option("maxOffsetsPerTrigger", "5000")
        .load()
    )
    parsed = (
        stream.select(F.from_json(F.col("value").cast("string"), SCHEMA).alias("v"))
        .select("v.*")
        .select(
            "symbol",
            "trade_id",
            "trade_time_ms",
            F.col("price").cast(DecimalType(28, 8)).alias("price"),
            F.col("quantity").cast(DecimalType(28, 8)).alias("quantity"),
        )
        .where(
            "symbol IS NOT NULL AND trade_id IS NOT NULL AND trade_time_ms IS NOT NULL AND price > 0 AND quantity > 0"
        )
    )

    def save(batch, batch_id):
        count, windows = write_events(dsn, batch.toLocalIterator())
        print(f"batch={batch_id} inserted={count} updated_windows={windows}", flush=True)

    query = (
        parsed.writeStream.foreachBatch(save)
        .option("checkpointLocation", "s3a://stream-demo/reliable-checkpoint")
        .trigger(processingTime="10 seconds")
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
