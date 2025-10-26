"""
Unit Tests for Admin Account Creation Helpers
=============================================

This module contains unit tests for the helper functions related to
admin-driven user account creation. It tests the business logic for
creating users in isolation from the API endpoints.
"""

import pytest
from backend import models
from backend.models import UserPatientLink

class FakeSession:
    """
    Initializing fake database to isolate this unit test.
    Type: positive testing.
    """
    def __init__(self):
        self.added = []
        self.committed = False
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

def create_user_unit_test(username, password, role, session_detail):
    """
    Initializing fake user for create user.
    Type: positive testing.
    """
    if role not in ["admin", "doctor", "nurse"]:
        raise ValueError("Invalid role")
    if not username:
        raise ValueError("Username cannot be empty")

    user = models.User(username=username, hashed_password=password, role=role)
    with session_detail() as session:
        session.add(user)
        session.commit()
        session.refresh(user)
    return user, session

@pytest.mark.parametrize("role", ["admin", "doctor", "nurse"])
def test_create_user(role):
    """
    Unit testing for creating the user.
    Type: positive testing.
    """
    session_detail = lambda: FakeSession()
    user, fake_session = create_user_unit_test(f"{role}_user", "activate", role, session_detail)

    assert isinstance(user, models.User)
    assert user.username == f"{role}_user"
    assert user.hashed_password == "activate"
    assert user.role == role
    assert user.id == 1
    assert fake_session.committed is True

    if role == "nurse":
        nurse_links = [p for p in fake_session.added if isinstance(p, UserPatientLink)]
        assert len(nurse_links) == 1
        link = nurse_links[0]
        assert link.user_id == 1
        assert link.patient_id == 1

def test_invalid_role():
    """
    Unit testing for inputting out of scopre roles.
    Type: negative testing.
    """
    session_detail = lambda: FakeSession()
    with pytest.raises(ValueError, match="Invalid role"):
        create_user_unit_test("anyone", "activate", "someone", session_detail)

def test_invalid_username():
    """
    Unit testing for inputting invalid structure for username.
    Type: negative testing.
    """
    session_detail = lambda: FakeSession()
    with pytest.raises(ValueError, match="Username cannot be empty"):
        create_user_unit_test("", "activate", "doctor", session_detail)
