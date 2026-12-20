CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('candidate', 'employer')),
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS vacancies (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    description TEXT NOT NULL,
    salary_min INTEGER NOT NULL CHECK (salary_min >= 0),
    salary_max INTEGER NOT NULL CHECK (salary_max >= salary_min),
    work_mode TEXT NOT NULL CHECK (work_mode IN ('Офис','Гибрид','Удалённо')),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resumes (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    skills TEXT NOT NULL,
    description TEXT NOT NULL,
    salary INTEGER NOT NULL CHECK (salary >= 0),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    vacancy_id INTEGER NOT NULL REFERENCES vacancies(id) ON DELETE CASCADE,
    resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'На рассмотрении'
        CHECK (status IN ('На рассмотрении','Приглашение','Отказ')),
    created_at TEXT NOT NULL,
    UNIQUE (vacancy_id, resume_id)
);
CREATE INDEX IF NOT EXISTS vacancy_owner ON vacancies(owner_id);
CREATE INDEX IF NOT EXISTS resume_owner ON resumes(owner_id);
CREATE INDEX IF NOT EXISTS application_resume ON applications(resume_id);
CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires_at);
