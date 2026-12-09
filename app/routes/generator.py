"""Generator screen: pick a category or a task type, family and variant, preview problems and save them (tutor only).

The browser only holds generation keys; every key is validated and regenerated here.
"""
from __future__ import annotations

import random
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.datastructures import FormData

from app import cke
from app import content as curriculum
from app.auth import require_tutor
from app.db import get_db
from app.generator import core
from app.routes.students import format_date
from app.routes.worksheets import find_student, student_choices
from app.services import skills, worksheets
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
DEFAULT_COUNT = 3
EXAMPLE_SEED = 1


async def _form_data(request: Request) -> FormData:
    return await request.form()


Fields = Annotated[FormData, Depends(_form_data)]


def _render(request: Request, page: str, status_code: int = 200, **context) -> HTMLResponse:
    context.update(format_labels=worksheets.FORMAT_LABELS, variant_label=variant_label)
    return templates.TemplateResponse(
        request, f"generator/{page}", context, status_code=status_code
    )


@contextmanager
def _bad_request() -> Generator[None]:
    try:
        yield
    except worksheets.InvalidRequest as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


def variant_label(variant: str) -> str:
    """Variant names are Polish words in snake_case; show them as plain words."""
    return variant.replace("_", " ")


@lru_cache(maxsize=None)
def _example(family_id: str) -> dict | None:
    try:
        return core.generate(family_id, None, EXAMPLE_SEED).to_dict()
    except core.GenerationError:
        return None


def _problem_view(snapshot: dict) -> dict:
    return {
        "problem": snapshot,
        "key": worksheets.generation_key(snapshot),
        "title": worksheets.problem_title(snapshot),
    }


def _default_category(content, student, categories, counts: dict[str, int]) -> str:
    """The category of the student's current chapter, else the first one that has families."""
    ids = [category.id for category in categories]
    path = content.paths.get(worksheets.MATURA_PATH)
    if student and path:
        chapter = next((c for c in path.chapters if c.id == student["current_chapter"]), None)
        found = next(
            (worksheets.category_of_skill(s) for s in chapter.skills if s in content.skills), None
        ) if chapter else None
        if found in ids:
            return found
    return next((i for i in ids if counts[i]), ids[0] if ids else "")


# --- screen ----------------------------------------------------------------------------------


@router.get("/generator", response_class=HTMLResponse)
def index(request: Request, db: Db, uczen: str = "", kategoria: str = "", typ: str = "",
          umiejetnosc: str = ""):
    content = curriculum.load_content()
    student = find_student(db, uczen)
    categories = worksheets.matura_categories(content)
    counts = {c.id: len(worksheets.category_families(content, c.id)) for c in categories}
    types = cke.load_taxonomy().types
    type_counts = {t.id: len(worksheets.type_families(content, t.id)) for t in types}
    if kategoria and kategoria not in counts:
        raise HTTPException(status_code=400, detail="Nie ma takiej kategorii.")
    if typ and typ not in type_counts:
        raise HTTPException(status_code=400, detail="Nie ma takiego typu zadań.")
    focus = content.skills.get(umiejetnosc)
    focus_category = worksheets.category_of_skill(focus.id) if focus else None
    if umiejetnosc and (focus is None or (kategoria or focus_category) not in counts):
        raise HTTPException(status_code=400, detail="Nie ma takiej umiejętności.")
    if typ:  # a task type cuts across the categories
        category, found = "", worksheets.type_families(content, typ)
    else:
        category = kategoria or focus_category or _default_category(
            content, student, categories, counts
        )
        found = worksheets.category_families(content, category)
    # With a skill in focus (from the profile) the families that practise it come first.
    cards = [
        {"family": item, "example": _example(item.id),
         "focus": bool(focus and focus.id in (*item.main_skills, *item.sub_skills))}
        for item in found
    ]
    cards.sort(key=lambda card: not card["focus"])
    return _render(
        request, "index.html", students=student_choices(db, student["id"] if student else None),
        student=student, categories=categories, counts=counts, category=category, cards=cards,
        focus=focus, types=types, type_counts=type_counts, task_type=typ,
        default_count=DEFAULT_COUNT, max_count=worksheets.MAX_PER_FAMILY,
    )


# --- preview ---------------------------------------------------------------------------------


