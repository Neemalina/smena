"""Vacancy and résumé operations; identifiers come from this fixed map."""
from rules import Problem, field, choice, number, found, role
from samples import now

KINDS = {"vacancies": "employer", "resumes": "candidate"}
MODES = ("Гибрид", "Офис", "Удалённо")


def fields(kind, data):
    values = {"title": field(data, "title", "Название", 120),
              "description": field(data, "description", "Описание", 4000, 10)}
    if kind == "resumes":
        values["skills"] = field(data, "skills", "Навыки", 350)
        values["salary"] = number(data.get("salary"), "Желаемая зарплата")
    else:
        values["company"] = field(data, "company", "Компания", 100)
        values["work_mode"] = choice(data.get("work_mode"), MODES, "Формат работы")
        values["salary_min"] = number(data.get("salary_min"), "Зарплата от")
        values["salary_max"] = number(data.get("salary_max"), "Зарплата до")
        if values["salary_max"] < values["salary_min"]:
            raise Problem(422, "Верхняя граница зарплаты ниже нижней.")
    return values


def detail(db, kind, key):
    return found(db.one(f"SELECT t.*,u.name AS author FROM {kind} t "
                        "JOIN users u ON u.id=t.owner_id WHERE t.id=?", (key,)))


def change(db, user, method, kind, key, data):
    role(user, KINDS[kind])
    if key is not None and detail(db, kind, key)["owner_id"] != user["id"]:
        raise Problem(403, "Изменять запись может только её автор.")
    if method == "DELETE":
        db.run(f"DELETE FROM {kind} WHERE id=? AND owner_id=?", (key, user["id"]))
        return {"deleted": key}
    values = fields(kind, data)
    if method == "POST":
        values.update(owner_id=user["id"], created_at=now())
        columns = ",".join(values)
        marks = ",".join("?" for _ in values)
        key = db.one(f"INSERT INTO {kind} ({columns}) VALUES ({marks}) RETURNING id",
                     tuple(values.values()))["id"]
    else:
        setters = ",".join(k + "=?" for k in values)
        db.run(f"UPDATE {kind} SET {setters} WHERE id=? AND owner_id=?",
               (*values.values(), key, user["id"]))
    return detail(db, kind, key)
