"""Password verification and revocable browser sessions."""
import hashlib
import hmac
import re
import secrets
import time

from rules import Problem, field, choice
from storage import IntegrityError

TTL = 8 * 60 * 60
ROLES = ("candidate", "employer")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000).hex()


def credentials(data):
    email = field(data, "email", "Электронная почта", 240).casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise Problem(422, "Проверьте адрес электронной почты.")
    password = data.get("password")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise Problem(422, "Длина пароля — от 8 до 128 символов.")
    return email, password


def register(db, data):
    email, password = credentials(data)
    name = field(data, "name", "Имя", 80)
    role = choice(data.get("role"), ROLES, "Роль")
    salt = secrets.token_bytes(16)
    encoded = salt.hex() + ":" + derive(password, salt)
    try:
        return db.one("INSERT INTO users(email,name,role,password_hash) "
                      "VALUES (?,?,?,?) RETURNING id,name,role",
                      (email, name, role, encoded))
    except IntegrityError:
        raise Problem(409, "Аккаунт с таким адресом уже существует.")


def login(db, data):
    email, password = credentials(data)
    user = db.one("SELECT * FROM users WHERE email=?", (email,))
    encoded = (user or {}).get("password_hash", "!")
    if ":" in encoded:
        salt, expected = encoded.split(":", 1)
        if hmac.compare_digest(expected, derive(password, bytes.fromhex(salt))):
            return {k: user[k] for k in ("id", "name", "role")}
    raise Problem(401, "Неверная почта или пароль.")


def session(db, user):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.run("DELETE FROM sessions WHERE expires_at<=?", (now,))
    db.run("INSERT INTO sessions VALUES (?,?,?)", (digest(token), user["id"], now + TTL))
    return token


def current(db, token):
    user = db.one("SELECT u.id,u.name,u.role FROM users u JOIN sessions s "
                  "ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?",
                  (digest(token), int(time.time())))
    if not user:
        raise Problem(401, "Для доступа войдите в аккаунт.")
    return user
