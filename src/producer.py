"""Источник потока: отправляет в Kafka отзывы 2023 года по порядку, как будто они приходят сейчас."""

import json

from confluent_kafka import Producer

from common import KAFKA, TOPIC, connect

result = connect().execute("""
    select distinct on (day, id) id, day::varchar as day, platform, kind, product, rating, text
    from source where day >= '2023-01-01' order by day, id""")
columns = [c[0] for c in result.description]
producer = Producer({"bootstrap.servers": KAFKA})
sent = 0
while rows := result.fetchmany(1000):
    for row in rows:
        producer.produce(TOPIC, json.dumps(dict(zip(columns, row))))
    producer.flush()
    sent += len(rows)
print(f"отправлено отзывов: {sent}")
