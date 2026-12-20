"""Validation shared by all API handlers."""
import re


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def field(values, key, label, maximum=180, minimum=1):
    value = values.get(key)
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise Problem(422, f"{label}: введите от {minimum} до {maximum} символов.")
    return value.strip()


def number(value, label, lower=0):
    if (isinstance(value, bool) or not re.fullmatch(r"[0-9]{1,9}", str(value))
            or int(value) < lower):
        raise Problem(422, f"{label}: требуется целое число от {lower} до 999999999.")
    return int(value)


def choice(value, options, label):
    if value not in options:
        raise Problem(422, f"{label}: выберите значение из списка.")
    return value


def role(user, needed):
    if user["role"] != needed:
        raise Problem(403, "Ваша роль не позволяет выполнить операцию.")


def found(row):
    if row is None:
        raise Problem(404, "Запись не найдена.")
    return row
