"""Vacancy and résumé operations; identifiers come from this fixed map."""
from rules import Problem, field, choice, number, found, role
from samples import now

KINDS = {"vacancies": "employer", "resumes": "candidate"}
MODES = ("Гибрид", "Офис", "Удалённо")


def detail(db, kind, key):
    return found(db.one(f"SELECT t.*,u.name AS author FROM {kind} t "
                        "JOIN users u ON u.id=t.owner_id WHERE t.id=?", (key,)))


