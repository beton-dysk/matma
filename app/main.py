"""Application factory and the core routes."""
from __future__ import annotations

import importlib
import pkgutil
import sqlite3
from collections.abc import AsyncGenerator, Iterator
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import auth, db, routes
from app.config import Settings
from app.services import photo_grading
from app.templating import templates

STATIC_DIR = Path(__file__).resolve().parent / "static"

SECURITY_HEADERS = {
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}

LOGIN_DISABLED = "Logowanie wyłączone: ustaw sekret TUTOR_PASSWORD."
LOGIN_FAILED = "Nieprawidłowe hasło."
LOGIN_THROTTLED = "Zbyt wiele nieudanych prób. Spróbuj ponownie za 15 minut."

router = APIRouter()


@router.get("/healthz")
def healthz(request: Request) -> JSONResponse:
    try:
        with closing(db.connect(db.db_path(request.app.state.settings.data_dir))) as conn:
            conn.execute("SELECT 1")
            healthy = db.schema_version(conn) == db.latest_version()
    except (sqlite3.Error, OSError):
        healthy = False
    if healthy:
        return JSONResponse({"status": "ok"})
    return JSONResponse({"status": "error"}, status_code=503)


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots() -> str:
    return "User-agent: *\nDisallow: /\n"


def _login_page(request: Request, error: str = "", status_code: int = 200) -> HTMLResponse:
    disabled = not request.app.state.settings.tutor_password
    return templates.TemplateResponse(
        request,
        "login.html",
        {"disabled": disabled, "error": LOGIN_DISABLED if disabled else error},
        status_code=status_code,
    )


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if auth.is_tutor(request):
        return RedirectResponse("/", status_code=303)
    return _login_page(request)


@router.post("/login", response_class=HTMLResponse)
def login(request: Request, password: str = Form("")):
    expected = request.app.state.settings.tutor_password
    if not expected:
        return _login_page(request, status_code=403)
    client = auth.client_id(request)
    throttle: auth.LoginThrottle = request.app.state.login_throttle
    if not throttle.acquire(client):
        return _login_page(request, LOGIN_THROTTLED, status_code=429)
    if not auth.check_password(password, expected):
        return _login_page(request, LOGIN_FAILED, status_code=401)
    throttle.reset(client)
    response = RedirectResponse("/", status_code=303)
    auth.start_session(request, response)
    return response


@router.post("/logout")
def logout(request: Request) -> RedirectResponse:
    response = RedirectResponse(auth.LOGIN_URL, status_code=303)
    auth.end_session(request, response)
    return response


@router.get("/", response_class=HTMLResponse, dependencies=[Depends(auth.require_tutor)])
def dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")


def discover_routers() -> Iterator[APIRouter]:
    """The ``router`` of every module in ``app.routes``, in module name order."""
    for info in sorted(pkgutil.iter_modules(routes.__path__), key=lambda item: item.name):
        module = importlib.import_module(f"{routes.__name__}.{info.name}")
        module_router = getattr(module, "router", None)
        if module_router is not None:
            yield module_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        db.migrate(db.db_path(settings.data_dir))
        app.state.secret_key = auth.load_secret_key(settings.data_dir)
        photo_grading.purge_old_photos(settings.data_dir)
        yield

    app = FastAPI(title=settings.app_name, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.login_throttle = auth.LoginThrottle()

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(router)
    for module_router in discover_routers():
        app.include_router(module_router)
    return app


app = create_app()
