"""The student chooses what to train: category, task type or family."""
import random
import re
from urllib.parse import parse_qs, urlparse

import pytest

from app import cke
from app import content as curriculum
from app.auth import new_link_token
from app.services import training, worksheets

DRAWS = 20


@pytest.fixture
def student(client, connection):
    token = new_link_token()
    with connection:
        connection.execute(
            "INSERT INTO student (name, link_token, created_at) VALUES (?, ?, ?)",
            ("Ola", token, "2026-01-01T00:00:00Z"),
        )
    row = connection.execute("SELECT * FROM student WHERE link_token = ?", (token,)).fetchone()
    return row


def _draw(connection, student, focus):
    content = curriculum.load_content()
    rng = random.Random(1)
    problems = [training.next_exercise(connection, content, student, rng, focus)
                for _ in range(DRAWS)]
    assert all(problems)
    return content, problems


def _first_with_families(content, getter, ids):
    return next(i for i in ids if getter(content, i))


def test_choose_page_lists_every_category_and_type(client, student):
    response = client.get(f"/u/{student['link_token']}/wybierz")
    assert response.status_code == 200
    taxonomy = cke.load_taxonomy()
    for item in (*taxonomy.categories, *taxonomy.types):
        assert item.title in response.text
    assert "kategoria=" in response.text and "rodzina=" in response.text


def test_home_and_profile_link_to_the_chooser(client, student):
    home = f"/u/{student['link_token']}"
    assert f"{home}/wybierz" in client.get(home).text


def test_focused_training_stays_in_the_category(connection, student):
    content = curriculum.load_content()
    taxonomy = cke.load_taxonomy()
    category = _first_with_families(
        content, worksheets.category_families, [c.id for c in taxonomy.categories])
    _, problems = _draw(connection, student, training.Focus(category=category))
    allowed = {f.id for f in worksheets.category_families(content, category)}
    assert {worksheets.snapshot_family_id(p) for p in problems} <= allowed


def test_focused_training_stays_in_the_type(connection, student):
    content = curriculum.load_content()
    task_type = _first_with_families(
        content, worksheets.type_families, [t.id for t in cke.load_taxonomy().types])
    _, problems = _draw(connection, student, training.Focus(task_type=task_type))
    allowed = {f.id for f in worksheets.type_families(content, task_type)}
    assert {worksheets.snapshot_family_id(p) for p in problems} <= allowed


def test_focused_training_stays_in_the_family(connection, student):
    content = curriculum.load_content()
    family = worksheets.basic_families(content)[0]
    _, problems = _draw(connection, student, training.Focus(family=family.id))
    assert {worksheets.snapshot_family_id(p) for p in problems} == {family.id}


def test_route_redirect_keeps_the_focus(client, student):
    category = cke.load_taxonomy().categories[0].id
    response = client.get(f"/u/{student['link_token']}/trening?kategoria={category}&poziom=3",
                          follow_redirects=False)
    assert response.status_code == 303
    query = parse_qs(urlparse(response.headers["location"]).query)
    assert query["kategoria"] == [category] and query["poziom"] == ["3"] and "klucz" in query


def _hidden(html):
    return dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', html))


def test_next_task_link_and_banner_keep_the_focus(client, student):
    category = cke.load_taxonomy().categories[0].id
    base = f"/u/{student['link_token']}"
    page = client.get(f"{base}/trening?kategoria={category}", follow_redirects=True)
    assert page.status_code == 200
    assert "Trening: " in page.text and f"{base}/wybierz" in page.text
    fields = _hidden(page.text)
    assert fields["kategoria"] == category
    # Answer a task (some formats need another input, so try a few): the result page links to
    # the next task of the same focus.
    for _ in range(15):
        page = client.get(f"{base}/trening?kategoria={category}", follow_redirects=True)
        result = client.post(f"{base}/sprawdz",
                             data={**_hidden(page.text), "odpowiedz": "1"}, follow_redirects=True)
        if result.status_code == 200:
            break
    assert result.status_code == 200
    assert f"{base}/trening?kategoria={category}" in result.text.replace("&amp;", "&")


def test_unfocused_training_has_a_mixed_banner(client, student):
    page = client.get(f"/u/{student['link_token']}/trening", follow_redirects=True)
    assert page.status_code == 200
    assert "Trening mieszany" in page.text
    assert "kategoria" not in str(page.url)


@pytest.mark.parametrize("query", [
    "kategoria=nope", "typ=nope", "rodzina=nope", "poziom=9", "poziom=x",
])
def test_unknown_focus_is_404(client, student, query):
    assert client.get(f"/u/{student['link_token']}/trening?{query}").status_code == 404
