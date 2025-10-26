"""
Functional Tests for Clinical Observation Logging
=================================================

This module contains functional tests for the clinical observation logging
endpoints of the CareLog backend. It verifies that observations can be
created, validated, and that access control rules are enforced correctly.
"""

import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from fastapi.testclient import TestClient
from backend.main import app, require_doctor_or_nurse
from backend import crud, models
from backend.app.deps import require_role
from datetime import datetime

client = TestClient(app)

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

def test_success(monkeypatch):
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

def test_patient_not_found(monkeypatch):
    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: None)

    app.dependency_overrides[require_doctor_or_nurse] = lambda: models.User(id=1, role="doctor")

    response = client.post("/observations", json=payload_detail())

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found"

def test_unassigned_nurse(monkeypatch):
    fake_patient = models.Patient(id=1, patient_id="1", active=True)

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: fake_patient)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda user_id, patient_id: False)
    monkeypatch.setattr(crud, "add_clinical_observation", lambda *a, **kw: type("Fake", (), {"id": 101, "timestamp": datetime.now()})())

    app.dependency_overrides[require_doctor_or_nurse] = lambda: models.User(id=1, role="nurse")

    response = client.post("/observations", json=payload_detail())

    assert response.status_code == 403
    assert response.json()["detail"] == "Nurse is not assigned to this patient"

def test_incomplete(monkeypatch):
    fake_patient = models.Patient(id=1, patient_id="1", active=True)

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: fake_patient)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda user_id, patient_id: True)
    monkeypatch.setattr(crud, "add_clinical_observation", lambda *a, **kw: type("Fake", (), {"id": 101, "timestamp": datetime.now()})())

    app.dependency_overrides[require_doctor_or_nurse] = lambda: models.User(id=1, role="doctor")

    obs = {
        "patient_id": "1",
        "mood": "Calm",
        "eating_habits": "Normal",
        "pain_level": 2,
        "diagnosis": "Healthy"
    }

    response = client.post("/observations", json=obs)

    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert error["loc"][-1] == "vitals"