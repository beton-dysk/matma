import json

import pytest

from app import content as curriculum
from app.content import load_content
from app.services import skills

# a.one.root <- a.one.mid <- a.two.leaf, a.one.root <- a.two.side, a.two.hard (extended) <- a.one.mid
# sp.base.prim (not in any path) <- a.one.root
SKILLS = {
    "00-sp.yaml": """
area: sp
title: "Podstawówka"
section: "SP"
skills:
  - {id: sp.base.prim, name: "Podstawa", scope: basic, stage: primary}
""",
    "01-a.yaml": """
area: a
title: "Obszar"
section: "I"
skills:
  - {id: a.one.root, name: "Korzeń", scope: basic, stage: secondary, requires: [sp.base.prim]}
  - {id: a.one.mid, name: "Środek", scope: basic, stage: secondary, requires: [a.one.root]}
  - {id: a.two.leaf, name: "Liść", scope: basic, stage: secondary, requires: [a.one.mid]}
  - {id: a.two.side, name: "Bok", scope: basic, stage: secondary, requires: [a.one.root]}
  - {id: a.two.hard, name: "Trudne", scope: extended, stage: secondary, requires: [a.one.mid]}
""",
}
PATH = """
id: main
title: "Ścieżka testowa"
chapters:
  - {id: first, title: "Dział pierwszy", skills: [a.one.root, a.one.mid]}
  - {id: second, title: "Dział drugi", skills: [a.two.leaf, a.two.side, a.two.hard]}
"""
OTHER_PATH = """
id: other
title: "Inna ścieżka"
chapters:
  - {id: elsewhere, title: "Gdzie indziej", skills: [a.two.side]}
"""

FORM = {"name": "Kasia", "school": "lo", "grade": "2", "scope": "basic", "paths": ["main"],
        "current_chapter": "second", "notes": "lubi geometrię"}


@pytest.fixture(autouse=True)
def fixture_content(tmp_path, monkeypatch):
    root = tmp_path / "content"
    (root / "skills").mkdir(parents=True)
    (root / "paths").mkdir()
    for name, text in SKILLS.items():
        (root / "skills" / name).write_text(text, encoding="utf-8")
    (root / "paths" / "main.yaml").write_text(PATH, encoding="utf-8")
    (root / "paths" / "other.yaml").write_text(OTHER_PATH, encoding="utf-8")
    monkeypatch.setattr(curriculum, "CONTENT_ROOT", root)
    return load_content()


def add_student(client, **changes) -> int:
    response = client.post("/uczniowie/nowy", data={**FORM, **changes})
    assert response.status_code == 303, response.text
    return int(response.headers["location"].rsplit("/", 1)[1])


def row(connection, student_id):
    return connection.execute("SELECT * FROM student WHERE id = ?", (student_id,)).fetchone()


def events(connection, student_id):
    return [
        (e["skill_id"], e["old_status"], e["new_status"], e["source"])
        for e in connection.execute(
            "SELECT * FROM skill_event WHERE student_id = ? ORDER BY id", (student_id,)
        )
    ]


def skill_url(student_id, skill_id, action):
    return f"/uczniowie/{student_id}/umiejetnosci/{skill_id}/{action}"


# --- access ----------------------------------------------------------------------------------


@pytest.mark.parametrize("method, path", [
    ("get", "/uczniowie"),
    ("get", "/uczniowie/nowy"),
    ("post", "/uczniowie/nowy"),
    ("get", "/uczniowie/rozdzialy"),
    ("get", "/uczniowie/1"),
    ("get", "/uczniowie/1/luki"),
    ("get", "/uczniowie/1/dalej"),
    ("get", "/uczniowie/1/historia"),
    ("get", "/uczniowie/1/edytuj"),
    ("post", "/uczniowie/1/edytuj"),
    ("post", "/uczniowie/1/archiwizuj"),
    ("post", "/uczniowie/1/przywroc"),
    ("get", "/uczniowie/1/usun"),
    ("post", "/uczniowie/1/usun"),
    ("post", "/uczniowie/1/umiejetnosci/a.one.root/nastepny"),
    ("post", "/uczniowie/1/umiejetnosci/a.one.root/status"),
    ("post", "/uczniowie/1/umiejetnosci/a.one.root/notatka"),
    ("post", "/uczniowie/1/link"),
    ("post", "/uczniowie/1/link/wylacz"),
    ("get", "/uczniowie/1/eksport.json"),
    ("get", "/eksport.json"),
])
def test_tutor_only(client, method, path):
    response = client.request(method.upper(), path)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


