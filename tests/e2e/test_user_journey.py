"""Starts the real server as a separate process and uses it over HTTP."""

import os
import socket
import subprocess
import sys
import time

import httpx2
import pytest

TOKEN = "e2e-token-0123456789"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        **os.environ,
        "API_TOKEN": TOKEN,
        "DATABASE_URL": f"sqlite:///{(tmp_path_factory.mktemp('e2e') / 'e2e.db').as_posix()}",
        "PUBLIC_URL": f"http://127.0.0.1:{port}",
    }
    # The same two steps as entrypoint.sh.
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True)
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], env=env
    )
    try:
        with httpx2.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as http:
            wait_until_ready(http, process)
            yield http
    finally:
        process.terminate()
        process.wait(timeout=15)


def wait_until_ready(http, process):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        assert process.poll() is None, "server exited during startup"
        try:
            if http.get("/health/ready").status_code == 200:
                return
        except httpx2.TransportError:
            pass
        time.sleep(0.1)
    pytest.fail("server did not become ready")


def test_create_share_follow_and_delete_a_link(server):
    auth = {"Authorization": f"Bearer {TOKEN}"}

    created = server.post("/api/links", json={"url": "https://example.com/"}, headers=auth)
    assert created.status_code == 201
    link = created.json()

    visit = server.get(link["short_url"])
    assert visit.status_code == 307
    assert visit.headers["location"] == "https://example.com/"

    details = f"/api/links/{link['code']}"
    assert server.get(details, headers=auth).json()["clicks"] == 1
    assert server.delete(details, headers=auth).status_code == 204
    assert server.get(link["short_url"]).status_code == 404


def test_strangers_cannot_create_links(server):
    assert server.post("/api/links", json={"url": "https://example.com/"}).status_code == 401
