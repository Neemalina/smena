"""HTTP acceptance tests. Each test starts with its own empty SQLite file."""
import http.cookiejar
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from urllib.parse import urlencode
from wsgiref.simple_server import make_server, WSGIRequestHandler

from server import app, ThreadedServer
from storage import initialize, database


class Quiet(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        pass


class Client:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method, path, data=None):
        raw = None if method == "GET" else json.dumps(data or {}).encode()
        req = urllib.request.Request(self.base + "/api/" + path, data=raw,
                                     method=method, headers={"Content-Type": "application/json"})
        try:
            resp = self.opener.open(req)
        except urllib.error.HTTPError as error:
            resp = error
        with resp:
            return resp.status, json.load(resp)


JOB = dict(title="Python-инженер", company="Полюс", description="Проверка API и отчётов",
           salary_min=100000, salary_max=150000, work_mode="Офис")
CV = dict(title="Инженер QA", skills="SQL, Python", salary=125000,
          description="Проверка сервисов и написание тестов.")


class Acceptance(unittest.TestCase):
    def setUp(self):
        if os.getenv("PGHOST"):
            self.skipTest("Тесты изолированы в SQLite. Уберите PGHOST для запуска.")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = os.environ.get("JOB_DB")
        self.addCleanup(self.restore_env, old)
        os.environ["JOB_DB"] = str(Path(tmp.name) / "test.sqlite3")
        initialize()
        server = make_server("127.0.0.1", 0, app, server_class=ThreadedServer,
                             handler_class=Quiet)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"
        self.emp = self.signup("hr", "employer")
        self.cand = self.signup("cv", "candidate")

    @staticmethod
    def restore_env(old):
        if old is None:
            os.environ.pop("JOB_DB", None)
        else:
            os.environ["JOB_DB"] = old

    def signup(self, name, role):
        client = Client(self.base)
        status, _ = client.call("POST", "register", self.account(name, role))
        self.assertEqual(status, 201)
        return client

    @staticmethod
    def account(name, role):
        return dict(name=name, role=role, email=name + "@demo.test", password="Example-pass7")

    def create(self, client, kind, data):
        status, result = client.call("POST", kind, data)
        self.assertEqual(status, 201, result)
        return result["id"]

    def test_auth_cycle(self):
        guest = Client(self.base)
        for path in ["vacancies", "resumes", "applications", "me"]:
            self.assertEqual(guest.call("GET", path)[0], 401)
        self.assertEqual(self.emp.call("POST", "logout")[0], 200)
        self.assertEqual(self.emp.call("GET", "me")[0], 401)
        info = self.account("hr", "employer")
        self.assertEqual(guest.call("POST", "login", dict(info, password="Incorrect!"))[0], 401)
        self.assertEqual(guest.call("POST", "login", info)[1]["role"], "employer")
        self.assertEqual(guest.call("POST", "register", info)[0], 409)
        with database() as db:
            encoded = db.one("SELECT password_hash FROM users WHERE email=?", (info["email"],))
        self.assertNotIn(info["password"], encoded["password_hash"])

    def test_registration_validation(self):
        guest = Client(self.base)
        for bad in [dict(email="x"), dict(password="x"), dict(role="owner"), dict(name=" ")]:
            data = dict(self.account("new", "candidate"), **bad)
            self.assertEqual(guest.call("POST", "register", data)[0], 422)

    def test_vacancy_crud(self):
        key = self.create(self.emp, "vacancies", JOB)
        path = f"vacancies/{key}"
        self.assertEqual(self.cand.call("GET", path)[1]["company"], "Полюс")
        self.assertEqual(self.emp.call("PUT", path, dict(JOB, title="QA Lead"))[1]["title"], "QA Lead")
        self.assertEqual(self.emp.call("DELETE", path)[0], 200)
        self.assertEqual(self.emp.call("GET", path)[0], 404)

    def test_owner_and_role(self):
        other = self.signup("hr2", "employer")
        key = self.create(self.emp, "vacancies", JOB)
        for client in (other, self.cand):
            self.assertEqual(client.call("PUT", f"vacancies/{key}", JOB)[0], 403)
            self.assertEqual(client.call("DELETE", f"vacancies/{key}")[0], 403)
        self.assertEqual(self.cand.call("POST", "vacancies", JOB)[0], 403)
        self.assertEqual(self.emp.call("POST", "resumes", CV)[0], 403)

    def test_range_overlap(self):
        key = self.create(self.emp, "vacancies", JOB)
        for low, high, expected in [(140000,180000,True), (150000,150000,True),
                                    (150001,180000,False), (0,0,False)]:
            q = urlencode(dict(q="ПОЛЮС", min=low, max=high))
            ids = [r["id"] for r in self.cand.call("GET", "vacancies?" + q)[1]]
            self.assertEqual(key in ids, expected, (low, high))

    def test_combined_search_and_sort(self):
        self.create(self.emp, "vacancies", JOB)
        self.create(self.emp, "vacancies", dict(JOB, salary_min=90000))
        for order, amounts in [("asc", [90000,100000]), ("desc", [100000,90000])]:
            q = urlencode(dict(q="пОлЮс оТчЁтОв", mode="Офис", sort=order))
            rows = self.cand.call("GET", "vacancies?" + q)[1]
            self.assertEqual([r["salary_min"] for r in rows], amounts)
        for text in ["%", "_", "несуществующееслово"]:
            self.assertEqual(self.emp.call("GET", "vacancies?" + urlencode({"q":text}))[1], [])

    def test_pay_validation(self):
        for bad in [dict(salary_min=-1), dict(salary_max=99), dict(salary_min=True),
                    dict(salary_min=12.3), dict(title=""), dict(work_mode="X")]:
            self.assertEqual(self.emp.call("POST", "vacancies", dict(JOB, **bad))[0], 422)
        for q in ["min=10&max=0", "min=-1", "sort=unknown"]:
            self.assertEqual(self.emp.call("GET", "vacancies?" + q)[0], 422)

    def test_resume_crud_search(self):
        key = self.create(self.cand, "resumes", CV)
        path = f"resumes/{key}"
        self.assertEqual(self.emp.call("GET", path)[1]["skills"], CV["skills"])
        q = urlencode(dict(q="sql ИНЖЕНЕР", min=125000, max=125000))
        self.assertEqual(self.emp.call("GET", "resumes?" + q)[1][0]["id"], key)
        other = self.signup("other", "candidate")
        self.assertEqual(other.call("PUT", path, CV)[0], 403)
        self.assertEqual(other.call("GET", "resumes?mine=1")[1], [])
        self.assertEqual(self.cand.call("PUT", path, dict(CV, salary=130000))[1]["salary"],130000)
        self.assertEqual(self.cand.call("DELETE", path)[0], 200)
        self.assertEqual(self.emp.call("GET", path)[0], 404)

    def test_application_lifecycle(self):
        job = self.create(self.emp, "vacancies", JOB)
        cv = self.create(self.cand, "resumes", CV)
        data = dict(vacancy_id=job, resume_id=cv)
        key = self.create(self.cand, "applications", data)
        self.assertEqual(self.cand.call("POST", "applications", data)[0], 409)
        self.assertEqual(self.emp.call("GET", "applications")[1][0]["status"], "На рассмотрении")
        path = f"applications/{key}"
        self.assertEqual(self.cand.call("PATCH", path, dict(status="Отказ"))[0], 403)
        self.assertEqual(self.emp.call("PATCH", path, dict(status="x"))[0], 422)
        self.assertEqual(self.emp.call("PATCH", path, dict(status="Приглашение"))[0], 200)
        self.assertEqual(self.cand.call("GET", "applications")[1][0]["status"], "Приглашение")
        self.emp.call("DELETE", f"vacancies/{job}")
        self.assertEqual(self.cand.call("GET", "applications")[1], [])

    def test_private_inbox(self):
        job = self.create(self.emp, "vacancies", JOB)
        cv = self.create(self.cand, "resumes", CV)
        data = dict(vacancy_id=job, resume_id=cv)
        other = self.signup("other", "candidate")
        self.assertEqual(other.call("POST", "applications", data)[0], 403)
        key = self.create(self.cand, "applications", data)
        other_hr = self.signup("other_hr", "employer")
        self.assertEqual(other_hr.call("GET", "applications")[1], [])
        self.assertEqual(other_hr.call("PATCH", f"applications/{key}", dict(status="Отказ"))[0],403)
        self.cand.call("DELETE", f"resumes/{cv}")
        self.assertEqual(self.emp.call("GET", "applications")[1], [])

    def test_initialize_preserves_records(self):
        key = self.create(self.emp, "vacancies", JOB)
        initialize()
        status, rows = self.emp.call("GET", "vacancies")
        self.assertEqual(status, 200)
        self.assertEqual(len(rows), 5)
        self.assertIn(key, [r["id"] for r in rows])
