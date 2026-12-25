"""Создаёт в Superset дашборд: подключение к DuckDB, две таблицы, графики и их расположение."""

import json

from superset.app import create_app

REVIEWS, COMPLAINTS = "reviews", "complaints"
NAMES = {"product": "Товар", "platform": "Платформа", "kind": "Вид товара", "rating": "Оценка", "complaint": "Жалоба"}
COLORS = {"1": "#d62728", "2": "#ff9896", "3": "#c7c7c7", "4": "#98df8a", "5": "#2ca02c",
          "PC": "#1f77b4", "Nintendo": "#d62728", "PlayStation": "#9467bd", "Xbox": "#2ca02c", "Mac": "#8c564b",
          "Игры": "#2ca02c", "Консоли": "#1f77b4", "Аксессуары": "#ff7f0e", "Другое": "#7f7f7f"}


def metric(label, sql):
    return {"expressionType": "SQL", "sqlExpression": sql, "label": label}


def where(sql, clause="WHERE"):
    return {"clause": clause, "expressionType": "SQL", "sqlExpression": sql}


COUNT = metric("Отзывов", "count(*)")
RATING = metric("Средняя оценка", "avg(rating)")
LOW = metric("Доля оценок 1–2", "avg((rating <= 2)::int)")


def number(value, format):
    return "big_number_total", {"metric": value, "y_axis_format": format, "header_font_size": 0.4}


def by_year(kind, value, group=(), **extra):
    return f"echarts_timeseries_{kind}", {
        "x_axis": "day", "time_grain_sqla": "P1Y", "metrics": [value], "groupby": list(group), "row_limit": 10000,
        "x_axis_time_format": "%Y", "rich_tooltip": True, "show_legend": bool(group),
        "adhoc_filters": [where("day >= '2005-01-01'")], **extra}


def bars(x, value, group=(), **extra):
    return "echarts_timeseries_bar", {
        "x_axis": x, "metrics": [value], "groupby": list(group), "row_limit": 1000, "orientation": "horizontal",
        "x_axis_sort": value["label"], "x_axis_sort_asc": True, "show_legend": bool(group), "show_value": not group,
        "rich_tooltip": True, **extra}


GAMES = where("kind = 'Игры'")
DEVICES = where("kind in ('Аксессуары', 'Консоли')")
COMPLAINED = metric("Жалоб", "count(*)")

# Строки дашборда: высота и графики — (заголовок, таблица, график, ширина из 12)
ROWS = [
    (18, [("Всего отзывов", REVIEWS, number(COUNT, ",d"), 4),
          ("Средняя оценка", REVIEWS, number(RATING, ".2f"), 4),
          ("Доля низких оценок (1–2)", REVIEWS, number(LOW, ".1%"), 4)]),
    (50, [("Отзывы по годам и платформам", REVIEWS, by_year("bar", COUNT, ["platform"], stack="Stack"), 6),
          ("Средняя оценка по годам и видам товаров", REVIEWS,
           by_year("line", RATING, ["kind"], y_axis_format=".1f", truncateYAxis=True, y_axis_bounds=[3, 5]), 6)]),
    (62, [("Жалобы на игры, 2023 год", COMPLAINTS, bars("complaint", COMPLAINED, adhoc_filters=[GAMES]), 6),
          ("Жалобы на консоли и аксессуары, 2023 год", COMPLAINTS,
           bars("complaint", COMPLAINED, adhoc_filters=[DEVICES]), 6)]),
    (62, [("Средняя оценка игры в отзывах с жалобой", COMPLAINTS,
           bars("complaint", RATING, y_axis_format=".2f", adhoc_filters=[GAMES]), 6),
          ("Оценки по платформам", REVIEWS, bars("platform", COUNT, ["rating"], stack="Stack", contributionMode="row",
                                                 y_axis_format=".0%", x_axis_sort=None, sort_series_type="name",
                                                 sort_series_ascending=True), 6)]),
    (52, [("Игры с наибольшим числом отзывов", REVIEWS, ("table", {
        "query_mode": "aggregate", "groupby": ["product"], "metrics": [COUNT, RATING, LOW], "row_limit": 100,
        "timeseries_limit_metric": COUNT, "order_desc": True, "show_cell_bars": False,
        "adhoc_filters": [GAMES, where("count(*) > 4000", "HAVING")],
        "column_config": {"Отзывов": {"d3NumberFormat": ",d"}, "Средняя оценка": {"d3NumberFormat": ".2f"},
                          "Доля оценок 1–2": {"d3NumberFormat": ".0%"}}}), 12)]),
]

with create_app().app_context():
    from superset import db, security_manager
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice

    # Только чтение и без доступа к другим файлам: дашборд открыт всем.
    uri = "duckdb:////data/warehouse.duckdb?access_mode=read_only&enable_external_access=false"
    warehouse = Database(database_name="warehouse", sqlalchemy_uri=uri)
    tables = {name: SqlaTable(table_name=name, schema="main", database=warehouse) for name in (REVIEWS, COMPLAINTS)}
    db.session.add_all([warehouse, *tables.values()])
    db.session.flush()
    for table in tables.values():
        table.fetch_metadata()
        for column in table.columns:
            column.verbose_name = NAMES.get(column.column_name)

    layout = {"DASHBOARD_VERSION_KEY": "v2", "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
              "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]}}
    charts = []
    for height, row in ROWS:
        row_id = f"ROW-{len(charts)}"
        layout["GRID_ID"]["children"].append(row_id)
        layout[row_id] = {"type": "ROW", "id": row_id, "children": [], "parents": ["ROOT_ID", "GRID_ID"],
                          "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        for title, table, (viz, params), width in row:
            source = tables[table]
            params = {"viz_type": viz, "color_scheme": "d3Category10", "legendType": "plain",
                      "datasource": f"{source.id}__table", **params}
            chart = Slice(slice_name=title, viz_type=viz, datasource_type="table", datasource_id=source.id,
                          params=json.dumps(params))
            db.session.add(chart)
            db.session.flush()
            charts.append(chart)
            node = f"CHART-{chart.id}"
            layout[row_id]["children"].append(node)
            layout[node] = {
                "type": "CHART", "id": node, "children": [], "parents": ["ROOT_ID", "GRID_ID", row_id],
                "meta": {"chartId": chart.id, "width": width, "height": height, "sliceName": title}}
    db.session.add(Dashboard(dashboard_title="Аналитика рейтингов видеоигр", slug="ratings", published=True,
                             slices=charts, position_json=json.dumps(layout),
                             json_metadata=json.dumps({"color_scheme": "d3Category10", "label_colors": COLORS})))

    # Посетитель без входа видит все данные, но ничего не может изменить.
    public = security_manager.find_role("Public")
    public.permissions = [p for p in public.permissions if not p.permission.name.startswith(
        ("can_write", "can_add", "can_edit", "can_delete", "can_import", "can_sqllab", "can_execute"))]
    all_data = "all_datasource_access"
    public.permissions.append(security_manager.find_permission_view_menu(all_data, all_data))
    db.session.commit()
print(f"графиков: {len(charts)}")
