"""Пакетная загрузка: отзывы до 2023 года из HDFS в DuckDB, без повторов."""

from common import DB, connect

with connect(DB) as db:
    db.execute("""
        create or replace table reviews as
        select day, platform, kind, product, rating
        from (select distinct on (id) id, day, platform, kind, product, rating from source where day < '2023-01-01')
        order by product, day""")
    db.execute("create or replace table complaints as select *, '' as complaint from reviews limit 0")
    print(db.sql("select count(*) as reviews, min(day), max(day), avg(rating) from reviews"))
