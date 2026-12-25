"""Обработка потока: читает отзывы из Kafka, находит в них жалобы моделью и записывает результат в DuckDB."""

import json
import time

import duckdb
import pandas as pd
import torch
from confluent_kafka import Consumer
from transformers import pipeline

from common import DB, KAFKA, MODEL, TOPIC

COLUMNS = ["day", "platform", "kind", "product", "rating"]


def save(new_reviews, new_complaints):
    # Файл DuckDB нельзя писать, пока его читает дашборд, поэтому он открыт только на время записи; если занят — ждём.
    while True:
        try:
            with duckdb.connect(DB) as db:
                db.begin()
                db.execute("insert into reviews select * from new_reviews")
                db.execute("insert into complaints select * from new_complaints")
                db.commit()
            return
        except duckdb.IOException:
            time.sleep(0.2)


classify = pipeline("text-classification", MODEL, top_k=None, truncation=True, max_length=256, batch_size=64,
                    dtype=torch.bfloat16)
consumer = Consumer({"bootstrap.servers": KAFKA, "group.id": "classifier",
                     "auto.offset.reset": "earliest", "enable.auto.commit": False})
consumer.subscribe([TOPIC])
print("жду отзывы", flush=True)
total = 0
while True:
    batch = [json.loads(m.value()) for m in consumer.consume(1000, timeout=1) if not m.error()]
    if not batch:
        continue
    batch.sort(key=lambda r: len(r["text"]))  # отзывы похожей длины модель обрабатывает вместе быстрее
    found = classify([r["text"] for r in batch])
    reviews = pd.DataFrame(batch)[COLUMNS]
    complaints = pd.DataFrame([[r[c] for c in COLUMNS] + [label["label"]] for r, labels in zip(batch, found)
                               for label in labels if label["score"] > 0.5], columns=COLUMNS + ["complaint"])
    save(reviews, complaints)
    consumer.commit(asynchronous=False)  # только после записи: при сбое отзывы придут ещё раз, но не потеряются
    total += len(batch)
    print(f"обработано отзывов: {total}", flush=True)
