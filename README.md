# Аналитика рейтингов видеоигр с помощью Big Data

Курсовая работа по дисциплине «Технологии хранения больших данных». Отвечает на два вопроса: **как покупатели оценивают
видеоигры** и **на что они жалуются, когда оценка низкая**. Данные — 4,6 млн отзывов из набора
[Amazon Reviews 2023](https://amazon-reviews-2023.github.io/), категория Video Games.

Готовый дашборд: https://videogame-ratings.bigness.dev

```
                 ┌─ load.py: отзывы до 2023 года ────────────────────────┐
файлы ─→ HDFS ───┼─ train.py: разметка → модель ──────┐                  ├─→ DuckDB ─→ Superset
                 └─ producer.py: отзывы 2023 года ─→ Kafka ─→ consumer.py ┘
```

| Файл | Что делает |
|---|---|
| `src/common.py` | читает файлы из HDFS как таблицу DuckDB |
| `src/label.py` | получает от языковой модели разметку: на что жалуется автор отзыва |
| `src/train.py` | обучает DistilBERT на этой разметке средствами Hugging Face Trainer |
| `src/load.py` | загружает историю, отзывы до 2023 года, в DuckDB |
| `src/producer.py` | отправляет отзывы 2023 года в Kafka |
| `src/consumer.py` | находит жалобы в отзывах из Kafka и записывает результат в DuckDB |
| `src/dashboard.py` | создаёт дашборд в Superset |

## Посмотреть дашборд

База с готовым результатом лежит в репозитории, поэтому достаточно одной команды; дашборд откроется на
http://localhost:8088.

```sh
podman-compose up -d --build dashboard
```

## Повторить всё с начала

Нужны Podman с podman-compose (или Docker) и около 8 ГБ памяти. Без видеокарты обучение и обработка потока идут долго.

```sh
mkdir -p data/raw
U=https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw
curl -o data/raw/reviews.jsonl.gz $U/review_categories/Video_Games.jsonl.gz
curl -o data/raw/products.jsonl.gz $U/meta_categories/meta_Video_Games.jsonl.gz

podman-compose up -d --build
podman-compose exec namenode hdfs dfs -put /raw/reviews.jsonl.gz /raw/products.jsonl.gz /
podman-compose run --rm app python src/load.py
podman-compose run --rm app python src/train.py
podman-compose run --rm app python src/producer.py
podman-compose run --rm app python src/consumer.py      # ждёт новые отзывы; остановить — Ctrl+C
```

Разметка (`data/labels.jsonl`) получена заранее: модель hy4flash прочитала 20 000 отзывов до 2022 года. Её
инструкция была длиннее, чем в `src/label.py`: она спрашивала ещё и о похвале, которая здесь не используется.
