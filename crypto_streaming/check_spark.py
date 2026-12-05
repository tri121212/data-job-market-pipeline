"""Exercise candle ordering and decimal aggregation with a local Spark session."""

import json
from decimal import Decimal

from pyspark.sql import SparkSession
from stream_job import candles


def main():
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("check-candles")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    events = [
        {
            "symbol": "TEST",
            "trade_id": 2,
            "trade_time_ms": 1796449210000,
            "price": "110",
            "quantity": "1",
        },
        {
            "symbol": "TEST",
            "trade_id": 1,
            "trade_time_ms": 1796449220000,
            "price": "100",
            "quantity": "2",
        },
        {
            "symbol": "TEST",
            "trade_id": 4,
            "trade_time_ms": 1796449230000,
            "price": "105",
            "quantity": "4",
        },
        {
            "symbol": "TEST",
            "trade_id": 3,
            "trade_time_ms": 1796449240000,
            "price": "90",
            "quantity": "3",
        },
        {
            "symbol": "TEST",
            "trade_id": 5,
            "trade_time_ms": 1796449250000,
            "price": "bad",
            "quantity": "1",
        },
    ]
    result = candles(spark.createDataFrame([(json.dumps(x),) for x in events], ["value"])).collect()
    assert len(result) == 1, result
    row = result[0]
    assert (row.open, row.high, row.low, row.close, row.volume, row.trades) == (
        Decimal(110),
        Decimal(110),
        Decimal(90),
        Decimal(90),
        Decimal(10),
        4,
    ), row
    print("candle_test=PASS open=110 high=110 low=90 close=90 volume=10 trades=4")
    spark.stop()


if __name__ == "__main__":
    main()
