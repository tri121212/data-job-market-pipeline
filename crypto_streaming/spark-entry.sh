#!/bin/sh
set -eu
exec /opt/spark/bin/spark-submit \
  --master 'local[2]' \
  --conf 'spark.driver.extraJavaOptions=-Divy.cache.dir=/tmp/ivy/cache -Divy.home=/tmp/ivy' \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3,org.apache.hadoop:hadoop-aws:3.3.4 \
  /app/stream_job.py
