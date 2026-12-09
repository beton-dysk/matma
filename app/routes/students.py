"""Students: profiles, the skill checklist, student links and JSON export (tutor only)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from datetime import UTC, datetime, tzinfo
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Form, HTTPException, Path, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response

from app import content as curriculum
from app.auth import new_link_token, require_tutor
from app.db import get_db
from app.generator import checker, core, mistakes
from app.generator.answers import COMPOSITE_KINDS
from app.services import profile as bayes
from app.services import photo_grading, results, skills, worksheets
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

SCHOOLS = {"lo": "LO", "technikum": "technikum"}
SCOPES = {"basic": "podstawowy", "extended": "rozszerzony"}
SOURCES = {"tutor": "korepetytor", "suggestion": "sugestia"}
GRADES = ("1", "2", "3", "4", "5")
NAME_LIMIT = 60
NOTES_LIMIT = 5000
SKILL_NOTE_LIMIT = 500


def _local_zone() -> tzinfo:
    try:
        return ZoneInfo("Europe/Warsaw")
    except ZoneInfoNotFoundError:  # no time zone database, e.g. Windows without tzdata
        return UTC


LOCAL_ZONE = _local_zone()


def format_date(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(LOCAL_ZONE).strftime("%d.%m.%Y")


def format_datetime(value: str) -> str:
    zone = " UTC" if LOCAL_ZONE is UTC else ""
    return datetime.fromisoformat(value).astimezone(LOCAL_ZONE).strftime("%d.%m.%Y %H:%M") + zone


POLISH_ALPHABET = "aąbcćdeęfghijklłmnńoópqrsśtuvwxyzźż"
# Letters move to a private-use range in alphabet order; digits and spaces stay before them.
_POLISH_ORDER = str.maketrans({letter: chr(0xE000 + i) for i, letter in enumerate(POLISH_ALPHABET)})


def polish_sort_key(text: str) -> str:
    return text.casefold().translate(_POLISH_ORDER)


def plural(count: int, one: str, few: str, many: str) -> str:
    """The Polish noun form that goes with ``count``."""
    if count == 1:
        return one
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return few
    return many


Db = Annotated[sqlite3.Connection, Depends(get_db)]
StudentId = Annotated[int, Path(ge=1, le=2**63 - 1)]


def find_student(student_id: StudentId, db: Db) -> sqlite3.Row:
    row = db.execute("SELECT * FROM student WHERE id = ?", (student_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Nie ma takiego ucznia.")
    return row


Student = Annotated[sqlite3.Row, Depends(find_student)]


def _render(request: Request, template: str, status_code: int = 200, **context) -> HTMLResponse:
    context.update(
        content=curriculum.load_content(),
        icons=skills.STATUS_ICONS,
        labels=skills.STATUS_LABELS,
        schools=SCHOOLS,
        scopes=SCOPES,
        sources=SOURCES,
        date=format_date,
        datetime=format_datetime,
        plural=plural,
    )
    return templates.TemplateResponse(
        request, f"students/{template}", context, status_code=status_code
    )


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


# --- list ------------------------------------------------------------------------------------


@router.get("/uczniowie", response_class=HTMLResponse)
def index(request: Request, db: Db, archiwum: bool = False):
    content = curriculum.load_content()
    condition = "IS NOT NULL" if archiwum else "IS NULL"
    rows = db.execute(f"SELECT * FROM student WHERE archived_at {condition}").fetchall()
    students = []
    for row in sorted(rows, key=lambda r: (polish_sort_key(r["name"]), r["id"])):
        states = skills.get_states(db, row["id"])
        path_ids = skills.student_path_ids(row)
        in_scope = skills.path_skills(content, path_ids, row["scope"] == "extended")
        students.append({
            "row": row,
            "total": len(in_scope),
            "ok": sum(1 for s in in_scope if s in states and states[s].status == "ok"),
            "gaps": sum(1 for s, state in states.items()
                        if s in content.skills and state.status == "gap"),
        })
    return _render(request, "list.html", students=students, archived=archiwum)


# --- create and edit -------------------------------------------------------------------------


def student_form(
    name: str = Form(""),
    school: str = Form("lo"),
    grade: str = Form(""),
    scope: str = Form("basic"),
    paths: list[str] = Form([]),
    current_chapter: str = Form(""),
    notes: str = Form(""),
) -> dict:
    return {
        "name": name.strip(),
        "school": school,
        "grade": grade,
        "scope": scope,
        "paths": list(dict.fromkeys(paths)),
        "current_chapter": current_chapter,
        "notes": notes.replace("\r\n", "\n").strip(),
    }


StudentForm = Annotated[dict, Depends(student_form)]


def _validate(values: dict) -> list[str]:
    content = curriculum.load_content()
    errors = []
    if not values["name"]:
        errors.append("Podaj imię lub pseudonim.")
    elif len(values["name"]) > NAME_LIMIT:
        errors.append(f"Imię może mieć najwyżej {NAME_LIMIT} znaków.")
    if values["school"] not in SCHOOLS:
        errors.append("Wybierz szkołę: LO lub technikum.")
    if values["grade"] and values["grade"] not in GRADES:
        errors.append("Klasa musi być liczbą od 1 do 5.")
    if values["scope"] not in SCOPES:
        errors.append("Wybierz zakres: podstawowy lub rozszerzony.")
    if not values["paths"]:
        errors.append("Wybierz co najmniej jedną ścieżkę nauki.")
    elif any(p not in content.paths for p in values["paths"]):
        errors.append("Wybrano nieznaną ścieżkę nauki.")
    chapter = values["current_chapter"]
    chosen = skills.student_paths(content, values["paths"])
    if chapter and not any(c.id == chapter for path in chosen for c in path.chapters):
        errors.append("Bieżący dział musi pochodzić z wybranych ścieżek.")
    if len(values["notes"]) > NOTES_LIMIT:
        errors.append(f"Notatki mogą mieć najwyżej {NOTES_LIMIT} znaków.")
    return errors


def _columns(values: dict) -> tuple:
    """Values of name, school, grade, scope, paths, current_chapter, notes."""
    return (
        values["name"],
        values["school"],
        int(values["grade"]) if values["grade"] else None,
        values["scope"],
        json.dumps(values["paths"]),
        values["current_chapter"] or None,
        values["notes"],
    )


def _form_page(request: Request, values: dict, student: sqlite3.Row | None = None,
               errors: list[str] | None = None) -> HTMLResponse:
    chosen = skills.student_paths(curriculum.load_content(), values["paths"])
    return _render(
        request, "form.html", status_code=422 if errors else 200,
        values=values, student=student, errors=errors or [], chosen=chosen, grades=GRADES,
        name_limit=NAME_LIMIT, notes_limit=NOTES_LIMIT,
    )


@router.get("/uczniowie/nowy", response_class=HTMLResponse)
def new_form(request: Request):
    values = {"name": "", "school": "lo", "grade": "", "scope": "basic", "paths": [],
              "current_chapter": "", "notes": ""}
    return _form_page(request, values)


@router.post("/uczniowie/nowy", response_class=HTMLResponse)
def create(request: Request, db: Db, values: StudentForm):
    if errors := _validate(values):
        return _form_page(request, values, errors=errors)
    with db:
        student_id = db.execute(
            "INSERT INTO student (name, school, grade, scope, paths, current_chapter, notes, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (*_columns(values), skills.utc_now()),
        ).lastrowid
    return _redirect(f"/uczniowie/{student_id}")


@router.get("/uczniowie/rozdzialy", response_class=HTMLResponse)
def chapter_options(request: Request, paths: Annotated[list[str], Query()] = [],
                    current_chapter: str = ""):
    """The options of the current chapter select for the checked paths (htmx fragment)."""
    chosen = skills.student_paths(curriculum.load_content(), paths)
    return _render(request, "_chapter_options.html", chosen=chosen,
                   values={"current_chapter": current_chapter})


@router.get("/uczniowie/{student_id}/edytuj", response_class=HTMLResponse)
def edit_form(request: Request, student: Student):
    values = {
        "name": student["name"],
        "school": student["school"],
        "grade": str(student["grade"] or ""),
        "scope": student["scope"],
        "paths": skills.student_path_ids(student),
        "current_chapter": student["current_chapter"] or "",
        "notes": student["notes"],
    }
    return _form_page(request, values, student)


@router.post("/uczniowie/{student_id}/edytuj", response_class=HTMLResponse)
def update(request: Request, db: Db, student: Student, values: StudentForm):
    if errors := _validate(values):
        return _form_page(request, values, student, errors)
    with db:
        db.execute(
            "UPDATE student SET name = ?, school = ?, grade = ?, scope = ?, paths = ?, "
            "current_chapter = ?, notes = ? WHERE id = ?",
            (*_columns(values), student["id"]),
        )
    return _redirect(f"/uczniowie/{student['id']}")


# --- archive and delete ----------------------------------------------------------------------


@router.post("/uczniowie/{student_id}/archiwizuj")
def archive(db: Db, student: Student):
    with db:
        db.execute("UPDATE student SET archived_at = ? WHERE id = ? AND archived_at IS NULL",
                   (skills.utc_now(), student["id"]))
    return _redirect(f"/uczniowie/{student['id']}")


@router.post("/uczniowie/{student_id}/przywroc")
def unarchive(db: Db, student: Student):
    with db:
        db.execute("UPDATE student SET archived_at = NULL WHERE id = ?", (student["id"],))
    return _redirect(f"/uczniowie/{student['id']}")


@router.get("/uczniowie/{student_id}/usun", response_class=HTMLResponse)
def confirm_delete(request: Request, db: Db, student: Student):
    counts = {
        table: db.execute(f"SELECT COUNT(*) FROM {table} WHERE student_id = ?",
                          (student["id"],)).fetchone()[0]
        for table in ("skill_status", "skill_event", "worksheet", "attempt")
    }
    return _render(request, "delete.html", student=student, counts=counts)


@router.post("/uczniowie/{student_id}/usun")
def delete(request: Request, db: Db, student: Student):
    with db:
        # The schema would only unassign worksheets; deleting a student removes all their data.
        # Everything else goes with the student row (ON DELETE CASCADE).
        db.execute("DELETE FROM worksheet WHERE student_id = ?", (student["id"],))
        db.execute("DELETE FROM student WHERE id = ?", (student["id"],))
    photo_grading.delete_student_photos(request.app.state.settings.data_dir, student["id"])
    return _redirect("/uczniowie")


# --- student page ----------------------------------------------------------------------------


def _student_page(request: Request, student: sqlite3.Row, tab: str, **context) -> HTMLResponse:
    content = curriculum.load_content()
    path_ids = skills.student_path_ids(student)
    current = next(
        (c for path in skills.student_paths(content, path_ids) for c in path.chapters
         if c.id == student["current_chapter"]),
        None,
    )
    token = student["link_token"]
    # Always https: the public hosts are served over TLS, which ends before the app.
    link = f"https://{request.url.netloc}/u/{token}" if token else None
    return _render(request, f"{tab}.html", student=student, tab=tab, current_chapter=current,
                   link=link, **context)


@router.get("/uczniowie/{student_id}", response_class=HTMLResponse)
def checklist(request: Request, db: Db, student: Student, sciezka: str = "",
              nieopanowane: bool = False, rozszerzone: bool = False):
    content = curriculum.load_content()
    paths = skills.student_paths(content, skills.student_path_ids(student))
    selected = next((p for p in paths if p.id == sciezka), None)
    if selected is None:
        # Default to the path of the current chapter.
        selected = next(
            (p for p in paths if any(c.id == student["current_chapter"] for c in p.chapters)),
            paths[0] if paths else None,
        )
    include_extended = student["scope"] == "extended" or rozszerzone
    states = skills.get_states(db, student["id"])
    chapters = []
    if selected:
        statuses = {s: state.status for s, state in states.items()}
        for progress in skills.chapter_progress(content, statuses, selected, include_extended):
            shown = [s for s in progress.skill_ids
                     if not (nieopanowane and statuses.get(s) == "ok")]
            if shown:
                chapters.append((progress, shown))
    chapter_ids = [progress.chapter.id for progress, _ in chapters]
    current = student["current_chapter"]
    open_chapter = current if current in chapter_ids else next(iter(chapter_ids), None)
    return _student_page(
        request, student, "skills", paths=paths, selected=selected, chapters=chapters,
        open_chapter=open_chapter, states=states, default_state=skills.SkillState(),
        unmastered=nieopanowane, show_extended=rozszerzone,
        include_extended=include_extended, note_limit=SKILL_NOTE_LIMIT,
    )


@router.get("/uczniowie/{student_id}/luki", response_class=HTMLResponse)
def gaps(request: Request, db: Db, student: Student):
    content = curriculum.load_content()
    statuses = {s: state.status for s, state in skills.get_states(db, student["id"]).items()}
    # A gap marked in an extended skill makes the extended skills relevant for this student.
    include_extended = student["scope"] == "extended" or any(
        status == "gap" and s in content.skills and content.skills[s].scope == "extended"
        for s, status in statuses.items()
    )
    ranking = skills.gap_impact(content, statuses, skills.student_path_ids(student),
                                include_extended)
    return _student_page(request, student, "gaps", gaps=ranking, statuses=statuses)


@router.get("/uczniowie/{student_id}/dalej", response_class=HTMLResponse)
def upcoming(request: Request, db: Db, student: Student):
    statuses = {s: state.status for s, state in skills.get_states(db, student["id"]).items()}
    items = skills.next_skills(
        curriculum.load_content(), statuses, skills.student_path_ids(student),
        student["current_chapter"], student["scope"] == "extended",
    )
    return _student_page(request, student, "next", items=items, statuses=statuses)


@router.get("/uczniowie/{student_id}/profil", response_class=HTMLResponse)
def profile_tab(request: Request, db: Db, student: Student):
    content = curriculum.load_content()
    found = bayes.student_profile(db, content, student["id"])
    areas = {area.id: area for area in content.areas}
    groups: dict[str, list[bayes.SkillProfile]] = {}
    for item in found.skills.values():
        if item.evidence:
            groups.setdefault(content.skills[item.skill_id].area, []).append(item)
    details = [
        (areas[area_id], sorted(groups[area_id], key=lambda i: (i.mastery, i.skill_id)))
        for area_id in areas if area_id in groups
    ]
    return _student_page(
        request, student, "profile", profile=found, details=details,
        generator_categories={c.category_id for c in found.categories},
        skill_category=worksheets.category_of_skill,
        min_attempts=bayes.MIN_CATEGORY_ATTEMPTS,
    )


@router.get("/uczniowie/{student_id}/historia", response_class=HTMLResponse)
def history(request: Request, db: Db, student: Student):
    return _student_page(request, student, "history",
                         events=skills.get_events(db, student["id"]))


# --- results and suggestions -----------------------------------------------------------------


def _photo_view(photo: dict, data_dir: Path, student_id: int, attempt_id: int) -> dict:
    """What the tutor sees of a photo-graded attempt: the grading, the override and the picture."""
    core.load_families()
    earned, total = photo_grading.effective_points(photo)
    grading = photo["photo"]
    override = photo.get("override") if isinstance(photo.get("override"), dict) else None
    return {
        "grading": grading,
        "earned": earned,
        "total": total,
        "override": override,
        "has_photo": photo_grading.has_photo(data_dir, student_id, attempt_id),
        "mistakes": [mistakes.MISTAKES[m].label_pl for m in grading.get("mistake_ids") or ()
                     if m in mistakes.MISTAKES],
        "skills": [curriculum.load_content().skills[s].name for s in grading.get("failed_skills") or ()
                   if s in curriculum.load_content().skills],
    }


def _attempt_view(row: sqlite3.Row, data_dir: Path) -> dict:
    problem = json.loads(row["problem"])
    family = worksheets.snapshot_family(problem)
    title = family.title if family else worksheets.snapshot_family_id(problem) or worksheets.FALLBACK_TITLE
    mistake = mistakes.MISTAKES.get(row["mistake_id"])
    view = {
        "row": row,
        "title": title,
        "statement": problem["statement"],
        "mistake": mistake.label_pl if mistake else None,
        "composite": None,
        "photo": None,
    }
    answer = problem.get("answer") or {}
    if (photo := photo_grading.parse_raw(row["answer_raw"])) is not None:
        view["photo"] = _photo_view(photo, data_dir, row["student_id"], row["id"])
    elif answer.get("kind") in COMPOSITE_KINDS:
        result = checker.check(answer, row["answer_raw"])
        if result.valid_input:
            view["composite"] = {
                "kind": answer["kind"],
                "earned": result.earned,
                "total": result.total,
                "criteria": [
                    {"text": item.message_pl, "points": item.points, "accepted": bool(item.earned)}
                    for item in result.items
                ] if answer["kind"] == "proof" else [],
                "reviewed": answer["kind"] == "proof" and '"tutor"' in row["answer_raw"],
            }
    return view


@router.get("/uczniowie/{student_id}/wyniki", response_class=HTMLResponse)
def results_tab(request: Request, db: Db, student: Student):
    known = curriculum.load_content().skills
    core.load_families()  # the families register their mistakes
    return _student_page(
        request, student, "results",
        suggestions=results.suggestions(db, student["id"], curriculum.load_content()),
        accuracy=results.accuracy(db, student["id"], known),
        attempts=[_attempt_view(row, request.app.state.settings.data_dir)
                  for row in results.recent_attempts(db, student["id"])],
        days=results.ACCURACY_DAYS,
    )


@router.post("/uczniowie/{student_id}/proby/{attempt_id}/ocena")
def review_proof_attempt(db: Db, student: Student, attempt_id: int,
                         kryterium: Annotated[list[int] | None, Form()] = None):
    """The tutor's verdict on a proof: which scoring criteria the solution meets."""
    if not results.review_proof(db, student["id"], attempt_id, kryterium or []):
        raise HTTPException(status_code=404, detail="Nie ma takiej próby.")
    return _redirect(f"/uczniowie/{student['id']}/wyniki")


