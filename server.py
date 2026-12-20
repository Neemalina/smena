"""Run with python server.py; all application data is served through /api/."""
import json
import logging
import os
import re
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, urlsplit
from wsgiref.simple_server import make_server, WSGIServer

import applications
import auth
import catalog
from rules import Problem
from search import listing
from storage import database, initialize

WEB = Path(__file__).with_name("web")
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}
COOKIE = "; Path=/; HttpOnly; SameSite=Lax"
if os.getenv("COOKIE_SECURE") == "1":
    COOKIE += "; Secure"


def body(env):
    if env.get("CONTENT_TYPE", "").split(";")[0] != "application/json":
        raise Problem(415, "Ожидается JSON.")
    try:
        size = int(env.get("CONTENT_LENGTH") or "0")
        if not 0 < size <= 50000:
            raise Problem(413, "Недопустимый размер запроса.")
        data = json.loads(env["wsgi.input"].read(size))
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (ValueError, UnicodeError):
        raise Problem(400, "Некорректный JSON.")


def api(env, db, headers):
    path, method = env["PATH_INFO"], env["REQUEST_METHOD"]
    cookies = SimpleCookie()
    try:
        cookies.load(env.get("HTTP_COOKIE", ""))
    except CookieError:
        cookies.clear()
    token = cookies["sid"].value if "sid" in cookies else ""
    if method not in ("GET", "POST", "PUT", "DELETE", "PATCH"):
        raise Problem(405, "Метод не поддерживается.")
    data = {}
    if method != "GET":
        origin = env.get("HTTP_ORIGIN")
        if origin and urlsplit(origin).netloc != env.get("HTTP_HOST"):
            raise Problem(403, "Источник запроса не совпадает с адресом приложения.")
        data = body(env)
    if method == "POST" and path in ("/api/register", "/api/login"):
        user = auth.register(db, data) if path.endswith("register") else auth.login(db, data)
        sid = auth.session(db, user)
        if token:
            db.run("DELETE FROM sessions WHERE token_hash=?", (auth.digest(token),))
        headers.append(("Set-Cookie", f"sid={sid}; Max-Age={auth.TTL}" + COOKIE))
        return (201 if path.endswith("register") else 200), user
    user = auth.current(db, token)
    if path == "/api/me" and method == "GET":
        return 200, user
    if path == "/api/logout" and method == "POST":
        db.run("DELETE FROM sessions WHERE token_hash=?", (auth.digest(token),))
        headers.append(("Set-Cookie", "sid=; Max-Age=0" + COOKIE))
        return 200, {"ok": True}
    match = re.fullmatch(r"/api/(vacancies|resumes|applications)(?:/([1-9][0-9]{0,8}))?", path)
    if not match:
        raise Problem(404, "Адрес не найден.")
    kind = match[1]
    key = int(match[2]) if match[2] else None
    if kind == "applications":
        if key is None and method == "GET":
            return 200, applications.inbox(db, user)
        if key is None and method == "POST":
            return 201, applications.apply(db, user, data)
        if key and method == "PATCH":
            return 200, applications.decide(db, user, key, data)
    elif method == "GET":
        if key:
            return 200, catalog.detail(db, kind, key)
        params = {k: v[0] for k, v in parse_qs(env["QUERY_STRING"]).items()}
        return 200, listing(db, user, kind, params)
    elif (key is None and method == "POST") or (key and method in ("PUT", "DELETE")):
        result = catalog.change(db, user, method, kind, key, data)
        return (201 if method == "POST" else 200), result
    raise Problem(405, "Метод не поддерживается для этого адреса.")


def app(env, start_response):
    path = env["PATH_INFO"]
    headers = [("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")]
    if path in ASSETS and env["REQUEST_METHOD"] == "GET":
        name, mime = ASSETS[path]
        payload = (WEB / name).read_bytes()
        status = 200
    else:
        mime = "application/json"
        try:
            with database() as db:
                if path == "/health" and env["REQUEST_METHOD"] == "GET":
                    status, result = 200, db.one("SELECT 1 AS ok")
                else:
                    status, result = api(env, db, headers)
        except Problem as exc:
            status, result = exc.status, {"error": str(exc)}
        except Exception:
            logging.exception("Request failed")
            status, result = 500, {"error": "Ошибка сервера."}
        payload = json.dumps(result, ensure_ascii=False).encode()
    headers += [("Content-Type", mime + "; charset=utf-8"), ("Content-Length", str(len(payload)))]
    start_response(f"{status} {HTTPStatus(status).phrase}", headers)
    return [payload]


class ThreadedServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == "__main__":
    initialize()
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    with make_server(host, port, app, server_class=ThreadedServer) as server:
        print(f"Открыта вакансия: http://{host}:{port}", flush=True)
        server.serve_forever()
