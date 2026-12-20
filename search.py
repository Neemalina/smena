"""The SQL predicates for both catalogs use bound values."""
from rules import Problem, number, choice
from catalog import MODES


def listing(db, user, kind, params):
    vacancy = kind == "vacancies"
    low = "t.salary_min" if vacancy else "t.salary"
    high = "t.salary_max" if vacancy else "t.salary"
    where, args = [], []
    if params.get("mine") == "1":
        where.append("t.owner_id=?")
        args.append(user["id"])
    query = params.get("q", "").strip()
    if len(query) > 160:
        raise Problem(422, "Сократите запрос до 160 символов.")
    column = "company" if vacancy else "skills"
    haystack = f"lower(t.title || ' ' || t.description || ' ' || t.{column})"
    for word in query.casefold().split():
        word = word.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        where.append(haystack + " LIKE ? ESCAPE '!'")
        args.append("%" + word + "%")
    minimum = params.get("min", "")
    maximum = params.get("max", "")
    if minimum:
        minimum = number(minimum, "Зарплата от")
        where.append(low + ">=?")
        args.append(minimum)
    if maximum:
        maximum = number(maximum, "Зарплата до")
        where.append(high + "<=?")
        args.append(maximum)
    if minimum != "" and maximum != "" and minimum > maximum:
        raise Problem(422, "Зарплата от превышает верхнюю границу.")
    if vacancy and params.get("mode"):
        where.append("t.work_mode=?")
        args.append(choice(params["mode"], MODES, "Формат"))
    orders = {"new": "t.created_at DESC,t.id DESC",
              "asc": low + " ASC,t.id DESC", "desc": low + " DESC,t.id DESC"}
    sort = choice(params.get("sort", "new"), tuple(orders), "Сортировка")
    sql = f"SELECT t.*,u.name AS author FROM {kind} t JOIN users u ON u.id=t.owner_id"
    if where:
        sql += " WHERE " + " AND ".join(where)
    return db.all(sql + " ORDER BY " + orders[sort], args)
