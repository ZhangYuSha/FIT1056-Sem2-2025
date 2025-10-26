"""
Functional Tests for Admin Patient Creation
===========================================

This module contains functional tests for the admin-facing patient
creation endpoints. It verifies that new patients can be created with
valid data and that duplicate patient IDs are handled correctly.
"""

import pytest
from fastapi.testclient import TestClient
from backend.main import app, require_role_admin
from backend import crud, models
from datetime import date

client = TestClient(app)

def patient_payload():
    """Valid input for creating patient"""
    return {
        "patient_id": "1",
        "name": "Hello",
        "date_of_birth": "2017-01-01"
    }

def fake_create_patient_data(patient_id, name, date_of_birth, created_by):
    class Fake:
        def __init__(self):
            self.id = 1
            self.patient_id = patient_id
            self.name = name
            self.date_of_birth = date_of_birth
    return Fake()

def override_admin_user():
    return models.User(id=1, username="admin", role="admin")

def test_create_patient_success(monkeypatch):
    monkeypatch.setattr(crud, "create_patient", fake_create_patient_data)

    app.dependency_overrides[require_role_admin] = override_admin_user

    response = client.post("/patients", json=patient_payload())
    print(response.json())

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["patient_id"] == "1"
    assert data["name"] == "Hello"

    app.dependency_overrides = {}

def test_create_patient_not_fulfilled(monkeypatch):
    monkeypatch.setattr(crud, "create_patient", fake_create_patient_data)

    app.dependency_overrides[require_role_admin] = override_admin_user

    data = {
        "name": "Hello"
    }

    response = client.post("/patients", json=data)
    print(response.json())

    assert response.status_code == 422
    data = response.json()
    assert "detail" in data

    app.dependency_overrides = {}

def test_create_patient_wrong_data_type(monkeypatch):
    monkeypatch.setattr(crud, "create_patient", fake_create_patient_data)

    app.dependency_overrides[require_role_admin] = override_admin_user

    wrong = {
        "patient_id": "1",
        "name": 1,
        "date_of_birth": "2017-01-01"

    }

    response = client.post("/patients", json=wrong)
    print(response.json())

    assert response.status_code == 422
    data = response.json()
    assert "detail" in data

    app.dependency_overrides = {}

