"""Arkusze CKE: the tutor browses the corpus of original tasks and assigns them (tutor only)."""
from __future__ import annotations

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app import cke
from app.auth import require_tutor
from app.db import get_db
from app.routes.worksheets import find_student, student_choices
from app.services import cke_practice
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
FORMAT_LABELS = {
    "choice": "zamknięte", "true_false": "prawda/fałsz", "matching": "dopasowanie",
    "open": "otwarte", "proof": "dowód",
}


def _render(request: Request, template: str, **context) -> HTMLResponse:
    return templates.TemplateResponse(request, f"cke/{template}", {"formats": FORMAT_LABELS, **context})


def _filtered(exam: str, category: str, task_type: str, fmt: str) -> list[cke.CkeTask]:
    corpus = cke.load_corpus()
    return [
        task for task in corpus.tasks()
        if (not exam or task.exam == exam) and (not category or task.category == category)
        and (not task_type or task_type in task.types) and (not fmt or task.format == fmt)
    ]


@router.get("/cke", response_class=HTMLResponse)
def index(request: Request, db: Db, egzamin: str = "", kategoria: str = "", typ: str = "",
          format: str = "", przypisano: int = -1):
    corpus = cke.load_corpus()
    taxonomy = cke.load_taxonomy()
    tasks = _filtered(egzamin, kategoria, typ, format)
    return _render(
        request, "index.html", exams=list(corpus.exams.values()), taxonomy=taxonomy, tasks=tasks,
        students=student_choices(db), selected={"egzamin": egzamin, "kategoria": kategoria,
                                                "typ": typ, "format": format},
        categories={c.id: c.title for c in taxonomy.categories},
        types={t.id: t.title for t in taxonomy.types}, assigned=przypisano,
        sheets=[(exam, sum(t.points for t in exam.tasks)) for exam in corpus.exams.values()],
    )


@router.get("/cke/zadanie/{exam}/{number}", response_class=HTMLResponse)
def detail(request: Request, db: Db, exam: str, number: str, przypisano: int = -1):
    task = cke_practice.find_task(f"{exam}/{number}")
    if task is None:
        raise HTTPException(status_code=404, detail="Nie ma takiego zadania.")
    taxonomy = cke.load_taxonomy()
    category = taxonomy.category(task.category)
    snapshot = cke_practice.snapshot(task)
    return _render(
        request, "task.html", task=task, title=cke_practice.task_title(task),
        category=category.title if category else task.category,
        types=[t.title for t in (taxonomy.type(i) for i in task.types) if t],
        students=student_choices(db), assigned=przypisano,
        checked_by=("self" if snapshot["answer"]["kind"] in ("self_check", "proof") else "auto"),
        similar=cke_practice.similar_family(task),
    )


@router.post("/cke/przypisz")
def assign(db: Db, uczen: str = Form(""), egzamin: str = Form(""), caly: str = Form(""),
           zadania: Annotated[list[str] | None, Form()] = None, wroc: str = Form("/cke")):
    """Assign the ticked tasks, or the whole sheet when `caly` is set, to a student."""
    student = find_student(db, uczen)
    if student is None:
        raise HTTPException(status_code=400, detail="Wybierz ucznia.")
    exam = cke_practice.find_exam(egzamin)
    if exam is None:
        raise HTTPException(status_code=400, detail="Nie ma takiego arkusza.")
    refs = [] if caly else list(dict.fromkeys(zadania or []))
    if not caly and not refs:
        raise HTTPException(status_code=400, detail="Zaznacz zadania do przypisania.")
    valid = {task.ref for task in exam.tasks}
    if any(ref not in valid for ref in refs):
        raise HTTPException(status_code=400, detail="Nieprawidłowe zadanie.")
    added = cke_practice.assign(db, student["id"], exam.exam, refs)
    target = wroc if wroc.startswith("/cke") and "//" not in wroc and "\\" not in wroc else "/cke"
    separator = "&" if "?" in target else "?"
    return RedirectResponse(f"{target}{separator}przypisano={added}", status_code=303)
