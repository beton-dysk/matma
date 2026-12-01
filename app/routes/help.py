"""Help page for the tutor (Polish)."""
from functools import lru_cache

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.auth import require_tutor
from app.generator import core
from app.generator import tags as tag_rules
from app.services import results, skills, training
from app.templating import templates

router = APIRouter(dependencies=[Depends(require_tutor)])

EXAMPLE_TEMPLATE = "real.powers.evaluate"
EXAMPLE_SEED = 7
# The same exercise with different tags: (tags, Polish caption).
EXAMPLE_TAGS = (
    ((), "Bez tagów"),
    (("factor_out",), "Tag „wyciąganie przed nawias”"),
    (("frac",), "Tag „ułamki zwykłe”"),
)


@lru_cache(maxsize=None)
def _examples() -> tuple[dict, ...]:
    """Real generated exercises that show what tags change."""
    found = []
    for tags, caption in EXAMPLE_TAGS:
        problem = core.generate(EXAMPLE_TEMPLATE, tags, EXAMPLE_SEED, "open")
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
        "tags": tag_rules.load_tags().values(),
        "icons": skills.STATUS_ICONS,
        "labels": skills.STATUS_LABELS,
        "results": results,
        "training": training,
    })
