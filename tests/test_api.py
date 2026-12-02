import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from backend.core.security import hash_password, verify_password
from backend.database.models import Base, User
from backend.database.session import init_session_factory
from backend.main import create_app


@pytest.fixture
def client():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = init_session_factory(engine)
    with Session() as db:
        db.add_all([User(username="admin", email="a@x.com", role="admin", password_hash=hash_password("adminpass1")),
                    User(username="tech", email="t@x.com", role="maintenance", password_hash=hash_password("techpass12"))])
        db.commit()
    return TestClient(create_app(engine))


def auth(c, u, p):
    r = c.post("/api/v1/auth/login", json={"username": u, "password": p})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_password_hash():
    h = hash_password("secret123")
    assert "secret123" not in h and verify_password("secret123", h) and not verify_password("nope", h)


def test_login_failure_and_unauthenticated(client):
    assert client.post("/api/v1/auth/login", json={"username": "admin", "password": "bad"}).status_code == 401
    assert client.get("/api/v1/inspections").status_code == 401


def test_rbac(client):
    tech = auth(client, "tech", "techpass12")
    assert client.post("/api/v1/inspections", json={"image_path": "a.png"}, headers=tech).status_code == 403
    assert client.post("/api/v1/users", headers=tech, json={}).status_code == 403


def test_inspection_roundtrip_and_validation(client):
    h = auth(client, "admin", "adminpass1")
    body = {"image_path": "a.png", "defects": [{"defect_class": "crack", "confidence": 0.8,
                                                "bbox_coordinates": [1, 2, 30, 40]}]}
    r = client.post("/api/v1/inspections", json=body, headers=h)
    assert r.status_code == 201 and r.json()["total_defects"] == 1
    iid = r.json()["id"]
    d = client.get(f"/api/v1/inspections/{iid}/defects", headers=h).json()
    assert d[0]["severity"] is None  # never inferred
    bad = {"image_path": "a.png", "defects": [{"defect_class": "c", "confidence": 1.5, "bbox_coordinates": [1, 2, 3, 4]}]}
    assert client.post("/api/v1/inspections", json=bad, headers=h).status_code == 422
    assert client.delete(f"/api/v1/inspections/{iid}", headers=h).status_code == 204
    assert client.get(f"/api/v1/inspections/{iid}/defects", headers=h).status_code == 404