@pytest.mark.parametrize("path", ["", "/luki", "/dalej", "/historia", "/edytuj", "/usun",
                                  "/eksport.json"])
def test_unknown_student(tutor, path):
    assert tutor.get(f"/uczniowie/99{path}").status_code == 404


# --- CRUD ------------------------------------------------------------------------------------


def test_create_list_and_edit(tutor, connection):
    assert "Nie ma jeszcze żadnych uczniów." in tutor.get("/uczniowie").text
    assert "bez nazwisk" in tutor.get("/uczniowie/nowy").text
    student_id = add_student(tutor)
    stored = row(connection, student_id)
    assert (stored["name"], stored["grade"], stored["paths"], stored["current_chapter"]) == (
        "Kasia", 2, '["main"]', "second"
    )
    listing = tutor.get("/uczniowie").text
    assert "Kasia" in listing
    assert "Opanowane: 0/4" in listing  # the extended skill does not count for basic scope
    assert "0 luk" in listing

    page = tutor.get(f"/uczniowie/{student_id}")
    assert "Bieżący dział: Dział drugi" in page.text
    assert "lubi geometrię" in page.text
    assert 'value="second" selected' in tutor.get(f"/uczniowie/{student_id}/edytuj").text

    response = tutor.post(f"/uczniowie/{student_id}/edytuj", data={
        **FORM, "name": " Ola ", "grade": "", "school": "technikum", "scope": "extended",
        "paths": ["main", "other"], "current_chapter": "",
    })
    assert response.status_code == 303
    stored = row(connection, student_id)
    assert (stored["name"], stored["school"], stored["grade"], stored["scope"]) == (
        "Ola", "technikum", None, "extended"
    )
    assert json.loads(stored["paths"]) == ["main", "other"]
    assert stored["current_chapter"] is None
    assert "Opanowane: 0/5" in tutor.get("/uczniowie").text


def test_list_uses_polish_alphabet_order(tutor):
    for name in ("Zosia", "Łukasz", "Śmiały", "Ala", "Marek", "Sara", "Ludwik"):
        add_student(tutor, name=name)
    page = tutor.get("/uczniowie").text
    expected = ["Ala", "Ludwik", "Łukasz", "Marek", "Sara", "Śmiały", "Zosia"]
    assert sorted(expected, key=page.index) == expected


@pytest.mark.parametrize("changes, message", [
    ({"name": "   "}, "Podaj imię lub pseudonim."),
    ({"name": "x" * 61}, "Imię może mieć najwyżej 60 znaków."),
    ({"school": "sp"}, "Wybierz szkołę"),
    ({"grade": "6"}, "Klasa musi być liczbą od 1 do 5."),
    ({"scope": "all"}, "Wybierz zakres"),
    ({"paths": []}, "Wybierz co najmniej jedną ścieżkę nauki."),
    ({"paths": ["nope"], "current_chapter": ""}, "Wybrano nieznaną ścieżkę nauki."),
    ({"current_chapter": "elsewhere"}, "Bieżący dział musi pochodzić z wybranych ścieżek."),
    ({"notes": "x" * 5001}, "Notatki mogą mieć najwyżej 5000 znaków."),
])
def test_validation(tutor, connection, changes, message):
    response = tutor.post("/uczniowie/nowy", data={**FORM, **changes})
    assert response.status_code == 422
    assert message in response.text
    assert connection.execute("SELECT COUNT(*) FROM student").fetchone()[0] == 0


def test_invalid_edit_keeps_data(tutor, connection):
    student_id = add_student(tutor)
    response = tutor.post(f"/uczniowie/{student_id}/edytuj", data={**FORM, "name": ""})
    assert response.status_code == 422
    assert row(connection, student_id)["name"] == "Kasia"


def test_chapter_options_follow_paths(tutor):
    options = tutor.get("/uczniowie/rozdzialy", params={"paths": ["other"]}).text
    assert "Gdzie indziej" in options
    assert "Dział pierwszy" not in options


def test_archive_and_restore(tutor, connection):
    student_id = add_student(tutor)
    assert tutor.post(f"/uczniowie/{student_id}/archiwizuj").status_code == 303
    assert row(connection, student_id)["archived_at"]
    assert "Kasia" not in tutor.get("/uczniowie").text
    assert "Kasia" in tutor.get("/uczniowie?archiwum=1").text
    assert tutor.post(f"/uczniowie/{student_id}/przywroc").status_code == 303
    assert row(connection, student_id)["archived_at"] is None
    assert "Kasia" in tutor.get("/uczniowie").text


