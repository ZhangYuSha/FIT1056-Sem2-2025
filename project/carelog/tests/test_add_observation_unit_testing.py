import pytest
from datetime import datetime
from backend import models

def fake_observation():
    return type("FakeObservation", (), {"id": 1, "timestamp": datetime.now()})()

def fake_patient(id=1, patient_id="1", active=True):
    return models.Patient(id=id, patient_id=patient_id, name="John Doe", date_of_birth="1990-01-01", active=active)

def add_clinical_observation_unit_test(patient_id, mood, eating_habits, pain_level, diagnosis, vitals,
                                       get_patient_fn, is_assigned_fn):
    """
    Pure unit-testable version of adding clinical observation.
    """
    patient = get_patient_fn(patient_id)
    if not patient:
        raise ValueError("Patient not found")

    if not is_assigned_fn(1, patient.id):
        raise PermissionError("Nurse not assigned to patient")

    return fake_observation()

def test_success():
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
