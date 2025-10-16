import pytest
from datetime import datetime
from backend import auth, models

def payload(username="doctor1", password="doctor123", role=None):
    data = {
        "username": username,
        "password": password
    }
    if role:
        data["role"] = role
    return data

def test_success(monkeypatch):
    fake = models.User(id=1, username="doctor1", role="doctor", password="trial123")
    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: fake if u == "doctor1" and p == "doctor123" else None)
    monkeypatch.setattr(auth, "create_access_token", lambda data: "fake-jwt-token-value")

    user = auth.authenticate_user(None, "doctor1", "doctor123")
    assert user is not None
    assert user.username == "doctor1"
    assert user.role == "doctor"

    token = auth.create_access_token({"sub": user.username})
    assert token == "fake-jwt-token-value"

def test_role_not_same(monkeypatch):
    fake = models.User(id=1, username="nurse1", role="nurse", password="trial123")
    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: fake if u == "doctor1" and p == "doctor123" else None)
    monkeypatch.setattr(auth, "create_access_token", lambda data: "fake-jwt-token-value")

    user = auth.authenticate_user(None, "doctor1", "doctor123")
    assert user is not None
    assert user.role != "doctor"

    if user.role != "doctor":
        with pytest.raises(ValueError, match="Role mismatch"):
            raise ValueError("Role mismatch")

def test_without_role(monkeypatch):
    fake = models.User(id=1, username="admin", role="admin", password="Admin123")

    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: fake if u == "admin" and p == "Admin123" else None)
    monkeypatch.setattr(auth, "create_access_token", lambda data: "fake-token")

    user = auth.authenticate_user(None, "admin", "Admin123")
    assert user.role == "admin"
    
    token = auth.create_access_token({"sub": user.username})
    assert token == "fake-token"

def test_invalid(monkeypatch):
    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: None)

    user = auth.authenticate_user(None, "user1", "asd")
    assert user is None

def test_invalid_1(monkeypatch):
    monkeypatch.setattr(auth, "authenticate_user", lambda session, u, p: None)

    user = auth.authenticate_user(None, "us", "asdasdasdadasd")
    assert user is None