def add_work(connection, student_id):
    """A worksheet, an attempt and a dismissal, as later features will store them."""
    with connection:
        worksheet_id = connection.execute(
            "INSERT INTO worksheet (title, student_id, spec, items, created_at) "
            "VALUES ('Zestaw', ?, '{}', '[]', '2026-01-01T00:00:00+00:00')", (student_id,)
        ).lastrowid
        connection.execute(
            "INSERT INTO attempt (student_id, worksheet_id, problem, answer_raw, correct, at) "
            "VALUES (?, ?, '{\"seed\": 1}', '2', 1, '2026-01-01T00:00:00+00:00')",
            (student_id, worksheet_id),
        )
        connection.execute(
            "INSERT INTO suggestion_dismissal VALUES (?, 'a.one.root', 'ok', "
            "'2026-01-01T00:00:00+00:00')", (student_id,)
        )


def count(connection, table):
    return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_delete_removes_all_student_data(tutor, connection):
    doomed, kept = add_student(tutor), add_student(tutor, name="Janek")
    for student_id in (doomed, kept):
        tutor.post(skill_url(student_id, "a.one.root", "nastepny"))
        add_work(connection, student_id)

    confirmation = tutor.get(f"/uczniowie/{doomed}/usun")
    assert "wszystkie dane ucznia" in confirmation.text
    assert row(connection, doomed) is not None

    response = tutor.post(f"/uczniowie/{doomed}/usun")
    assert response.headers["location"] == "/uczniowie"
    assert row(connection, doomed) is None
    assert row(connection, kept) is not None
    for table in ("skill_status", "skill_event", "worksheet", "attempt", "suggestion_dismissal"):
        owners = [r[0] for r in connection.execute(f"SELECT student_id FROM {table}")]
        assert owners == [kept], table


# --- statuses --------------------------------------------------------------------------------


def test_status_cycle_logs_events(tutor, connection):
    student_id = add_student(tutor)
    seen = []
    for _ in range(4):
        response = tutor.post(skill_url(student_id, "a.one.root", "nastepny") + "?sciezka=main",
                              headers={"HX-Request": "true"})
        assert response.status_code == 200
        # Only parts of the row are updated, so queued htmx requests keep their elements.
        for element_id in ("icon-a-one-root", "date-a-one-root", "select-a-one-root",
                           "progress-first"):
            assert f'id="{element_id}"' in response.text
        assert response.text.count("hx-swap-oob=") == 4
        assert "hx-post" not in response.text
        status = skills.get_status(connection, student_id, "a.one.root")
        assert f'value="{status}" selected' in response.text
        seen.append(status)
    assert seen == ["gap", "learning", "ok", "unknown"]
    assert events(connection, student_id) == [
        ("a.one.root", "unknown", "gap", "tutor"),
        ("a.one.root", "gap", "learning", "tutor"),
        ("a.one.root", "learning", "ok", "tutor"),
        ("a.one.root", "ok", "unknown", "tutor"),
    ]


def test_direct_set(tutor, connection):
    student_id = add_student(tutor)
    url = skill_url(student_id, "a.one.mid", "status")
    assert tutor.post(url, data={"status": "ok"}).status_code == 200
    assert tutor.post(url, data={"status": "ok"}).status_code == 200  # no change, no event
    assert skills.get_status(connection, student_id, "a.one.mid") == "ok"
    assert events(connection, student_id) == [("a.one.mid", "unknown", "ok", "tutor")]
    assert tutor.post(url, data={"status": "great"}).status_code == 422
    assert tutor.post(skill_url(student_id, "a.no.skill", "status"),
                      data={"status": "ok"}).status_code == 404
    assert tutor.post(skill_url(student_id, "a.no.skill", "nastepny")).status_code == 404


def test_service_set_status(tutor, connection):
    student_id = add_student(tutor)
    assert skills.set_status(connection, student_id, "a.one.root", "ok", source="suggestion")
    assert not skills.set_status(connection, student_id, "a.one.root", "ok")
    assert not connection.in_transaction
    assert skills.get_statuses(connection, student_id, ["a.one.root", "a.one.mid"]) == {
        "a.one.root": "ok", "a.one.mid": "unknown"
    }
    assert events(connection, student_id) == [("a.one.root", "unknown", "ok", "suggestion")]
    with pytest.raises(ValueError):
        skills.set_status(connection, student_id, "a.one.root", "bad")
    with pytest.raises(ValueError):
        skills.set_status(connection, student_id, "a.one.root", "gap", source="student")


