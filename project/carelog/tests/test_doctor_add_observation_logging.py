"""
Functional Tests for Doctor Observation Logging
===============================================

This module contains functional tests specifically for the doctor's
observation logging workflow. It verifies that a doctor can successfully
log an observation for a patient.
"""

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from backend.main import app, require_doctor_or_nurse
from backend import crud, models, auth
from backend.app.deps import require_role
from datetime import datetime

client = TestClient(app)

def payload(username="doctor1", password="doctor123", role=None):
    data = {
        "username": username,
        "password": password
    }
    if role:
        data["role"] = role
    return data

def payload_detail():
    """Valid input"""
    return {
        "patient_id": "1",
        "mood": "Calm",
        "eating_habits": "Normal",
        "pain_level": 2,
        "diagnosis": "Mild cough",
        "vitals": "BP 120/80"
    }

def make_user(id=1, role="doctor"):
    return models.User(
        id=id,
        username=f"{role}1",
        role=role,
        password="TRIAL123"
    )


def make_patient(id=100, patient_id="1", name="FIT1056TRIAL"):
    return models.Patient(
        id=id,
        patient_id=patient_id,
        name=name,
        date_of_birth="1990-01-01",
        active=True
    )

def get_patient_unit_test(patient_id, current_user, get_patient_fn, is_assigned_fn):
    """Pure unit-testable version of get_patient that accepts fake functions."""
    patient = get_patient_fn(patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    if current_user.role == "nurse" and not is_assigned_fn(current_user.id, patient.id):
        raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")

    return {
        "id": patient.id,
        "patient_id": patient.patient_id,
        "name": patient.name,
        "date_of_birth": patient.date_of_birth,
        "active": patient.active,
    }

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

    patient = make_patient()
    user = make_user(role="doctor")

    result = get_patient_unit_test(
        "1",
        user,
        get_patient_fn=lambda pid: patient,
        is_assigned_fn=lambda uid, pid: True
    )

    assert result["id"] == patient.id
    assert result["patient_id"] == "1"
    assert result["name"] == "FIT1056TRIAL"
    assert result["active"] is True

    fake_patient = models.Patient(id=1, patient_id="1", active=True)

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: fake_patient)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda user_id, patient_id: True)
    monkeypatch.setattr(crud, "add_clinical_observation", lambda *a, **kw: type("Fake", (), {"id": 101, "timestamp": datetime.now()})())

    app.dependency_overrides[require_doctor_or_nurse] = lambda: models.User(id=1, role="doctor")

    response = client.post("/observations", json=payload_detail())

    assert response.status_code == 200
    data = response.json()
    assert "observation_id" in data
    assert "timestamp" in data