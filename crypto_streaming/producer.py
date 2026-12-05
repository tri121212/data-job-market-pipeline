"""Publish public trade events to Kafka."""

import argparse
import asyncio
import json
import logging
import os

from confluent_kafka import Producer
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

LOG = logging.getLogger(__name__)
URL = "wss://stream.binance.com:9443/ws/btcusdt@trade"
TOPIC = "crypto.trades"


def parse_trade(raw):
    event = json.loads(raw)
    if event.get("e") != "trade":
        return None
    return {
        "symbol": event["s"],
        "trade_id": event["t"],
        "event_time_ms": event["E"],
        "trade_time_ms": event["T"],
        "price": event["p"],
        "quantity": event["q"],
        "buyer_is_maker": event["m"],
    }


async def run(limit):
    producer = Producer(
        {
            "bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP", "localhost:19092"),
            "enable.idempotence": True,
        }
    )
    sent = 0
    errors = []

    def delivery_callback(error, message):
        if error:
            errors.append(str(error))
            LOG.error("delivery_failed: %s", error)
        else:
            LOG.info(
                "delivered topic=%s partition=%s offset=%s",
                message.topic(),
                message.partition(),
                message.offset(),
            )

    try:
        while True:
            try:
                async with connect(os.getenv("TRADE_STREAM_URL", URL), close_timeout=2) as socket:
                    async for raw in socket:
                        trade = parse_trade(raw)
                        if trade is None:
                            continue
                        while True:
                            try:
                                producer.produce(
                                    TOPIC,
                                    key=trade["symbol"].encode(),
                                    value=json.dumps(trade).encode(),
                                    on_delivery=delivery_callback,
                                )
                                break
                            except BufferError:
                                producer.poll(1)
                        producer.poll(0)
                        if errors:
                            raise RuntimeError(f"delivery_failed={errors[0]}")
                        sent += 1
                        if limit and sent >= limit:
                            return
            except (ConnectionClosed, OSError, TimeoutError) as error:
                LOG.warning("websocket_disconnected: %s; reconnecting", error)
                await asyncio.sleep(5)
    finally:
        remaining = producer.flush(30)
        if remaining or errors:
            raise RuntimeError(f"undelivered_messages={remaining} delivery_errors={len(errors)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit", type=int, default=0, help="Stop after this many events; 0 runs continuously"
    )
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be nonnegative")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(run(args.limit))


if __name__ == "__main__":
    main()
