"""Saved worksheets and printing (placeholder)."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.auth import require_tutor
from app.templating import render_placeholder

router = APIRouter(dependencies=[Depends(require_tutor)])


@router.get("/zestawy", response_class=HTMLResponse)
def index(request: Request):
    return render_placeholder(request, "Zestawy")
