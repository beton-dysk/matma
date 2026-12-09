"""Loader for the CKE task corpus (`content/cke/`).

The corpus holds official CKE exam tasks (matura podstawowa z matematyki) with their keys
and a catalog of task families (one family = one way of solving). See `content/cke/README.md`.
Validation of cross references against the skill catalog lives in `tests/test_cke_corpus.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

CKE_DIR = Path(__file__).resolve().parent.parent / "content" / "cke"

FORMATS = frozenset({"choice", "true_false", "matching", "open", "proof"})


@dataclass(frozen=True)
class Choice:
    label: str
    latex: str


@dataclass(frozen=True)
class CkeTask:
    exam: str
    number: str
    points: int
    format: str
    category: str
    family: str
    main_skills: tuple[str, ...]
    sub_skills: tuple[str, ...]
    statement: str
    choices: tuple[Choice, ...]
    figure: str | None
    answer: object
    key: tuple[str, ...]
    solve_rate: float | None

    @property
    def ref(self) -> str:
        return f"{self.exam}/{self.number}"


@dataclass(frozen=True)
class Exam:
    exam: str
    title: str
    sources: tuple[str, ...]
    tasks: tuple[CkeTask, ...]


@dataclass(frozen=True)
class Family:
    id: str
    title: str
    category: str
    method: str
    main_skills: tuple[str, ...]
    sub_skills: tuple[str, ...]
    sources: tuple[str, ...]
    variants: tuple[str, ...]
    status: str


@dataclass(frozen=True)
class Corpus:
    exams: dict[str, Exam]
    families: dict[str, Family]

    def tasks(self) -> list[CkeTask]:
        return [task for exam in self.exams.values() for task in exam.tasks]

    def task(self, ref: str) -> CkeTask:
        """Look a task up by `<exam>/<number>`, e.g. `2023-05/12.1`."""
        for task in self.tasks():
            if task.ref == ref:
                return task
        raise KeyError(ref)

    def tasks_of_family(self, family_id: str) -> list[CkeTask]:
        return [task for task in self.tasks() if task.family == family_id]


def load_corpus(root: Path | None = None) -> Corpus:
    return _load_cached(Path(root) if root else CKE_DIR)


@lru_cache(maxsize=4)
def _load_cached(root: Path) -> Corpus:
    exams: dict[str, Exam] = {}
    for file in sorted((root / "exams").glob("*.yaml")):
        exam = _parse_exam(_read(file), file.name)
        if exam.exam in exams:
            raise ValueError(f"{file.name}: duplicate exam {exam.exam!r}")
        exams[exam.exam] = exam
    families = _parse_families(_read(root / "families.yaml"))
    return Corpus(exams=exams, families=families)


def _read(file: Path) -> dict:
    data = yaml.safe_load(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{file.name}: expected a mapping at the top level")
    return data


def _parse_exam(data: dict, where: str) -> Exam:
    tasks = tuple(_parse_task(data["exam"], entry, where) for entry in data["tasks"])
    return Exam(
        exam=str(data["exam"]),
        title=str(data["title"]),
        sources=tuple(data["sources"]),
        tasks=tasks,
    )


def _parse_task(exam: str, entry: dict, where: str) -> CkeTask:
    number = str(entry["number"])
    if entry["format"] not in FORMATS:
        raise ValueError(f"{where}: task {number}: unknown format {entry['format']!r}")
    skills = entry["skills"]
    return CkeTask(
        exam=str(exam),
        number=number,
        points=int(entry["points"]),
        format=entry["format"],
        category=entry["category"],
        family=entry["family"],
        main_skills=tuple(skills["main"]),
        sub_skills=tuple(skills.get("sub") or ()),
        statement=str(entry["statement"]).strip(),
        choices=tuple(Choice(str(c["label"]), str(c["latex"])) for c in entry.get("choices") or ()),
        figure=entry.get("figure"),
        answer=entry["answer"],
        key=tuple(str(step) for step in entry["key"]),
        solve_rate=entry.get("solve_rate"),
    )


def _parse_families(data: dict) -> dict[str, Family]:
    families: dict[str, Family] = {}
    for entry in data["families"]:
        family = Family(
            id=entry["id"],
            title=str(entry["title"]),
            category=entry["category"],
            method=str(entry["method"]).strip(),
            main_skills=tuple(entry["main_skills"]),
            sub_skills=tuple(entry.get("sub_skills") or ()),
            sources=tuple(str(s) for s in entry["sources"]),
            variants=tuple(entry.get("variants") or ()),
            status=entry["status"],
        )
        if family.id in families:
            raise ValueError(f"families.yaml: duplicate family {family.id!r}")
        families[family.id] = family
    return families