def test_note(tutor, connection):
    student_id = add_student(tutor)
    url = skill_url(student_id, "a.one.root", "notatka")
    assert tutor.post(url, data={"note": ""}).status_code == 204
    assert count(connection, "skill_status") == 0
    assert tutor.post(url, data={"note": " myli znaki "}).status_code == 204
    assert skills.get_state(connection, student_id, "a.one.root").note == "myli znaki"
    assert "myli znaki" in tutor.get(f"/uczniowie/{student_id}").text
    before = skills.get_state(connection, student_id, "a.one.root").updated_at
    assert tutor.post(url, data={"note": ""}).status_code == 204
    assert skills.get_state(connection, student_id, "a.one.root") == skills.SkillState(
        "unknown", "", before
    )
    assert events(connection, student_id) == []
    assert tutor.post(url, data={"note": "x" * 501}).status_code == 422


def test_checklist_filters(tutor, connection):
    student_id = add_student(tutor)
    skills.set_status(connection, student_id, "a.one.root", "ok")
    base = f"/uczniowie/{student_id}"

    page = tutor.get(base).text
    assert "Korzeń" in page
    assert "Trudne" not in page
    assert "Trudne" in tutor.get(f"{base}?rozszerzone=1").text
    filtered = tutor.get(f"{base}?nieopanowane=1").text
    assert 'data-skill="a.one.root"' not in filtered
    assert 'data-skill="a.one.mid"' in filtered

    tutor.post(f"{base}/edytuj", data={**FORM, "scope": "extended"})
    assert "Trudne" in tutor.get(base).text


def test_path_selector(tutor):
    student_id = add_student(tutor, paths=["main", "other"], current_chapter="elsewhere")
    default = tutor.get(f"/uczniowie/{student_id}").text
    assert "Gdzie indziej" in default
    assert 'data-skill="a.one.root"' not in default
    assert 'data-skill="a.one.root"' in tutor.get(f"/uczniowie/{student_id}?sciezka=main").text


# --- analysis --------------------------------------------------------------------------------


def test_gap_impact(fixture_content):
    statuses = {"a.one.mid": "gap", "sp.base.prim": "gap", "a.two.leaf": "gap",
                "a.two.side": "learning"}
    ranking = skills.gap_impact(fixture_content, statuses, ["main"])
    assert [(g.skill_id, len(g.blocked)) for g in ranking] == [
        ("sp.base.prim", 5), ("a.one.mid", 2), ("a.two.leaf", 0)
    ]
    basic = skills.gap_impact(fixture_content, statuses, ["main"], include_extended=False)
    assert basic[1].blocked == ("a.two.leaf",)
    narrow = skills.gap_impact(fixture_content, statuses, ["other"])
    assert [(g.skill_id, g.blocked) for g in narrow][0] == ("sp.base.prim", ("a.two.side",))


def test_next_skills(fixture_content):
    assert skills.next_skills(fixture_content, {}, ["main"]) == []

    ready = skills.next_skills(fixture_content, {"sp.base.prim": "ok"}, ["main"])
    assert [item.skill_id for item in ready] == ["a.one.root"]

    statuses = {"sp.base.prim": "ok", "a.one.root": "ok", "a.two.side": "learning"}
    plain = skills.next_skills(fixture_content, statuses, ["main"])
    assert [item.skill_id for item in plain] == ["a.one.mid", "a.two.side"]
    current = skills.next_skills(fixture_content, statuses, ["main"], "second")
    assert [(item.skill_id, item.current) for item in current] == [
        ("a.two.side", True), ("a.one.mid", False)
    ]
    # The current chapter of a later path wins over an earlier occurrence, without duplicates.
    both = skills.next_skills(fixture_content, statuses, ["main", "other"], "elsewhere")
    assert [(item.skill_id, item.chapter.id) for item in both] == [
        ("a.two.side", "elsewhere"), ("a.one.mid", "first")
    ]
    statuses["a.one.mid"] = "ok"
    basic = skills.next_skills(fixture_content, statuses, ["main"], include_extended=False)
    assert [item.skill_id for item in basic] == ["a.two.leaf", "a.two.side"]


def test_chapter_progress(fixture_content):
    first, second = skills.chapter_progress(
        fixture_content, {"a.one.root": "ok", "a.two.leaf": "gap"},
        fixture_content.paths["main"], include_extended=False,
    )
    assert (first.total, first.counts["ok"], first.counts["unknown"]) == (2, 1, 1)
    assert (second.total, second.counts["gap"], second.counts["ok"]) == (2, 1, 0)


