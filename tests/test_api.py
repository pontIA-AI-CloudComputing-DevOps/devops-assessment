import base64
from datetime import datetime, timedelta

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app

# Constants
TASK_CONTENTS = "Configurar GitHub Actions"
TASK_TITLE = "Aprender CI/CD"
TASK_DEADLINE = "2026-12-31"
VALID_TASK = {
    "title": TASK_TITLE,
    "contents": TASK_CONTENTS,
    "deadline": TASK_DEADLINE
}

# BD SQLite en memoria, exclusiva de los tests. Con `StaticPool`, todas
# las sesiones comparten una única conexión y, por tanto, la misma BD, lo
# cual no representa un problema porque los tests acceden de uno en uno:
# [SQLAlchemy, Using StaticPool for Single-Connection Memory Databases](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#using-staticpool-for-single-connection-memory-databases).
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False)


def _basic(user, pwd):
    token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _get_test_db():
    with TestSessionLocal() as db:
        yield db


# `autouse=True` aplica el «fixture» a todos los tests del módulo sin pedirlo como parámetro:
# [pytest, Autouse fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html#autouse-fixtures-fixtures-you-don-t-have-to-request).
# `get_db` se sustituye por `_get_test_db` mientras duran los tests y después se restablece:
# [FastAPI, Testing Dependencies with Overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/#use-the-app-dependency-overrides-attribute).
@pytest.fixture(scope="module", autouse=True)
def isolated_db():
    Base.metadata.create_all(test_engine)
    app.dependency_overrides[get_db] = _get_test_db
    yield
    app.dependency_overrides = {}
    Base.metadata.drop_all(test_engine)


# `@pytest.fixture` prepara algo que las funciones de prueba necesitan. Cuando un test tiene un
# parámetro cuyo nombre coincide con el «fixture», pytest ejecuta este último y pasa el resultado:
# - [pytest, "About fixtures"](https://docs.pytest.org/en/stable/explanation/fixtures.html).
# - [pytest, requesting fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html#requesting-fixtures).
# `scope="module"` abre un único cliente para todo el archivo/módulo:
# [pytest, fixture scopes](https://docs.pytest.org/en/stable/how-to/fixtures.html#fixture-scopes).
@pytest.fixture(scope="module")
def client():
    # Dentro de un bloque `with`, `TestClient` ejecutaría `lifespan()` y su `create_all()`
    # escribiría en la BD de la aplicación. Las tablas de los tests las crea `isolated_db`:
    # [FastAPI, Testing Lifespan Dependencies](https://fastapi.tiangolo.com/advanced/testing-lifespan/).
    return TestClient(app, headers=_basic(settings.auth_user, settings.auth_password))


anon = TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == status.HTTP_200_OK
    assert r.json() == {"status": "ok"}


def test_crud_flow(client):
    r = client.post("/tasks", json=VALID_TASK)
    assert r.status_code == status.HTTP_201_CREATED
    tid = r.json()["id"]

    assert client.get(f"/tasks/{tid}").json()["title"] == TASK_TITLE

    r = client.put(f"/tasks/{tid}", json={**VALID_TASK, "done": True})
    assert r.json()["done"] is True

    assert any(t["id"] == tid for t in client.get("/tasks").json())

    assert client.delete(f"/tasks/{tid}").status_code == status.HTTP_204_NO_CONTENT
    assert client.get(f"/tasks/{tid}").status_code == status.HTTP_404_NOT_FOUND


def test_validation_and_404(client):
    response = client.post("/tasks", json={**VALID_TASK, "title": ""})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    assert client.delete("/tasks/99999").status_code == status.HTTP_404_NOT_FOUND

    response = client.put("/tasks/99999", json={**VALID_TASK, "done": False})
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_cors_headers(client):
    r = client.get("/health", headers={"Origin": "http://example.com"})
    assert r.headers["access-control-allow-origin"] == "*"


def test_auth_required():
    assert anon.get("/tasks").status_code == status.HTTP_401_UNAUTHORIZED
    assert anon.get("/health").status_code == status.HTTP_200_OK
    bad = TestClient(app, headers=_basic(settings.auth_user, "mal"))
    assert bad.get("/tasks").status_code == status.HTTP_401_UNAUTHORIZED


def test_task_stats(client):
    r1 = client.post("/tasks", json={**VALID_TASK, "title": "Pendiente"})
    r2 = client.post("/tasks", json={**VALID_TASK, "title": "Completada"})
    tid1, tid2 = r1.json()["id"], r2.json()["id"]
    client.put(f"/tasks/{tid2}", json={**VALID_TASK, "title": "Completada", "done": True})

    r = client.get("/tasks/stats")
    assert r.status_code == status.HTTP_200_OK
    stats = r.json()
    assert stats["total"] == 2
    assert stats["completed"] == 1
    assert stats["pending"] == 1

    client.delete(f"/tasks/{tid1}")
    client.delete(f"/tasks/{tid2}")


def test_task_stats_requires_auth():
    assert anon.get("/tasks/stats").status_code == status.HTTP_401_UNAUTHORIZED


def test_creation_date_is_utc(client):
    response = client.post("/tasks", json={**VALID_TASK})
    creation_date = datetime.fromisoformat(response.json()["creation_date"])
    assert creation_date.utcoffset() == timedelta(0)
    client.delete(f"/tasks/{response.json()['id']}")