@router.post("/uczniowie/{student_id}/proby/{attempt_id}/punkty")
def override_photo_points(db: Db, student: Student, attempt_id: int, punkty: Annotated[int, Form()],
                          uwaga: Annotated[str, Form()] = ""):
    """The tutor's points for a photo-graded attempt; they replace the model's in the profile."""
    if not photo_grading.override_points(db, student["id"], attempt_id, punkty, uwaga):
        raise HTTPException(status_code=404, detail="Nie ma takiej próby albo punktów spoza zakresu.")
    return _redirect(f"/uczniowie/{student['id']}/wyniki")


@router.get("/uczniowie/{student_id}/proby/{attempt_id}/zdjecie")
def attempt_photo(request: Request, student: Student, attempt_id: int):
    path = photo_grading.photo_path(request.app.state.settings.data_dir, student["id"], attempt_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Nie ma takiego zdjęcia.")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


def suggested_status(status: str = Form("")) -> str:
    if status not in results.SUGGESTED:
        raise HTTPException(status_code=422, detail="Nieznana sugestia.")
    return status


SuggestedStatus = Annotated[str, Depends(suggested_status)]


@router.post("/uczniowie/{student_id}/sugestie/{skill_id}/przyjmij")
def accept_suggestion(db: Db, student: Student, skill_id: SkillId, status: SuggestedStatus):
    results.accept(db, student["id"], curriculum.load_content(), skill_id, status)
    return _redirect(f"/uczniowie/{student['id']}/wyniki")


@router.post("/uczniowie/{student_id}/sugestie/{skill_id}/odrzuc")
def dismiss_suggestion(db: Db, student: Student, skill_id: SkillId, status: SuggestedStatus):
    results.dismiss(db, student["id"], curriculum.load_content(), skill_id, status)
    return _redirect(f"/uczniowie/{student['id']}/wyniki")


# --- checklist actions (htmx) ----------------------------------------------------------------


def known_skill(skill_id: str) -> str:
    if skill_id not in curriculum.load_content().skills:
        raise HTTPException(status_code=404, detail="Nie ma takiej umiejętności.")
    return skill_id


SkillId = Annotated[str, Depends(known_skill)]


def _row_update(request: Request, db: sqlite3.Connection, student: sqlite3.Row, skill_id: str,
                sciezka: str, rozszerzone: bool) -> HTMLResponse:
    """Out-of-band updates of a checklist row and of the counters of its chapter."""
    content = curriculum.load_content()
    progress = None
    if path := content.paths.get(sciezka):
        states = skills.get_states(db, student["id"])
        statuses = {s: state.status for s, state in states.items()}
        include_extended = student["scope"] == "extended" or rozszerzone
        progress = next(
            (p for p in skills.chapter_progress(content, statuses, path, include_extended)
             if skill_id in p.skill_ids),
            None,
        )
    return _render(
        request, "_row_response.html", skill_id=skill_id,
        state=skills.get_state(db, student["id"], skill_id), progress=progress,
    )


@router.post("/uczniowie/{student_id}/umiejetnosci/{skill_id}/nastepny",
             response_class=HTMLResponse)
def cycle(request: Request, db: Db, student: Student, skill_id: SkillId, sciezka: str = "",
          rozszerzone: bool = False):
    skills.cycle_status(db, student["id"], skill_id)
    return _row_update(request, db, student, skill_id, sciezka, rozszerzone)


@router.post("/uczniowie/{student_id}/umiejetnosci/{skill_id}/status",
             response_class=HTMLResponse)
def set_directly(request: Request, db: Db, student: Student, skill_id: SkillId,
                 status: str = Form(""), sciezka: str = "", rozszerzone: bool = False):
    if status not in skills.STATUSES:
        raise HTTPException(status_code=422, detail="Nieznany status.")
    skills.set_status(db, student["id"], skill_id, status)
    return _row_update(request, db, student, skill_id, sciezka, rozszerzone)


@router.post("/uczniowie/{student_id}/umiejetnosci/{skill_id}/notatka")
def save_note(db: Db, student: Student, skill_id: SkillId, note: str = Form("")):
    note = note.strip()
    if len(note) > SKILL_NOTE_LIMIT:
        raise HTTPException(status_code=422, detail="Notatka jest za długa.")
    skills.set_note(db, student["id"], skill_id, note)
    return Response(status_code=204)


# --- student link ----------------------------------------------------------------------------


def _set_link(db: sqlite3.Connection, student_id: int, token: str | None) -> RedirectResponse:
    with db:
        db.execute("UPDATE student SET link_token = ? WHERE id = ?", (token, student_id))
    return _redirect(f"/uczniowie/{student_id}")


@router.post("/uczniowie/{student_id}/link")
def generate_link(db: Db, student: Student):
    """Create a link; an existing one stops working."""
    return _set_link(db, student["id"], new_link_token())


@router.post("/uczniowie/{student_id}/link/wylacz")
def disable_link(db: Db, student: Student):
    return _set_link(db, student["id"], None)


# --- export ----------------------------------------------------------------------------------

# Table -> JSON columns that are exported as structures, not as strings.
EXPORT_TABLES = {
    "student": ("paths",),
    "skill_status": (),
    "skill_event": (),
    "worksheet": ("spec", "items", "items_b"),
    "attempt": ("problem",),
    "suggestion_dismissal": (),
}


def export_data(db: sqlite3.Connection, student_id: int | None = None) -> dict:
    """All data of one student, or of everybody (including unassigned worksheets).

    Link tokens are credentials, so only ``link_enabled`` is exported.
    """
    data: dict = {"exported_at": skills.utc_now()}
    for table, json_columns in EXPORT_TABLES.items():
        query = f"SELECT * FROM {table}"
        parameters: tuple = ()
        if student_id is not None:
            query += f" WHERE {'id' if table == 'student' else 'student_id'} = ?"
            parameters = (student_id,)
        records = []
        for row in db.execute(f"{query} ORDER BY rowid", parameters):
            record = dict(row)
            for column in json_columns:
                if record[column] is not None:
                    record[column] = json.loads(record[column])
            if table == "student":
                record["link_enabled"] = record.pop("link_token") is not None
            records.append(record)
        data[f"{table}es" if table.endswith("status") else f"{table}s"] = records
    return data


def _download(data: dict, filename: str) -> JSONResponse:
    return JSONResponse(data, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    })


@router.get("/uczniowie/{student_id}/eksport.json")
def export_student(db: Db, student: Student):
    return _download(export_data(db, student["id"]), f"matma-uczen-{student['id']}.json")


@router.get("/eksport.json")
def export_all(db: Db):
    return _download(export_data(db), "matma-eksport.json")
