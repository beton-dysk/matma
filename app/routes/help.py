"""Help page for the tutor (Polish)."""
from functools import lru_cache

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.auth import require_tutor
from app.generator import core
from app.services import photo_grading, results, skills, training
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

EXAMPLE_FAMILY = "real.powers_roots_laws"
EXAMPLE_SEED = 7
# The same family in different variants: (variant, Polish caption).
EXAMPLE_VARIANTS = (
    ("potegi_dwojki", "Wariant „potęgi dwójki”"),
    ("pierwiastki_trzeciego_stopnia", "Wariant „pierwiastki trzeciego stopnia”"),
)


@lru_cache(maxsize=None)
def _examples() -> tuple[dict, ...]:
    """Real generated exercises that show what a variant changes."""
    found = []
    for variant, caption in EXAMPLE_VARIANTS:
        problem = core.generate(EXAMPLE_FAMILY, variant, EXAMPLE_SEED, "open")
        found.append({
            "caption": caption,
            "statement": problem.statement,
            "difficulty": problem.difficulty,
        })
    return tuple(found)


@router.get("/pomoc", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "help.html", {
        "examples": _examples(),
        "icons": skills.STATUS_ICONS,
        "labels": skills.STATUS_LABELS,
        "photo": photo_grading,
        "results": results,
        "training": training,
    })
