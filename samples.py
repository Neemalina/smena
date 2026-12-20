"""Fictional, read-only examples for a fresh database."""
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seed(db):
    account = db.one(
        "INSERT INTO users (email,name,role,password_hash) VALUES (?,?,?,?) "
        "ON CONFLICT(email) DO NOTHING RETURNING id",
        ("catalog@examples.invalid", "Редакция каталога", "employer", "!"))
    if not account:
        return
    jobs = [
        ("Инженер по тестированию", "Линия", 95000, 145000, "Гибрид",
         "Проверять веб-сервисы, составлять тест-кейсы и описывать ошибки. "
         "Пригодятся SQL и опыт работы с инструментами разработчика."),
        ("Продуктовый дизайнер", "Форма", 120000, 180000, "Удалённо",
         "Проектировать интерфейсы сервиса, проверять гипотезы на интервью "
         "и поддерживать библиотеку компонентов в Figma."),
        ("Аналитик данных", "Бюро Сигнал", 100000, 155000, "Офис",
         "Готовить витрины в SQL, изучать воронку продукта и объяснять "
         "результаты экспериментов команде."),
        ("Python-разработчик", "Студия Контур", 140000, 195000, "Гибрид",
         "Разрабатывать API на Python, оптимизировать запросы PostgreSQL "
         "и участвовать в обсуждении архитектуры сервиса.")]
    for title, company, low, high, mode, description in jobs:
        db.run("INSERT INTO vacancies (title,company,salary_min,salary_max,"
               "work_mode,description,owner_id,created_at) VALUES (?,?,?,?,?,?,?,?)",
               (title, company, low, high, mode, description, account["id"], now()))
