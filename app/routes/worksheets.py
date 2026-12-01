"""Saved worksheets and A4 printing (tutor only)."""
from __future__ import annotations

import random
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.auth import require_tutor
from app.db import get_db
from app.routes.students import format_date, plural, polish_sort_key
from app.services import worksheets
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
WorksheetId = Annotated[int, Path(ge=1, le=2**63 - 1)]
Variant = Literal["A", "B"]
Space = Literal["small", "medium", "large"]
SPACE_LABELS = {"small": "mało", "medium": "średnio", "large": "dużo"}


def find_student(db: sqlite3.Connection, raw: str) -> sqlite3.Row | None:
    """The student of a form value: None when empty, 400 when there is no such student."""
    if not raw:
        return None
    row = None
    if raw.isascii() and raw.isdigit() and len(raw) <= 18:
        row = db.execute("SELECT * FROM student WHERE id = ?", (int(raw),)).fetchone()
    if row is None:
        raise HTTPException(status_code=400, detail="Nie ma takiego ucznia.")
    return row


def student_choices(db: sqlite3.Connection, keep: int | None = None) -> list[sqlite3.Row]:
    """Active students by name; ``keep`` stays in the list even when archived."""
    rows = db.execute(
        "SELECT * FROM student WHERE archived_at IS NULL OR id = ?", (keep,)
    ).fetchall()
    return sorted(rows, key=lambda row: (polish_sort_key(row["name"]), row["id"]))


def find_worksheet(worksheet_id: WorksheetId, db: Db) -> worksheets.Worksheet:
    worksheet = worksheets.load(db, worksheet_id)
    if worksheet is None:
        raise HTTPException(status_code=404, detail="Nie ma takiego zestawu.")
    return worksheet


Found = Annotated[worksheets.Worksheet, Depends(find_worksheet)]


def _render(request: Request, template: str, **context) -> HTMLResponse:
    context.update(date=format_date, plural=plural)
    return templates.TemplateResponse(request, f"worksheets/{template}", context)


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def _with_variant_b(db: sqlite3.Connection,
                    worksheet: worksheets.Worksheet) -> worksheets.Worksheet:
    try:
        return worksheets.ensure_variant_b(db, worksheet, random.SystemRandom())
    except worksheets.WorksheetError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/zestawy", response_class=HTMLResponse)
def index(request: Request, db: Db):
    return _render(request, "list.html", rows=worksheets.list_worksheets(db))


@router.get("/zestawy/{worksheet_id}", response_class=HTMLResponse)
def detail(request: Request, db: Db, worksheet: Found, wariant: Variant = "A",
           odpowiedzi: bool = False):
    items = worksheet.variant(wariant)
    if items is None:
        raise HTTPException(status_code=404, detail="Ten zestaw nie ma jeszcze wersji B.")
    students = student_choices(db, keep=worksheet.student_id)
    student = next((s for s in students if s["id"] == worksheet.student_id), None)
    return _render(
        request, "detail.html", worksheet=worksheet, items=items, variant=wariant,
        answers=odpowiedzi, students=students, student=student, spaces=SPACE_LABELS,
    )


@router.get("/zestawy/{worksheet_id}/druk", response_class=HTMLResponse)
def print_view(request: Request, db: Db, worksheet: Found, wariant: Variant = "A",
               klucz: bool = False, rozwiazania: bool = False, miejsce: Space = "medium"):
    if wariant == "B":
        worksheet = _with_variant_b(db, worksheet)
    student = None
    if worksheet.student_id is not None:
        student = db.execute(
            "SELECT name FROM student WHERE id = ?", (worksheet.student_id,)
        ).fetchone()
    return _render(
        request, "print.html", worksheet=worksheet, items=worksheet.variant(wariant),
        variant=wariant, key=klucz, solutions=rozwiazania, space=miejsce,
        first_name=student["name"].split()[0] if student and student["name"].split() else "",
    )


@router.post("/zestawy/{worksheet_id}/uczen")
def assign(db: Db, worksheet: Found, uczen: str = Form("")):
    student = find_student(db, uczen)
    worksheets.set_student(db, worksheet.id, student["id"] if student else None)
    return _redirect(f"/zestawy/{worksheet.id}")


@router.post("/zestawy/{worksheet_id}/wersja-b")
def create_variant_b(db: Db, worksheet: Found):
    _with_variant_b(db, worksheet)
    return _redirect(f"/zestawy/{worksheet.id}?wariant=B")


@router.post("/zestawy/{worksheet_id}/duplikuj")
def duplicate(db: Db, worksheet: Found):
    return _redirect(f"/zestawy/{worksheets.duplicate(db, worksheet.id)}")


@router.get("/zestawy/{worksheet_id}/usun", response_class=HTMLResponse)
def confirm_delete(request: Request, worksheet: Found):
    return _render(request, "delete.html", worksheet=worksheet)


@router.post("/zestawy/{worksheet_id}/usun")
def delete(db: Db, worksheet: Found):
    worksheets.delete(db, worksheet.id)
    return _redirect("/zestawy")
