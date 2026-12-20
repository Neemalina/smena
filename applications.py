from catalog import detail
from rules import Problem, role, number, choice, found
from samples import now
from storage import IntegrityError

STATUSES = ("На рассмотрении", "Приглашение", "Отказ")
JOINED = (
    "SELECT a.*,v.title AS vacancy,v.company,r.title AS resume,u.name AS candidate "
    "FROM applications a JOIN vacancies v ON v.id=a.vacancy_id "
    "JOIN resumes r ON r.id=a.resume_id JOIN users u ON u.id=r.owner_id ")


def inbox(db, user):
    owner = "v.owner_id" if user["role"] == "employer" else "r.owner_id"
    return db.all(JOINED + f"WHERE {owner}=? ORDER BY a.id DESC", (user["id"],))


def apply(db, user, data):
    role(user, "candidate")
    vacancy = number(data.get("vacancy_id"), "Вакансия", 1)
    resume = number(data.get("resume_id"), "Резюме", 1)
    detail(db, "vacancies", vacancy)
    if detail(db, "resumes", resume)["owner_id"] != user["id"]:
        raise Problem(403, "Выберите своё резюме.")
    try:
        return db.one("INSERT INTO applications (vacancy_id,resume_id,created_at) "
                      "VALUES (?,?,?) RETURNING *", (vacancy, resume, now()))
    except IntegrityError:
        raise Problem(409, "Отклик с этим резюме уже был отправлен или запись удалена.")


def decide(db, user, key, data):
    role(user, "employer")
    status = choice(data.get("status"), STATUSES, "Статус")
    row = found(db.one("SELECT v.owner_id FROM applications a JOIN vacancies v "
                       "ON v.id=a.vacancy_id WHERE a.id=?", (key,)))
    if row["owner_id"] != user["id"]:
        raise Problem(403, "Отклик относится к вакансии другого работодателя.")
    return found(db.one("UPDATE applications SET status=? WHERE id=? RETURNING *",
                        (status, key)))
