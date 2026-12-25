"""Общее для всех скриптов: подключение к DuckDB и чтение исходных файлов из HDFS."""

import json
import os
from pathlib import Path

import duckdb
import fsspec

DB = "data/warehouse.duckdb"
MODEL = "data/model"
TOPIC = "reviews"
KAFKA = os.environ.get("KAFKA", "kafka:9092")
ASPECTS = json.loads(Path("data/aspects.json").read_text())  # 16 тем, на которые жалуются покупатели


def connect(path=":memory:"):
    """База DuckDB, в которой файлы из HDFS видны как таблица source."""
    db = duckdb.connect(path)
    db.register_filesystem(fsspec.filesystem("webhdfs", host=os.environ.get("HDFS", "namenode"), port=9870))
    db.execute("""
        create temp view source as
        select md5(user_id || '|' || r.parent_asin || '|' || timestamp) as id,
               epoch_ms(timestamp)::date as day,
               rating::tinyint as rating,
               r.title || '. ' || replace(text, '<br />', ' ') as text,
               p.title as product,
               coalesce(nullif(regexp_extract(concat_ws(' ', categories[2], categories[3]),
                                              'Nintendo|PlayStation|Xbox|PC|Mac'), ''), 'Другое') as platform,
               case when list_contains(categories, 'Games') then 'Игры'
                    when list_contains(categories, 'Accessories') then 'Аксессуары'
                    when list_contains(categories, 'Consoles') then 'Консоли'
                    else 'Другое' end as kind
        from read_json('webhdfs:///reviews.jsonl.gz', format = 'newline_delimited', columns = {
                 user_id: 'VARCHAR', parent_asin: 'VARCHAR', timestamp: 'BIGINT', rating: 'DOUBLE',
                 title: 'VARCHAR', text: 'VARCHAR'}) r
        left join read_json('webhdfs:///products.jsonl.gz', format = 'newline_delimited', columns = {
                 parent_asin: 'VARCHAR', title: 'VARCHAR', categories: 'VARCHAR[]'}) p using (parent_asin)""")
    return db