def test_gap_next_and_history_tabs(tutor):
    student_id = add_student(tutor)
    base = f"/uczniowie/{student_id}"
    assert "Nie zaznaczono żadnych luk." in tutor.get(f"{base}/luki").text
    assert "Historia jest jeszcze pusta." in tutor.get(f"{base}/historia").text
    for skill_id, status in [("sp.base.prim", "ok"), ("a.one.mid", "gap"), ("a.one.root", "gap")]:
        tutor.post(skill_url(student_id, skill_id, "status"), data={"status": status})

    gaps = tutor.get(f"{base}/luki").text
    assert "blokuje 3 umiejętności" in gaps
    assert "blokuje 1 umiejętność" in gaps
    assert gaps.index('data-skill="a.one.root"') < gaps.index('data-skill="a.one.mid"')
    assert "2 luki" in tutor.get("/uczniowie").text

    upcoming = tutor.get(f"{base}/dalej").text
    assert 'data-skill="a.one.root"' in upcoming
    assert 'data-skill="a.one.mid"' not in upcoming

    history = tutor.get(f"{base}/historia").text
    assert "Środek" in history
    assert "korepetytor" in history
    assert history.index("Korzeń") < history.index("Podstawa")  # newest first


@pytest.mark.parametrize("number, word", [
    (0, "luk"), (1, "luka"), (2, "luki"), (5, "luk"), (12, "luk"), (22, "luki"), (112, "luk"),
])
def test_plural(number, word):
    from app.routes.students import plural

    assert plural(number, "luka", "luki", "luk") == word


# --- link ------------------------------------------------------------------------------------


def test_link_generate_regenerate_disable(tutor, connection):
    student_id = add_student(tutor)
    base = f"/uczniowie/{student_id}"
    assert "Link jest wyłączony." in tutor.get(base).text

    assert tutor.post(f"{base}/link").status_code == 303
    first = row(connection, student_id)["link_token"]
    assert f"https://testserver/u/{first}" in tutor.get(base).text
    assert tutor.get(f"/u/{first}").status_code == 200

    tutor.post(f"{base}/link")
    second = row(connection, student_id)["link_token"]
    assert second != first
    assert tutor.get(f"/u/{first}").status_code == 404

    tutor.post(f"{base}/link/wylacz")
    assert row(connection, student_id)["link_token"] is None
    assert tutor.get(f"/u/{second}").status_code == 404
    assert "/u/" not in tutor.get(base).text


# --- export ----------------------------------------------------------------------------------


def test_export(tutor, connection):
    first, second = add_student(tutor), add_student(tutor, name="Janek")
    for student_id in (first, second):
        tutor.post(skill_url(student_id, "a.one.root", "nastepny"))
        add_work(connection, student_id)
    tutor.post(f"/uczniowie/{first}/link")
    tutor.post(f"/uczniowie/{second}/archiwizuj")
    with connection:
        connection.execute(
            "INSERT INTO worksheet (title, spec, items, created_at) "
            "VALUES ('Luźny', '{}', '[]', '2026-01-01T00:00:00+00:00')"
        )
    token = row(connection, first)["link_token"]

    response = tutor.get(f"/uczniowie/{first}/eksport.json")
    assert response.headers["content-disposition"] == f'attachment; filename="matma-uczen-{first}.json"'
    assert token not in response.text
    data = response.json()
    assert [s["name"] for s in data["students"]] == ["Kasia"]
    assert data["students"][0]["paths"] == ["main"]
    assert data["students"][0]["link_enabled"] is True
    assert [s["status"] for s in data["skill_statuses"]] == ["gap"]
    assert [e["new_status"] for e in data["skill_events"]] == ["gap"]
    assert [w["title"] for w in data["worksheets"]] == ["Zestaw"]
    assert data["attempts"][0]["problem"] == {"seed": 1}
    assert len(data["suggestion_dismissals"]) == 1

    everything = tutor.get("/eksport.json")
    assert token not in everything.text
    data = everything.json()
    assert [s["name"] for s in data["students"]] == ["Kasia", "Janek"]
    assert len(data["skill_statuses"]) == len(data["skill_events"]) == len(data["attempts"]) == 2
    assert sorted(w["title"] for w in data["worksheets"]) == ["Luźny", "Zestaw", "Zestaw"]
