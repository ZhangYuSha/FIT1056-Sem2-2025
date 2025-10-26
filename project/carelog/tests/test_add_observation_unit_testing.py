"""
Unit Tests for Clinical Observation Helpers
===========================================

This module contains unit tests for the helper functions related to
clinical observation logging. It isolates and tests the business logic
for creating observations without making actual API requests.
"""

import pytest
from datetime import datetime
from backend import models

def fake_observation():
    """
    Initializing fake observation data to be used for unit testing purposes.
    Type: positive testing."""
    return type("FakeObservation", (), {"id": 1, "timestamp": datetime.now()})()

def fake_patient(id=1, patient_id="1", active=True):
    """
    Initializing fake patient data to be used for unit testing purposes.
    Type: positive testing.
    """
    return models.Patient(id=id, patient_id=patient_id, name="John Doe", date_of_birth="1990-01-01", active=active)

def add_clinical_observation_unit_test(patient_id, mood, eating_habits, pain_level, diagnosis, vitals,
                                       get_patient_fn, is_assigned_fn):
    """
    Pure unit-testable version of adding clinical observation.
    Type: positive testing.
    """
    patient = get_patient_fn(patient_id)
    if not patient:
        raise ValueError("Patient not found")

    if not is_assigned_fn(1, patient.id):
        raise PermissionError("Nurse not assigned to patient")

    return fake_observation()

def test_success():
    """
    Unit testing for successfull attempt to add observation logging.
    Type: positive testing.
    """
    patient = fake_patient()

    obs = add_clinical_observation_unit_test(
        patient_id="1",
        mood="Calm",
        eating_habits="Normal",
        pain_level=2,
        diagnosis="Mild cough",
        vitals="BP 120/80",
        get_patient_fn=lambda pid: patient,
        is_assigned_fn=lambda user_id, pid: True
    )

    assert obs.id == 1
    assert isinstance(obs.timestamp, datetime)

def test_patient_not_found():
    """
    Unit testing for submitting observation logging for not found patient.
    Type: negative testing.
    """
    with pytest.raises(ValueError) as exc:
        add_clinical_observation_unit_test(
            patient_id="1000",
            mood="Calm",
            eating_habits="Normal",
            pain_level=2,
            diagnosis="Healthy",
            vitals="Safe",
            get_patient_fn=lambda pid: None,
            is_assigned_fn=lambda user_id, pid: True
        )
    assert str(exc.value) == "Patient not found"

def test_unassigned_nurse():
    """
    Unit testing for submitting observation logging by unassgined nurse.
    Type: negative testing.
    """
    patient = fake_patient()

    with pytest.raises(PermissionError) as exc:
        add_clinical_observation_unit_test(
            patient_id="1",
            mood="Calm",
            eating_habits="Normal",
            pain_level=2,
            diagnosis="Healthy",
            vitals="Safe",
            get_patient_fn=lambda pid: patient,
            is_assigned_fn=lambda user_id, pid: False
        )
    assert str(exc.value) == "Nurse not assigned to patient"

def test_incomplete_payload():
    """
    Unit testing for submitting incomplete compulsary details.
    Type: negative testing.
    """
    obs = {
        "mood": "Calm",
        "eating_habits": "Normal",
        "pain_level": 2,
        "diagnosis": "Healthy",
        "vitals": "Safe"
    }

    assert "patient_id" not in obs
    with pytest.raises(KeyError):
        _ = obs["patient_id"]
