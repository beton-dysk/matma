"""Generator screen: pick templates and tags, preview problems and save them (tutor only).

The browser only holds generation keys; every key is validated and regenerated here.
"""
from __future__ import annotations

import random
import sqlite3
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.datastructures import FormData

from app import content as curriculum
from app.auth import require_tutor
from app.db import get_db
from app.generator import core
from app.generator import tags as tag_rules
from app.routes.students import format_date
from app.routes.worksheets import find_student, student_choices
from app.services import skills, worksheets
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

Db = Annotated[sqlite3.Connection, Depends(get_db)]
DEFAULT_PATH = "basic"
DEFAULT_COUNT = 3
EXAMPLE_SEED = 1
SCOPE_LABELS = {"basic": "podstawowy", "extended": "rozszerzony"}


async def _form_data(request: Request) -> FormData:
    return await request.form()


Fields = Annotated[FormData, Depends(_form_data)]


def _render(request: Request, page: str, status_code: int = 200, **context) -> HTMLResponse:
    context.update(
        tag_catalog=tag_rules.load_tags(),
        format_labels=worksheets.FORMAT_LABELS,
        scope_labels=SCOPE_LABELS,
    )
    return templates.TemplateResponse(
        request, f"generator/{page}", context, status_code=status_code
    )


@contextmanager
def _bad_request() -> Generator[None]:
    try:
        yield
    except worksheets.InvalidRequest as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@lru_cache(maxsize=None)
def _example(template_id: str) -> dict | None:
    try:
        return core.generate(template_id, (), EXAMPLE_SEED).to_dict()
    except core.GenerationError:
        return None


def _chips(template: core.Template, selected: Sequence[str] = ()) -> dict:
    """The context of the tag chips of one template."""
    states = tag_rules.tag_states(template, selected)
    chosen = [tag_id for tag_id, state in states.items() if state.selected]
    return {
        "template": template,
        "states": states,
        "difficulty": tag_rules.difficulty(template, chosen),
    }


def _problem_view(snapshot: dict) -> dict:
    template = worksheets.get_template(snapshot["template_id"])
    return {
        "problem": snapshot,
        "key": worksheets.generation_key(snapshot),
        "title": template.title,
    }


# --- screen ----------------------------------------------------------------------------------


@router.get("/generator", response_class=HTMLResponse)
def index(request: Request, db: Db, uczen: str = "", sciezka: str = "", dzial: str = ""):
    content = curriculum.load_content()
    student = find_student(db, uczen)
    student_paths = []
    if student:
        student_paths = skills.student_paths(content, skills.student_path_ids(student))
    if sciezka:
        path = content.paths.get(sciezka)
        if path is None:
            raise HTTPException(status_code=400, detail="Nie ma takiej ścieżki.")
    elif student_paths:
        path = student_paths[0]
    else:
        path = content.paths.get(DEFAULT_PATH) or next(iter(content.paths.values()))
    include_extended = worksheets.includes_extended(student)
    catalog = {
        c.id: worksheets.chapter_templates(content, path.id, c.id, include_extended)
        for c in path.chapters
    }
    # A chapter left over from another path falls back to a default.
    wanted = [dzial, student["current_chapter"] if student else None]
    chapter_id = next((c for c in wanted if c in catalog), None)
    if chapter_id is None:
        chapter_id = next((c for c, found in catalog.items() if found), path.chapters[0].id)
    cards = [
        {**_chips(item), "example": _example(item.id), "target": min(5, item.base_difficulty + 1)}
        for item in catalog[chapter_id]
    ]
    return _render(
        request, "index.html", students=student_choices(db, student["id"] if student else None),
        student=student, paths=content.paths.values(), path=path, catalog=catalog,
        chapter_id=chapter_id, cards=cards, default_count=DEFAULT_COUNT,
        max_count=worksheets.MAX_PER_TEMPLATE,
    )


@router.get("/generator/tagi", response_class=HTMLResponse)
def tag_chips(request: Request, szablon: str = ""):
    """The chips of a template after the tutor changed the selection (htmx fragment)."""
    with _bad_request():
        template = worksheets.get_template(szablon)
        selected = worksheets.check_tags(template, request.query_params.getlist(f"tags:{szablon}"))
    return _render(request, "_chips.html", **_chips(template, selected))


@router.get("/generator/losuj", response_class=HTMLResponse)
def random_chips(request: Request, db: Db, szablon: str = "", tryb: str = "losowo",
                 uczen: str = "", cwicz_luki: bool = False):
    """Chips with a random selection, plain or fitted to a student (htmx fragment)."""
    with _bad_request():
        template = worksheets.get_template(szablon)
    target = request.query_params.get(f"target:{szablon}", str(template.base_difficulty))
    if target not in ("1", "2", "3", "4", "5"):
        raise HTTPException(status_code=400, detail="Trudność musi być liczbą od 1 do 5.")
    preference = worksheets.NO_PREFERENCE
    if tryb == "uczen":
        student = find_student(db, uczen)
        if student is None:
            raise HTTPException(status_code=400, detail="Wybierz ucznia.")
        statuses = skills.get_statuses(db, student["id"], worksheets.tag_skill_ids(template))
        preference = worksheets.student_preference(template, statuses, cwicz_luki)
    elif tryb != "losowo":
        raise HTTPException(status_code=400, detail="Nieznany sposób losowania.")
    combination = worksheets.random_tags(template, int(target), random.SystemRandom(), preference)
    selected = worksheets.explicit_tags(template, combination)
    return _render(request, "_chips.html", **_chips(template, selected))


# --- preview ---------------------------------------------------------------------------------


def _entry(fields: FormData, template_id: str) -> worksheets.Entry:
    template = worksheets.get_template(template_id)
    tags = worksheets.resolve_tags(template, fields.getlist(f"tags:{template_id}"))
    fmt = fields.get(f"format:{template_id}", template.formats[0])
    if fmt not in template.formats:
        raise worksheets.InvalidRequest("To zadanie nie obsługuje wybranego formatu.")
    count = str(fields.get(f"count:{template_id}", DEFAULT_COUNT))
    if not (count.isascii() and count.isdigit() and len(count) <= 3
            and 1 <= int(count) <= worksheets.MAX_PER_TEMPLATE):
        raise worksheets.WorksheetError(
            f"{template.title}: liczba zadań musi być od 1 do {worksheets.MAX_PER_TEMPLATE}."
        )
    return worksheets.Entry(template_id, tags, fmt, int(count))


@router.post("/generator/podglad", response_class=HTMLResponse)
def preview(request: Request, db: Db, fields: Fields):
    student = find_student(db, str(fields.get("uczen", "")))
    error, items = "", []
    try:
        with _bad_request():
            entries = [_entry(fields, t) for t in dict.fromkeys(fields.getlist("szablon"))]
        if not entries:
            raise worksheets.WorksheetError("Zaznacz co najmniej jeden rodzaj zadania.")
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
                old["template_id"], old["tags"], old["format"], random.SystemRandom(),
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
