import base64

from fastapi.testclient import TestClient

from app.main import app


def _basic(user, pwd):
    token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


client = TestClient(app, headers=_basic("admin", "12345678"))
anon = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_crud_flow():
    r = client.post("/tasks", json={"title": "aprender CI/CD"})
    assert r.status_code == 201
    tid = r.json()["id"]

    assert client.get(f"/tasks/{tid}").json()["title"] == "aprender CI/CD"

    r = client.put(f"/tasks/{tid}", json={"title": "aprender CI/CD", "done": True})
    assert r.json()["done"] is True

    assert any(t["id"] == tid for t in client.get("/tasks").json())

    assert client.delete(f"/tasks/{tid}").status_code == 204
    assert client.get(f"/tasks/{tid}").status_code == 404


def test_validation_and_404():
    assert client.post("/tasks", json={"title": ""}).status_code == 422
    assert client.delete("/tasks/99999").status_code == 404
    assert client.put("/tasks/99999", json={"title": "x"}).status_code == 404


def test_cors_headers():
    r = client.get("/health", headers={"Origin": "http://example.com"})
    assert r.headers["access-control-allow-origin"] == "*"


def test_auth_required():
    assert anon.get("/tasks").status_code == 401
    assert anon.get("/health").status_code == 200
    bad = TestClient(app, headers=_basic("admin", "mal"))
    assert bad.get("/tasks").status_code == 401
