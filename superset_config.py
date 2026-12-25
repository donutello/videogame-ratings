import os
import secrets

from flask import redirect, request
from superset.utils.log import StdOutEventLogger

SECRET_KEY = os.environ.get("SUPERSET_SECRET_KEY") or secrets.token_hex(32)
PUBLIC_ROLE_LIKE = "Gamma"  # дашборд открывается без входа
BABEL_DEFAULT_LOCALE = "ru"
LANGUAGES = {"ru": {"flag": "ru", "name": "Русский"}}
ENABLE_PROXY_FIX = True
EVENT_LOGGER = StdOutEventLogger()  # журнал посещений не пишется в SQLite: параллельные записи её блокируют


def FLASK_APP_MUTATOR(app):
    @app.before_request
    def open_dashboard():
        if request.path == "/":
            return redirect("/superset/dashboard/ratings/?standalone=1")
