-- Original CKE tasks: assignments by the tutor, timed sheet sittings and attempt links.

CREATE TABLE cke_assignment (
    id         INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES student(id) ON DELETE CASCADE,
    exam       TEXT    NOT NULL,
    task_ref   TEXT,                              -- NULL = the whole sheet
    created_at TEXT    NOT NULL
);
CREATE INDEX cke_assignment_student ON cke_assignment (student_id);

CREATE TABLE cke_sitting (
    id          INTEGER PRIMARY KEY,
    student_id  INTEGER NOT NULL REFERENCES student(id) ON DELETE CASCADE,
    exam        TEXT    NOT NULL,
    started_at  TEXT    NOT NULL,                 -- ISO 8601 UTC
    deadline_at TEXT    NOT NULL,
    finished_at TEXT
);
CREATE INDEX cke_sitting_student ON cke_sitting (student_id);

ALTER TABLE attempt ADD COLUMN cke_ref TEXT;      -- `<exam>/<number>` of an original task
ALTER TABLE attempt ADD COLUMN sitting_id INTEGER REFERENCES cke_sitting(id) ON DELETE SET NULL;
