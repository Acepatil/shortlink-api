from concurrent.futures import ThreadPoolExecutor

import pytest

from app.routes import links

URL = "https://example.com/some/page?q=1"


def create(client, **body):
    return client.post("/api/links", json={"url": URL, **body})


def test_create_returns_short_url(client):
    response = create(client)
    body = response.json()
    assert response.status_code == 201
    assert len(body["code"]) == links.CODE_LENGTH
    assert body["short_url"] == f"https://sho.rt/{body['code']}"
    assert body["target_url"] == URL
    assert body["clicks"] == 0


def test_redirect_goes_to_target_and_counts_clicks(client):
    code = create(client).json()["code"]
    for _ in range(3):
        response = client.get(f"/{code}")
        assert response.status_code == 307
        assert response.headers["location"] == URL
    assert client.get(f"/api/links/{code}").json()["clicks"] == 3


def test_concurrent_clicks_are_all_counted(client):
    create(client, alias="popular")
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(lambda _: client.get("/popular").status_code, range(40)))
    assert statuses == [307] * 40
    assert client.get("/api/links/popular").json()["clicks"] == 40


def test_redirect_needs_no_token(client):
    create(client, alias="public")
    del client.headers["Authorization"]
    assert client.get("/public").status_code == 307


def test_duplicate_alias_conflicts(client):
    assert create(client, alias="launch").status_code == 201
    assert create(client, alias="launch").status_code == 409


def test_generated_code_collision_is_retried(client, monkeypatch):
    create(client, alias="taken01")
    codes = iter(["taken01", "fresh01"])
    monkeypatch.setattr(links, "generate_code", lambda: next(codes))
    response = create(client)
    assert response.status_code == 201
    assert response.json()["code"] == "fresh01"


def test_gives_up_when_every_code_collides(client, monkeypatch):
    create(client, alias="taken01")
    monkeypatch.setattr(links, "generate_code", lambda: "taken01")
    assert create(client).status_code == 503


def test_delete_removes_link(client):
    create(client, alias="gone")
    assert client.delete("/api/links/gone").status_code == 204
    assert client.get("/gone").status_code == 404
    assert client.get("/api/links/gone").status_code == 404
    assert client.delete("/api/links/gone").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"url": "not a url"},
        {"url": "javascript:alert(1)"},
        {"url": "ftp://example.com/file"},
        {"url": URL, "alias": "abc"},
        {"url": URL, "alias": "has/slash"},
        {"url": URL, "alias": "docs"},
        {"url": URL, "alias": "Metrics"},
    ],
)
def test_invalid_input_is_rejected(client, body):
    assert client.post("/api/links", json=body).status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/links"),
        ("GET", "/api/links/some-code"),
        ("DELETE", "/api/links/some-code"),
        ("GET", "/metrics"),
    ],
)
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_protected_routes_need_a_valid_token(anonymous, method, path, headers):
    response = anonymous.request(method, path, headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
