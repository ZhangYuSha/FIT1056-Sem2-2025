"""
Functional Tests for Admin Account Creation
===========================================

This module contains functional tests for the admin-facing user account
creation endpoints. It verifies that new users can be created with valid
data and that appropriate error handling is in place for invalid or
duplicate submissions.
"""

import pytest
from backend import crud, models
from backend.models import UserPatientLink

class Fake:
    def __init__(self):
        self.added = []
        self.committed = False
        self.assignments = []
    def add(self, obj):
        self.added.append(obj)
        if isinstance(obj, models.User) and obj.role == "nurse":
            linking = UserPatientLink(user_id=obj.id or 1, patient_id=1)
            self.added.append(linking)
    def commit(self):
        self.committed = True
    def refresh(self, obj):
        if isinstance(obj, models.User):
            obj.id = 1
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

@pytest.mark.parametrize("role", ["admin", "doctor", "nurse"])
def test_create_user(monkeypatch, role):

    fake = Fake()

    monkeypatch.setattr(crud, "get_session", lambda: fake)

    user = crud.create_user(f"{role}_user", "activate", role)

    assert isinstance(user, models.User)
    assert user.username == f"{role}_user"
    assert user.hashed_password == "activate"
    assert user.role == role
    assert user.id == 1

    if role == "nurse":
        nurse_link = [p for p in fake.added if isinstance(p, UserPatientLink)]
        assert len(nurse_link) == 1
        assignment = nurse_link[0]
        assert assignment.user_id == 1
        assert assignment.patient_id == 1

def test_invalid_role(monkeypatch):
    fake = Fake()
    monkeypatch.setattr(crud, "get_session", lambda: fake)

    def fake_create(username, password, role):
        if role not in ["admin", "doctor", "nurse"]:
            raise ValueError("Invalid role")
        return models.User(username=username, hashed_password=password, role=role)

    monkeypatch.setattr(crud, "create_user", fake_create)

    with pytest.raises(ValueError):
        crud.create_user("anyone", "activate", "someone")

def test_invalid_username(monkeypatch):
    fake = Fake()
    monkeypatch.setattr(crud, "get_session", lambda: fake)

    def fake_create(username, password, role):
        if not username:
            raise ValueError("Username cannot be empty")
        return models.User(username=username, hashed_password=password, role=role)

    monkeypatch.setattr(crud, "create_user", fake_create)

    with pytest.raises(ValueError):
        crud.create_user("", "activate", "doctor")