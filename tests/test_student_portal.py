from app.auth import new_link_token, student_by_token


def add_student(connection, name, token, archived_at=None):
    with connection:
        connection.execute(
            "INSERT INTO student (name, link_token, created_at, archived_at) VALUES (?, ?, ?, ?)",
            (name, token, "2026-01-01T00:00:00Z", archived_at),
        )


def test_unknown_token_is_404(client):
    response = client.get("/u/unknown")
    assert response.status_code == 404
    assert "Nie znaleziono" in response.text
    assert "/uczniowie" not in response.text


def test_active_token_greets_the_student(client, connection):
    token = new_link_token()
    add_student(connection, "Ola", token)
    response = client.get(f"/u/{token}")
    assert response.status_code == 200
    assert "Cześć, Ola!" in response.text
    assert "/uczniowie" not in response.text
    assert "/logout" not in response.text


def test_student_name_is_escaped(client, connection):
    add_student(connection, "<script>x</script>", "escape-me")
    assert "<script>x</script>" not in client.get("/u/escape-me").text


def test_disabled_and_archived_links_are_404(client, connection):
    add_student(connection, "Jan", None)
    add_student(connection, "Ewa", "archived", archived_at="2026-02-01T00:00:00Z")
    assert client.get("/u/archived").status_code == 404
    assert student_by_token(connection, "archived") is None
    assert student_by_token(connection, "") is None


def test_link_tokens_are_random():
    assert len({new_link_token() for _ in range(50)}) == 50