def _entry(fields: FormData, family_id: str) -> worksheets.Entry:
    item = worksheets.get_family(family_id)
    variant = str(fields.get(f"wariant:{family_id}", ""))
    if variant and variant not in item.variants:
        raise worksheets.InvalidRequest("To zadanie nie ma wybranego wariantu.")
    fmt = str(fields.get(f"format:{family_id}", item.formats[0]))
    if fmt not in item.formats:
        raise worksheets.InvalidRequest("To zadanie nie obsługuje wybranego formatu.")
    count = str(fields.get(f"count:{family_id}", DEFAULT_COUNT))
    if not (count.isascii() and count.isdigit() and len(count) <= 3
            and 1 <= int(count) <= worksheets.MAX_PER_FAMILY):
        raise worksheets.WorksheetError(
            f"{item.title}: liczba zadań musi być od 1 do {worksheets.MAX_PER_FAMILY}."
        )
    return worksheets.Entry(family_id, variant, fmt, int(count))


@router.post("/generator/podglad", response_class=HTMLResponse)
def preview(request: Request, db: Db, fields: Fields):
    student = find_student(db, str(fields.get("uczen", "")))
    error, items = "", []
    try:
        with _bad_request():
            entries = [_entry(fields, f) for f in dict.fromkeys(fields.getlist("rodzina"))]
        if not entries:
            raise worksheets.WorksheetError("Zaznacz co najmniej jedną rodzinę zadań.")
        if sum(entry.count for entry in entries) > worksheets.MAX_ITEMS:
            raise worksheets.WorksheetError(
                f"Zestaw może mieć najwyżej {worksheets.MAX_ITEMS} zadań."
            )
        snapshots = worksheets.generate_set(entries, random.SystemRandom())
        items = [_problem_view(snapshot) for snapshot in snapshots]
    except worksheets.WorksheetError as failure:
        # htmx swaps successful responses only, so what the tutor can fix is shown with 200.
        error = str(failure)
    return _render(
        request, "_preview.html", error=error, items=items, student=student,
        students=student_choices(db, student["id"] if student else None),
        default_title=f"Zestaw z {format_date(skills.utc_now())}",
        title_limit=worksheets.TITLE_LIMIT,
    )


@router.post("/generator/podglad/odswiez", response_class=HTMLResponse)
def refresh(request: Request, current: str = Form(""), key: list[str] = Form([])):
    """Replace one preview item: a new seed with the same settings (htmx fragment).

    ``current`` is the item to replace. ``key`` lists every item of the preview, so that the
    new problem repeats none of them.
    """
    if len(key) > worksheets.MAX_ITEMS:
        raise HTTPException(status_code=400, detail="Zestaw jest za długi.")
    error = ""
    with _bad_request():
        try:
            old = worksheets.problem_from_key(current)
        except worksheets.GenerationFailed as failure:
            raise HTTPException(status_code=422, detail=str(failure)) from failure
        try:
            shown = [old, *(worksheets.problem_from_key(k) for k in key if k != current)]
            problem = worksheets.new_problem(
                old["family_id"], old["variant"], old["format"], random.SystemRandom(),
                avoid={worksheets.signature(item) for item in shown},
            )
        except worksheets.GenerationFailed as failure:
            # Keep the item on the screen and say why it did not change.
            error, problem = str(failure), old
    return _render(request, "_item.html", item=_problem_view(problem), error=error)


@router.post("/generator/zapisz", response_class=HTMLResponse)
def save(request: Request, db: Db, fields: Fields):
    student = find_student(db, str(fields.get("uczen", "")))
    title = " ".join(str(fields.get("title", "")).split())
    keys = [str(key) for key in fields.getlist("key")]
    if len(keys) > worksheets.MAX_ITEMS or len(title) > worksheets.TITLE_LIMIT:
        raise HTTPException(status_code=400, detail="Zestaw lub jego tytuł jest za długi.")
    if not keys:
        return _render(request, "error.html", status_code=422,
                       error="Zestaw nie ma żadnych zadań.")
    with _bad_request():
        try:
            items = [worksheets.problem_from_key(key) for key in keys]
        except worksheets.GenerationFailed as failure:
            return _render(request, "error.html", status_code=422, error=str(failure))
    worksheet_id = worksheets.create(
        db, title or f"Zestaw z {format_date(skills.utc_now())}", items,
        student["id"] if student else None,
    )
    return RedirectResponse(f"/zestawy/{worksheet_id}", status_code=303)
