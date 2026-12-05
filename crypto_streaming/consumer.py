"""Display Kafka trade events."""

import argparse
import json
import os
import uuid

from confluent_kafka import Consumer, KafkaException


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--from-beginning", action="store_true")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be nonnegative")
    consumer = Consumer(
        {
            "bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP", "localhost:19092"),
            "group.id": f"demo-{uuid.uuid4()}",
            "auto.offset.reset": "earliest" if args.from_beginning else "latest",
            "enable.auto.commit": False,
        }
    )
    consumer.subscribe(["crypto.trades"])
    count = 0
    try:
        while not args.limit or count < args.limit:
            msg = consumer.poll(1)
            if msg is None:
                continue
            if msg.error():
                raise KafkaException(msg.error())
            print(
                json.dumps(
                    {
                        "key": msg.key().decode() if msg.key() else None,
                        "partition": msg.partition(),
                        "offset": msg.offset(),
                        "value": json.loads(msg.value()),
                    }
                ),
                flush=True,
            )
            count += 1
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
