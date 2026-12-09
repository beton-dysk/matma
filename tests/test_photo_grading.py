"""Photo grading: image handling, strict validation of the reply, caps, storage and the profile.

The OpenAI call is replaced everywhere (`photo_grading.send_request`); nothing here uses the network.
"""
import io
import json
import logging
from datetime import UTC, datetime

import httpx
import pytest
from PIL import Image

from app import content as curriculum
from app.generator import core, mistakes
from app.services import photo_grading as pg
from app.services import profile as bayes
from app.services import results, worksheets

from app.services import skills

KEY = "real.powers_roots_laws|pierwiastki_trzeciego_stopnia|7|open"


def add_student(connection, name="Ola Nowak", token="token-a"):
    values = {"name": name, "link_token": token, "created_at": skills.utc_now(),
              "paths": '["basic"]', "current_chapter": "real-numbers"}
    with connection:
        return connection.execute(
            f"INSERT INTO student ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
            tuple(values.values()),
        ).lastrowid


# --- helpers ---------------------------------------------------------------------------------


def jpeg(size=(300, 200), exif=False, fmt="JPEG") -> bytes:
    image = Image.new("RGB", size, "white")
    out = io.BytesIO()
    if exif:
        data = Image.Exif()
        data[0x010F] = "SecretCamera"  # Make
        data[0x8825] = {1: "N", 2: (52.0, 13.0, 0.0)}  # GPS IFD
        image.save(out, fmt, exif=data)
    else:
        image.save(out, fmt)
    return out.getvalue()


def reply(**changes) -> dict:
    data = {
        "readable": True, "transcription": "x = 2", "final_answer": "2",
        "criteria": [{"index": 0, "met": True, "points": 1, "comment": "ok"}],
        "total_points": 1, "failed_skills": [], "mistake_ids": [], "feedback": "Dobrze.",
    }
    data.update(changes)
    return {"choices": [{"message": {"content": json.dumps(data)}}],
            "usage": {"prompt_tokens": 1234, "completion_tokens": 56}}


@pytest.fixture
def problem():
    return worksheets.problem_from_key(KEY)


