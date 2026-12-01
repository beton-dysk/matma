"""Student portal behind a private link (placeholder)."""
import sqlite3

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.auth import student_by_token
from app.db import get_db
from app.templating import render_placeholder, templates

router = APIRouter()


@router.get("/u/{token}", response_class=HTMLResponse)
def portal(request: Request, token: str, db: sqlite3.Connection = Depends(get_db)):
    student = student_by_token(db, token)
    if student is None:
        return templates.TemplateResponse(request, "not_found.html", status_code=404)
    return render_placeholder(
        request, "Twoje zadania", layout="base_student.html", greeting=f"Cześć, {student['name']}!"
    )
