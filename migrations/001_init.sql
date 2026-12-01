-- matma schema v1. Every v1 table lives here; later features must not need a new migration.
CREATE TABLE student (
    id              INTEGER PRIMARY KEY,
    name            TEXT    NOT NULL,                 -- first name or nickname only
    school          TEXT    NOT NULL DEFAULT 'lo'     CHECK (school IN ('lo', 'technikum')),
    grade           INTEGER CHECK (grade BETWEEN 1 AND 5),
    scope           TEXT    NOT NULL DEFAULT 'basic'  CHECK (scope IN ('basic', 'extended')),
    paths           TEXT    NOT NULL DEFAULT '[]',    -- JSON list of path ids
    current_chapter TEXT,                             -- chapter id within one of the paths
    notes           TEXT    NOT NULL DEFAULT '',
    link_token      TEXT    UNIQUE,                   -- NULL = student link disabled
    created_at      TEXT    NOT NULL,                 -- ISO 8601 UTC
    archived_at     TEXT
);

CREATE TABLE skill_status (
    student_id INTEGER NOT NULL REFERENCES student(id) ON DELETE CASCADE,
    skill_id   TEXT    NOT NULL,
    status     TEXT    NOT NULL CHECK (status IN ('unknown', 'gap', 'learning', 'ok')),
    note       TEXT    NOT NULL DEFAULT '',
    updated_at TEXT    NOT NULL,
    PRIMARY KEY (student_id, skill_id)
);

CREATE TABLE skill_event (
    id         INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES student(id) ON DELETE CASCADE,
    skill_id   TEXT    NOT NULL,
    old_status TEXT,
    new_status TEXT    NOT NULL,
    source     TEXT    NOT NULL DEFAULT 'tutor' CHECK (source IN ('tutor', 'suggestion')),
    at         TEXT    NOT NULL
);
CREATE INDEX skill_event_student_at ON skill_event (student_id, at);

CREATE TABLE worksheet (
    id         INTEGER PRIMARY KEY,
    title      TEXT    NOT NULL,
    student_id INTEGER REFERENCES student(id) ON DELETE SET NULL,
    spec       TEXT    NOT NULL,              -- JSON: the generation request
    items      TEXT    NOT NULL,              -- JSON: list of Problem snapshots (variant A)
    items_b    TEXT,                          -- JSON: variant B snapshots, NULL until created
    created_at TEXT    NOT NULL
);

CREATE TABLE attempt (
    id           INTEGER PRIMARY KEY,
    student_id   INTEGER NOT NULL REFERENCES student(id) ON DELETE CASCADE,
    worksheet_id INTEGER REFERENCES worksheet(id) ON DELETE SET NULL,
    variant      TEXT    CHECK (variant IN ('A', 'B')),
    item_index   INTEGER,
    problem      TEXT    NOT NULL,            -- JSON Problem snapshot
    answer_raw   TEXT    NOT NULL,
    correct      INTEGER NOT NULL CHECK (correct IN (0, 1)),
    mistake_id   TEXT,
    hints_used   INTEGER NOT NULL DEFAULT 0,
    at           TEXT    NOT NULL
);
CREATE INDEX attempt_student_at ON attempt (student_id, at);

CREATE TABLE suggestion_dismissal (
    student_id   INTEGER NOT NULL REFERENCES student(id) ON DELETE CASCADE,
    skill_id     TEXT    NOT NULL,
    suggested    TEXT    NOT NULL CHECK (suggested IN ('gap', 'ok')),
    dismissed_at TEXT    NOT NULL,
    PRIMARY KEY (student_id, skill_id, suggested)
);
