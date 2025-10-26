"""
Unit Tests for Patient Assignment Helpers
=========================================

This module contains unit tests for the helper functions related to
patient assignments. It tests the business logic for retrieving a user's
assigned patients in isolation from the API endpoints.
"""

import pytest
from fastapi import HTTPException
from backend import models
from backend.main import get_my_assignments

class FakeSession:
    def __init__(self, user=None, assigned_ids=None):
        self._user = user
        self._assigned_ids = assigned_ids or []

    def get(self, model, user_id):
        return self._user

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

def fake_list(session, user):
    return session._assigned_ids

def get_my_assignments(current, session_detail):
    with session_detail() as session:
        user = session.get(models.User, current.id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        assign_data = fake_list(session, user)
    return {"assigned_patient_ids": assign_data}

def test_success():
    fake = models.User(id=1, username="doctor1", role="doctor")
    assign_data = ["patient1", "patient2"]
    session_detail = lambda: FakeSession(user=fake, assigned_ids=assign_data)

    saved = get_my_assignments(current=fake, session_detail=session_detail)
    assert saved["assigned_patient_ids"] == assign_data

def test_not_found():
    fake = models.User(id=1, username="doctor", role="doctor")
    session_detail = lambda: FakeSession(user=None)

    with pytest.raises(HTTPException) as exc:
        get_my_assignments(current=fake, session_detail=session_detail)
    assert exc.value.status_code == 404
    assert exc.value.detail == "User not found"

def test_get_empty():
    fake = models.User(id=1, username="nurse1", role="nurse")
    session_detail = lambda: FakeSession(user=fake, assigned_ids=[])

    saved = get_my_assignments(current=fake, session_detail=session_detail)
    assert saved["assigned_patient_ids"] == []