# Скрипты: загрузка, обучение, Kafka
FROM docker.io/library/python:3.12-slim AS app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
COPY src src
COPY data/aspects.json data/labels.jsonl data/

# Дашборд: Superset с готовой базой; он создаётся при сборке, поэтому образ сразу готов к работе
FROM docker.io/apache/superset:6.1.0 AS dashboard
USER root
RUN uv pip install --python /app/.venv/bin/python --no-cache duckdb==1.5.6 duckdb-engine==0.17.0
COPY superset_config.py /app/pythonpath/
COPY src/dashboard.py /tmp/
COPY --chmod=755 data/warehouse.duckdb /data/
USER superset
RUN superset db upgrade && superset init && python /tmp/dashboard.py
# SITE_SOCKET задаёт сервер, на котором опубликован дашборд; без него дашборд отвечает на порту 8088
CMD ["sh", "-c", "exec gunicorn --bind ${SITE_SOCKET:+unix:}${SITE_SOCKET:-0.0.0.0:8088} --worker-class gthread --threads 8 --timeout 120 'superset.app:create_app()'"]
