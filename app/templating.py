"""Shared Jinja2 environment used by every route module."""
from __future__ import annotations

from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=TEMPLATES_DIR)


def render_placeholder(request: Request, title: str, *, layout: str = "base.html",
                       greeting: str = "") -> HTMLResponse:
    """The "coming soon" page for sections that are not built yet."""
    return templates.TemplateResponse(
        request, "placeholder.html", {"title": title, "layout": layout, "greeting": greeting}
    )
