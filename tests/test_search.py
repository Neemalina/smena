"""Focused regression check, also runnable on the search feature branch."""
import sqlite3
import unittest

from search import listing
from storage import Store


class SalaryReview(unittest.TestCase):
    def test_partial_overlap(self):
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        conn.row_factory = sqlite3.Row
        db = Store(conn)
        db.run("CREATE TABLE users (id INTEGER, name TEXT)")
        db.run("CREATE TABLE vacancies (id INTEGER, owner_id INTEGER, title TEXT,"
               "company TEXT, description TEXT, salary_min INTEGER,"
               "salary_max INTEGER, created_at TEXT)")
        db.run("INSERT INTO users VALUES (1,'HR')")
        db.run("INSERT INTO vacancies VALUES (7,1,'QA','A','API',100000,150000,'2026-12-01')")
        rows = listing(db, {"id": 1}, "vacancies", {"min":"140000","max":"180000"})
        self.assertEqual([row["id"] for row in rows], [7],
                         "100000–150000 overlaps 140000–180000")