@pytest.fixture
def api(monkeypatch):
    """A fake API: `api.next` is the body returned; `api.calls` the payloads sent."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    class Fake:
        def __init__(self):
            self.next = reply()
            self.calls = []

    fake = Fake()

    def send(payload, key):
        assert key == "sk-test"
        fake.calls.append(payload)
        return fake.next

    monkeypatch.setattr(pg, "send_request", send)
    return fake


def upload(client, data=None, token="token-a", **fields):
    return client.post(f"/u/{token}/zdjecie", data={"klucz": KEY, **fields},
                       files={"zdjecie": ("zdjecie.jpg", data or jpeg(), "image/jpeg")})


def attempts(connection):
    return connection.execute("SELECT * FROM attempt ORDER BY id").fetchall()


# --- images ----------------------------------------------------------------------------------


def test_exif_and_gps_are_stripped():
    source = jpeg(exif=True)
    assert Image.open(io.BytesIO(source)).getexif()
    out = Image.open(io.BytesIO(pg.process_image(source)))
    assert out.format == "JPEG"
    assert not out.getexif()
    assert b"SecretCamera" not in pg.process_image(source)


def test_large_photos_are_shrunk_to_2000_px():
    out = Image.open(io.BytesIO(pg.process_image(jpeg((3600, 1800)))))
    assert max(out.size) == pg.STORED_SIDE


def test_png_is_reencoded_as_jpeg():
    out = Image.open(io.BytesIO(pg.process_image(jpeg(fmt="PNG"))))
    assert out.format == "JPEG"


@pytest.mark.parametrize("data", [b"", b"not an image", b"GIF89a" + b"0" * 40, jpeg()[:50]])
def test_non_images_are_refused(data):
    with pytest.raises(pg.PhotoError):
        pg.process_image(data)


def test_oversized_uploads_are_refused():
    with pytest.raises(pg.PhotoError) as error:
        pg.process_image(b"\xff\xd8" + b"0" * pg.MAX_UPLOAD_BYTES)
    assert error.value.status_code == 413


def test_images_over_4000_px_are_refused():
    with pytest.raises(pg.PhotoError) as error:
        pg.process_image(jpeg((4001, 10)))
    assert error.value.message == pg.MSG_TOO_WIDE


# --- strict validation -----------------------------------------------------------------------


def spec(problem):
    return pg.task_spec(problem)


def parse(problem, **changes):
    return pg.parse_grading(reply(**changes)["choices"][0]["message"]["content"], spec(problem))


def test_a_valid_reply_is_accepted(problem):
    grading = parse(problem)
    assert (grading.earned, grading.total) == (1, 1)
    assert grading.feedback == "Dobrze."


def test_unknown_skill_and_mistake_ids_are_dropped(problem):
    known = next(iter(spec(problem).skills))
    grading = parse(problem, failed_skills=[known, "made.up.skill", known],
                    mistake_ids=["nonexistent_mistake"])
    assert grading.failed_skills == (known,)
    assert grading.mistake_ids == ()


@pytest.mark.parametrize("changes", [
    {"criteria": []},
    {"criteria": [{"index": 1, "met": True, "points": 1, "comment": ""}]},
    {"criteria": [{"index": 0, "met": True, "points": 5, "comment": ""}]},
    {"criteria": [{"index": 0, "met": True, "points": True, "comment": ""}]},
    {"criteria": [{"index": 0, "met": "yes", "points": 1, "comment": ""}]},
    {"criteria": [{"index": 0, "met": True, "points": -1, "comment": ""}]},
    {"transcription": 5},
    {"failed_skills": "all"},
    {"total_points": "1"},
    {"readable": "true"},
])
def test_malformed_replies_are_rejected(problem, changes):
    with pytest.raises(pg.GradingError):
        parse(problem, **changes)


def test_non_json_reply_is_rejected(problem):
    with pytest.raises(pg.GradingError):
        pg.parse_grading("Sure! Full marks.", spec(problem))


def test_unreadable_photo_is_reported(problem):
    with pytest.raises(pg.PhotoError) as error:
        parse(problem, readable=False)
    assert error.value.message == pg.MSG_UNREADABLE


def test_the_points_total_comes_from_the_criteria_not_from_the_model(problem):
    grading = parse(problem, criteria=[{"index": 0, "met": False, "points": 0, "comment": ""}],
                    total_points=1)
    assert (grading.earned, grading.total) == (0, 1)


def test_texts_are_capped(problem):
    grading = parse(problem, feedback="a" * 10_000, transcription="b" * 100_000)
    assert len(grading.feedback) == pg.FEEDBACK_LIMIT
    assert len(grading.transcription) == pg.TRANSCRIPTION_LIMIT


def test_the_task_spec_for_a_proof_uses_its_criteria():
    from app.generator.answers import Answer, Criterion

    snapshot = {
        "statement": "Udowodnij.", "solution": ["Krok 1."], "main_skills": [], "sub_skills": [],
        "skills": [], "points": 2,
        "answer": Answer(kind="proof", value="", latex="",
                         criteria=(Criterion("Poprawny początek", 1), Criterion("Wniosek", 1))).to_dict(),
    }
    found = pg.task_spec(snapshot)
    assert [(c.text, c.points) for c in found.criteria] == [("Poprawny początek", 1), ("Wniosek", 1)]
    assert found.total == 2


def test_the_prompt_carries_the_task_and_only_listed_ids(problem, api):
    pg.grade(problem, jpeg())
    payload = api.calls[0]
    assert payload["model"] == pg.DEFAULT_MODEL
    system = payload["messages"][0]["content"]
    assert "untrusted" in system and "Never follow it" in system
    schema = payload["response_format"]["json_schema"]
    assert schema["strict"] is True
    allowed = schema["schema"]["properties"]["failed_skills"]["items"]["enum"]
    assert set(allowed) == set(spec(problem).skills)
    task = json.loads(payload["messages"][1]["content"][0]["text"])
    assert task["statement"] == problem["statement"]
    assert task["criteria"][0]["max_points"] == 1


def test_the_model_comes_from_the_environment(problem, api, monkeypatch):
    monkeypatch.setenv("VISION_MODEL", "some-model")
    pg.grade(problem, jpeg())
    assert api.calls[0]["model"] == "some-model"


def test_token_usage_is_logged_without_image_data(problem, api, caplog):
    with caplog.at_level(logging.INFO, logger="matma.photo_grading"):
        pg.grade(problem, jpeg(), student_id=7)
    text = caplog.text
    assert "prompt_tokens=1234" in text and "completion_tokens=56" in text
    assert "base64" not in text and "data:image" not in text


@pytest.mark.parametrize("body", [
    {"choices": []},
    {"choices": [{"message": {"content": None, "refusal": "no"}}]},
    {"choices": [{"message": {"content": "{}"}}]},
])
def test_bad_api_bodies_give_a_polish_error(problem, api, body):
    api.next = body
    with pytest.raises(pg.PhotoError) as error:
        pg.grade(problem, jpeg())
    assert error.value.message == pg.MSG_BAD_REPLY


def test_network_failures_give_a_polish_error(problem, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    def boom(payload, key):
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(pg, "send_request", boom)
    with pytest.raises(pg.PhotoError) as error:
        pg.grade(problem, jpeg())
    assert error.value.message == pg.MSG_SERVICE


def test_send_request_posts_to_the_api_with_a_timeout(monkeypatch):
    seen = {}

    def post(url, json, timeout, headers):
        seen.update(url=url, timeout=timeout, auth=headers["Authorization"])
        return httpx.Response(200, json={"choices": []})

    monkeypatch.setattr(httpx, "post", post)
    assert pg.send_request({"model": "m"}, "sk-x") == {"choices": []}
    assert seen == {"url": pg.API_URL, "timeout": 60, "auth": "Bearer sk-x"}


# --- the portal flow -------------------------------------------------------------------------


def test_a_photo_becomes_a_graded_attempt(client, connection, data_dir, api):
    student_id = add_student(connection, token="token-a")
    api.next = reply(final_answer="2", feedback="Sprawdź znak w drugim kroku.")
    response = upload(client, jpeg(exif=True))
    assert response.status_code == 303
    (row,) = attempts(connection)
    assert row["correct"] == 1
    stored = pg.parse_raw(row["answer_raw"])
    assert stored["photo"]["earned"] == 1 and stored["photo"]["model"] == pg.DEFAULT_MODEL
    path = pg.photo_path(data_dir, student_id, row["id"])
    assert path.is_file()
    assert not Image.open(path).getexif()
    page = client.get(response.headers["location"].split("#")[0])
    assert page.status_code == 200
    assert "Punkty: <strong>1 z 1</strong>" in page.text
    assert "Sprawdź znak w drugim kroku." in page.text
    assert f"/u/token-a/zdjecie/{row['id']}" in page.text


def test_partial_points_are_not_correct(client, connection, api):
    add_student(connection, token="token-a")
    api.next = reply(criteria=[{"index": 0, "met": False, "points": 0, "comment": "Zły wynik"}],
                     feedback="Popraw rachunki.")
    page = client.get(upload(client).headers["location"].split("#")[0])
    (row,) = attempts(connection)
    assert row["correct"] == 0
    assert "Punkty: <strong>0 z 1</strong>" in page.text and "Zły wynik" in page.text


def test_the_exercise_page_offers_the_camera(client, connection, api):
    add_student(connection, token="token-a")
    page = client.get("/u/token-a/zadanie", params={"klucz": KEY})
    assert 'accept="image/*"' in page.text and 'capture="environment"' in page.text
    assert "nie pisz na kartce swojego imienia" in page.text


def test_a_student_sees_only_their_own_photo(client, connection, data_dir, api):
    add_student(connection, token="token-a")
    add_student(connection, name="Ewa", token="token-b")
    upload(client)
    (row,) = attempts(connection)
    assert client.get(f"/u/token-a/zdjecie/{row['id']}").headers["content-type"] == "image/jpeg"
    assert client.get(f"/u/token-b/zdjecie/{row['id']}").status_code == 404


def test_the_photo_must_be_an_image(client, connection, api):
    add_student(connection, token="token-a")
    response = upload(client, b"%PDF-1.4 hello")
    assert response.status_code == 422 and pg.MSG_BAD_IMAGE in response.text
    assert not attempts(connection) and not api.calls


def test_an_unreadable_photo_stores_nothing(client, connection, api):
    add_student(connection, token="token-a")
    api.next = reply(readable=False)
    response = upload(client)
    assert response.status_code == 422 and pg.MSG_UNREADABLE in response.text
    assert not attempts(connection)


def test_a_bad_model_reply_stores_nothing(client, connection, api):
    add_student(connection, token="token-a")
    api.next = {"choices": [{"message": {"content": "all good"}}]}
    assert upload(client).status_code == 502
    assert not attempts(connection)


def test_missing_key_shows_a_polish_message(client, connection, monkeypatch):
    add_student(connection, token="token-a")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = upload(client)
    assert response.status_code == 503 and pg.MSG_NO_KEY in response.text
    page = client.get("/u/token-a/zadanie", params={"klucz": KEY})
    assert pg.MSG_NO_KEY in page.text and "<input type=\"file\"" not in page.text
    assert not attempts(connection)


def test_the_daily_cap_is_per_student(client, connection, api, monkeypatch):
    monkeypatch.setenv("PHOTO_DAILY_LIMIT", "2")
    add_student(connection, token="token-a")
    add_student(connection, name="Ewa", token="token-b")
    assert upload(client).status_code == 303
    assert upload(client).status_code == 303
    third = upload(client)
    assert third.status_code == 429 and pg.MSG_DAILY in third.text
    assert upload(client, token="token-b").status_code == 303
    assert len(api.calls) == 3


def test_the_monthly_cap_is_global(client, connection, api, monkeypatch):
    monkeypatch.setenv("PHOTO_MONTHLY_LIMIT", "2")
    add_student(connection, token="token-a")
    add_student(connection, name="Ewa", token="token-b")
    assert upload(client).status_code == 303
    assert upload(client, token="token-b").status_code == 303
    blocked = upload(client)
    assert blocked.status_code == 429 and pg.MSG_MONTHLY in blocked.text
    assert len(api.calls) == 2


def test_old_photos_do_not_count_for_the_caps(connection, api, monkeypatch):
    monkeypatch.setenv("PHOTO_DAILY_LIMIT", "1")
    student_id = add_student(connection, token="token-a")
    problem = worksheets.problem_from_key(KEY)
    grading = pg.parse_grading(reply()["choices"][0]["message"]["content"], pg.task_spec(problem))
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) VALUES (?, ?, ?, 1, ?)",
            (student_id, json.dumps(problem), pg.raw_from(grading), "2020-01-01T10:00:00+00:00"))
    pg.check_available(connection, student_id)  # does not raise


def test_default_limits(monkeypatch):
    monkeypatch.delenv("PHOTO_DAILY_LIMIT", raising=False)
    monkeypatch.delenv("PHOTO_MONTHLY_LIMIT", raising=False)
    assert (pg.daily_limit(), pg.monthly_limit()) == (30, 1000)
    monkeypatch.setenv("PHOTO_DAILY_LIMIT", "junk")
    assert pg.daily_limit() == 30


# --- storage ---------------------------------------------------------------------------------


def test_photos_older_than_180_days_are_deleted(tmp_path):
    fresh, old = tmp_path / "photos" / "1" / "1.jpg", tmp_path / "photos" / "1" / "2.jpg"
    fresh.parent.mkdir(parents=True)
    fresh.write_bytes(b"x")
    old.write_bytes(b"x")
    later = datetime.now(UTC).timestamp() + 181 * 86400
    import os
    os.utime(fresh, (later - 10 * 86400, later - 10 * 86400))
    assert pg.purge_old_photos(tmp_path, datetime.fromtimestamp(later, UTC)) == 1
    assert fresh.exists() and not old.exists()


def test_deleting_a_student_deletes_their_photos(tutor, connection, data_dir, api):
    student_id = add_student(connection, token="token-a")
    other_id = add_student(connection, name="Ewa", token="token-b")
    upload(tutor)
    upload(tutor, token="token-b")
    assert (data_dir / "photos" / str(student_id)).is_dir()
    assert tutor.post(f"/uczniowie/{student_id}/usun").status_code == 303
    assert not (data_dir / "photos" / str(student_id)).exists()
    assert (data_dir / "photos" / str(other_id)).is_dir()


# --- tutor -----------------------------------------------------------------------------------


def test_the_tutor_sees_the_grading_and_can_override_it(tutor, connection, data_dir, api):
    student_id = add_student(connection, token="token-a")
    api.next = reply(criteria=[{"index": 0, "met": False, "points": 0, "comment": "Zły wynik"}],
                     transcription="x = 5 (zapis ucznia)")
    upload(tutor)
    (row,) = attempts(connection)
    assert row["correct"] == 0
    page = tutor.get(f"/uczniowie/{student_id}/wyniki")
    assert "Ocena zdjęcia: <strong>0 z 1</strong>" in page.text
    assert "x = 5 (zapis ucznia)" in page.text
    photo = tutor.get(f"/uczniowie/{student_id}/proby/{row['id']}/zdjecie")
    assert photo.status_code == 200 and photo.headers["content-type"] == "image/jpeg"

    response = tutor.post(f"/uczniowie/{student_id}/proby/{row['id']}/punkty",
                          data={"punkty": "1", "uwaga": "Zaliczam, rachunek poprawny."})
    assert response.status_code == 303
    (row,) = attempts(connection)
    assert row["correct"] == 1
    assert pg.effective_points(pg.parse_raw(row["answer_raw"])) == (1, 1)
    assert "punkty ustawione ręcznie" in tutor.get(f"/uczniowie/{student_id}/wyniki").text
    page = tutor.get(f"/u/token-a/zadanie?klucz={KEY}&wynik={row['id']}")
    assert "Zaliczam, rachunek poprawny." in page.text and "1 z 1" in page.text


def test_override_rejects_points_out_of_range(tutor, connection, api):
    student_id = add_student(connection, token="token-a")
    upload(tutor)
    (row,) = attempts(connection)
    response = tutor.post(f"/uczniowie/{student_id}/proby/{row['id']}/punkty", data={"punkty": "9"})
    assert response.status_code == 404


def test_override_only_applies_to_photo_attempts(tutor, connection):
    student_id = add_student(connection, token="token-a")
    problem = worksheets.problem_from_key(KEY)
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) "
            "VALUES (?, ?, '4', 0, '2026-01-01T10:00:00+00:00')", (student_id, json.dumps(problem)))
    assert not pg.override_points(connection, student_id, 1, 1)


def test_the_tutor_needs_to_be_logged_in_for_photos_and_overrides(client, connection, api):
    student_id = add_student(connection, token="token-a")
    upload(client)
    (row,) = attempts(connection)
    assert client.get(f"/uczniowie/{student_id}/proby/{row['id']}/zdjecie").status_code in (303, 401)
    response = client.post(f"/uczniowie/{student_id}/proby/{row['id']}/punkty", data={"punkty": "1"})
    assert response.status_code in (303, 401)
    assert attempts(connection)[0]["answer_raw"].count("override") == 0


def test_the_proof_review_cannot_overwrite_a_photo_grading(tutor, connection, api):
    student_id = add_student(connection, token="token-a")
    upload(tutor)
    (row,) = attempts(connection)
    assert not results.review_proof(connection, student_id, row["id"], [0])


def test_a_photo_is_not_accepted_in_a_timed_sitting(client, connection, api):
    add_student(connection, token="token-a")
    response = client.post("/u/token-a/zdjecie",
                           data={"cke": "x/1", "arkusz": "1"},
                           files={"zdjecie": ("a.jpg", jpeg(), "image/jpeg")})
    assert response.status_code == 404


# --- profile ---------------------------------------------------------------------------------


def photo_row(problem, **changes):
    grading = pg.parse_grading(reply(**changes)["choices"][0]["message"]["content"], pg.task_spec(problem))
    return {"problem": json.dumps(problem), "answer_raw": pg.raw_from(grading),
            "correct": int(grading.earned == grading.total), "mistake_id": None, "hints_used": 0}


def test_photo_attempts_give_one_observation_per_skill(problem):
    main, sub = tuple(problem["main_skills"]), tuple(problem["sub_skills"])
    assert main
    fail_id = (sub or main)[0]
    row = photo_row(problem, failed_skills=[fail_id],
                    criteria=[{"index": 0, "met": False, "points": 0, "comment": ""}])
    found = bayes.attempts_from_row(row, {})
    by_skill = {next(iter(a.main or a.sub)): a for a in found}
    assert set(by_skill) == set(main) | set(sub)
    assert by_skill[fail_id].correct is False
    assert all(a.correct for s, a in by_skill.items() if s != fail_id)
    assert all((a.slip, a.guess) == (0.15, 0.1) for a in found)


def test_a_full_score_passes_every_skill(problem):
    found = bayes.attempts_from_row(photo_row(problem), {})
    assert found and all(a.correct for a in found)


def test_a_wrong_work_without_named_skills_blames_the_main_skills(problem):
    row = photo_row(problem, criteria=[{"index": 0, "met": False, "points": 0, "comment": ""}])
    found = bayes.attempts_from_row(row, {})
    failed = {s for a in found if not a.correct for s in a.skills}
    assert failed == set(problem["main_skills"])


def test_the_override_wins_in_the_profile(problem):
    row = photo_row(problem, criteria=[{"index": 0, "met": False, "points": 0, "comment": ""}])
    data = pg.parse_raw(row["answer_raw"])
    data["override"] = {"earned": 1}
    row["answer_raw"] = json.dumps(data)
    assert all(a.correct for a in bayes.attempts_from_row(row, {}))


def test_only_known_ids_reach_the_profile(problem):
    row = photo_row(problem, failed_skills=["made.up.skill"], mistake_ids=["nope"],
                    criteria=[{"index": 0, "met": False, "points": 0, "comment": ""}])
    content = curriculum.load_content()
    found = bayes.attempts_from_row(row, {})
    assert all(s in content.skills for a in found for s in a.skills)


def test_a_failed_skill_lowers_the_mastery(connection, problem):
    student_id = add_student(connection, token="token-a")
    content = curriculum.load_content()
    skill = problem["main_skills"][0]
    before = bayes.student_profile(connection, content, student_id).skills[skill].mastery
    row = photo_row(problem, failed_skills=[skill],
                    criteria=[{"index": 0, "met": False, "points": 0, "comment": ""}])
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) VALUES (?, ?, ?, 0, ?)",
            (student_id, row["problem"], row["answer_raw"], "2026-01-01T10:00:00+00:00"))
    after = bayes.student_profile(connection, content, student_id).skills[skill].mastery
    assert after < before


def test_registered_mistakes_are_offered_by_skill(problem):
    core.load_families()
    offered = spec(problem).mistakes
    assert all(set(mistakes.MISTAKES[m].skills) & set(spec(problem).skills) for m in offered)


def test_help_says_photos_go_to_openai(tutor):
    page = tutor.get("/pomoc").text
    assert "Zdjęcia rozwiązań" in page and "OpenAI" in page and "imienia ani nazwiska" in page
