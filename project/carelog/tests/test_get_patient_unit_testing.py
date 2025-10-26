"""
Unit Tests for Patient Retrieval Helpers
========================================

This module contains unit tests for the helper functions related to
retrieving patient data. It tests the business logic for fetching
patient records in isolation from the API endpoints.
"""

import pytest
from fastapi import HTTPException
from backend import models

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

def test_get_patient_success():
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

def test_get_patient_not_found():
    user = make_user(role="admin")

    with pytest.raises(HTTPException) as exc:
        get_patient_unit_test(
            "INVALID_ID",
            user,
            get_patient_fn=lambda pid: None,
            is_assigned_fn=lambda uid, pid: False
        )

    assert exc.value.status_code == 404
    assert exc.value.detail == "Patient not found"

def test_get_patient_nurse_not_assigned():
    user = make_user(role="nurse")
    patient = make_patient()

    with pytest.raises(HTTPException) as exc:
        get_patient_unit_test(
            "1",
            user,
            get_patient_fn=lambda pid: patient,
            is_assigned_fn=lambda uid, pid: False
        )

    assert exc.value.status_code == 403
    assert exc.value.detail == "Nurse is not assigned to this patient"

def test_get_patient_nurse_assigned():
    user = make_user(role="nurse")
    patient = make_patient()

    result = get_patient_unit_test(
        "1",
        user,
        get_patient_fn=lambda pid: patient,
        is_assigned_fn=lambda uid, pid: True
    )

    assert result["name"] == "FIT1056TRIAL"
    assert result["patient_id"] == "1"
    assert result["active"] is True
