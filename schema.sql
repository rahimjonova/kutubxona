-- Fakultet kutubxonasi axborot tizimi: ma'lumotlar bazasi sxemasi
DROP TABLE IF EXISTS loans;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    full_name     TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('admin', 'student')),
    student_id    INTEGER REFERENCES students(id)
);

CREATE TABLE students (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT NOT NULL,
    group_name  TEXT NOT NULL,
    card_number TEXT NOT NULL UNIQUE,
    phone       TEXT,
    created_at  TEXT NOT NULL DEFAULT (date('now'))
);

CREATE TABLE books (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT    NOT NULL,
    author       TEXT    NOT NULL,
    year         INTEGER,
    category     TEXT    NOT NULL DEFAULT 'Umumiy',
    isbn         TEXT,
    total_copies INTEGER NOT NULL CHECK (total_copies >= 0),
    available    INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE loans (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL REFERENCES books(id),
    student_id  INTEGER NOT NULL REFERENCES students(id),
    issued_on   TEXT    NOT NULL,
    due_on      TEXT    NOT NULL,
    returned_on TEXT
);

CREATE INDEX idx_loans_active ON loans(returned_on);
