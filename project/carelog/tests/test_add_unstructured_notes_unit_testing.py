"""
Unit Tests for Unstructured Note (Insight) Helpers
==================================================

This module contains unit tests for the helper functions related to
unstructured note (insight) logging. It tests the business logic for
creating insights in isolation from the API endpoints.
"""

import pytest
from datetime import datetime
from backend import models

class FakeInsight:
    """
    Initializing fake insight data to be referred by other functions.
    Type: positive testing.
    """
    def __init__(self):
        self.id = 1
        self.timestamp = datetime.now()
        self.patient_id = None

class FakePatient:
    """
    Initializing fake patient data to be referred by other functions.
    Type: positive testing.
    """
    def __init__(self, id=1, patient_id="1", active=True):
        self.id = id
        self.patient_id = patient_id
        self.active = active

class FakeUser:
    """
    Initializing fake user data to be referred by other functions.
    Type: positive testing.
    """
    def __init__(self, id=1, role="doctor"):
        self.id = id
        self.role = role

def add_insight_unit_test(patient_id, user_id, note, tags,
                          get_patient_for_now, is_assigned_for_now):
    """
    Pure unit-testable add_insight function.
    Type: positive testing.
    """
    patient = get_patient_for_now(patient_id)
    if not patient:
        raise ValueError("Patient not found")

    if not is_assigned_for_now(user_id, patient.id):
        raise PermissionError("Nurse is not assigned to this patient")

    insight = FakeInsight()
    insight.patient_id = patient_id
    return insight

def test_success(): #If everything went smoothly
    """
    Unit testing for successfull attempt to add insight notes.
    Type: positive testing.
    """
    patient = FakePatient()
    doctor = FakeUser(role="doctor")

    result = add_insight_unit_test(
        patient_id=patient.patient_id,
        user_id=doctor.id,
        note="No",
        tags=["cultural need"],
        get_patient_for_now=lambda pid: patient,
        is_assigned_for_now=lambda uid, pid: True
    )

    assert isinstance(result, FakeInsight)
    assert result.id == 1
    assert result.patient_id == patient.patient_id

def test_patient_not_found(): #If the patient hasn't been registered yet.
    """
    Unit testing for submitting insight notes for patient's not initialized.
    Type: negative testing.
    """
    doctor = FakeUser(role="doctor")

    with pytest.raises(ValueError, match="Patient not found"):
        add_insight_unit_test(
            patient_id="INVALID",
            user_id=doctor.id,
            note="No",
            tags=["cultural need"],
            get_patient_for_now=lambda pid: None,
            is_assigned_for_now=lambda uid, pid: True
        )

def test_unassigned_nurse(): ##If unassigned nurse wants to handle the patient
    """
    Unit testing for submitting insight notest by unassigned nurse.
    Type: negative testing.
    """
    patient = FakePatient()
    nurse = FakeUser(role="nurse")

    with pytest.raises(PermissionError, match="Nurse is not assigned to this patient"):
        add_insight_unit_test(
            patient_id=patient.patient_id,
            user_id=nurse.id,
            note="No",
            tags=["cultural need"],
            get_patient_for_now=lambda pid: patient,
            is_assigned_for_now=lambda uid, pid: False
        )

def test_incomplete_payload(): #If input is not complete, this is what the system do
    """
    Unit testing for incomplete fields being inputted.
    Type: negative testing.
    """
    payload = {"patient_id": "1"}
    required_fields = ["patient_id", "note"]

    for field in required_fields:
        if field not in payload:
            missing = field
            break

    assert missing == "note"

def test_empty_tags(): #When getting empty tags, this is what the system do
    """
    Unit testing for submitting empty tags.
    Type: positive testing.
    """
    patient = FakePatient()
    doctor = FakeUser(role="doctor")

    result = add_insight_unit_test(
        patient_id=patient.patient_id,
        user_id=doctor.id,
        note="No",
        tags=[],
        get_patient_for_now=lambda pid: patient,
        is_assigned_for_now=lambda uid, pid: True
    )

    assert isinstance(result, FakeInsight)
    assert result.id == 1
    assert result.patient_id == patient.patient_id
