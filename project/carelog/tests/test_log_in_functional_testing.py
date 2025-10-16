import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend import auth, models

client = TestClient(app)

def payload(username="doctor1", password="doctor123", role=None):
    data = {
        "username": username,
        "password": password
    }
    if role:
        data["role"] = role
    return data

def test_success(monkeypatch):
    fake = models.User(id=1, username="doctor1", role="doctor",password="trial123")

    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: fake if u=="doctor1" and p=="doctor123" else None)
    monkeypatch.setattr(auth, "create_access_token", lambda data: "fake-jwt-token-value")
    response = client.post("/auth/login", json=payload(username="doctor1", password="doctor123"))
    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] == "fake-jwt-token-value"
    assert data["token_type"] == "bearer"
    assert data["role"] == "doctor"
    assert data["user_id"] == 1

def test_role_not_same(monkeypatch):
    fake = models.User(id=2, username="nurse1", role="nurse", password="trial123")
    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p:fake if u=="nurse1" and p=="nurse123" else None)
    monkeypatch.setattr(auth, "create_access_token", lambda data: "should-not-be-called")
    response = client.post("/auth/login", json=payload(username="nurse1", password="nurse123", role="doctor"))
    assert response.status_code == 403
    assert response.json()["detail"] == "Role mismatch"

def test_without_role(monkeypatch):
    fake = models.User(id=3, username="admin", role="admin", password="Admin123")
    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: fake if u == "admin" and p == "Admin123" else None)
    monkeypatch.setattr(auth, "create_access_token", lambda data: "fake-token")
    response = client.post("/auth/login", json=payload(username="admin", password="Admin123"))
    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] == "fake-token"
    assert data["role"] == "admin"
    assert data["user_id"] == 3

def test_invalid():
    response = client.post("/auth/login", json={
        "username": "user1",
        "password": "asd"
    })
    assert response.status_code == 401

def test_invalid_1():
    response = client.post("/auth/login", json={
        "username": "us",
        "password": "asdasasadsasd"
    })
    assert response.status_code == 401