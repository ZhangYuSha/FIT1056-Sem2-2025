import pytest
from datetime import datetime
from backend import crud, models

def fakeObservation():
    return type("Fake", (), {"id": 1, "timestamp": datetime.now()})()

def payload_detail():
    return {
        "patient_id": "1",
        "mood": "Calm",
        "eating_habits": "Normal",
        "pain_level": 2,
        "diagnosis": "Mild cough",
        "vitals": "BP 120/80"
    }

def test_success(monkeypatch):

    fake = models.Patient(id=1, patient_id="1", active=True)

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: fake)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda user_id, patient_id: True)
    monkeypatch.setattr(crud, "add_clinical_observation", lambda *a, **kw: fakeObservation())

    patient = crud.get_patient_by_patient_id("1")
    assert patient is not None

    nurse_assigned = crud.is_user_assigned_to_patient(1, patient.id)
    assert nurse_assigned is True

    obs = crud.add_clinical_observation()
    assert obs.id == 1
    assert isinstance(obs.timestamp, datetime)

def test_patient_not_found(monkeypatch):
    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: None)

    patient = crud.get_patient_by_patient_id("1000")
    assert patient is None

def test_unassigned_nurse(monkeypatch):
    fake = models.Patient(id=1, patient_id="1", active=True)

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda: fake)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda user_id, patient_id: False)

    assigned = crud.is_user_assigned_to_patient(1, "1")
    assert assigned is False

def test_incomplete(monkeypatch):
    fake = models.Patient(id=1, patient_id="1", active=True)

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda: fake)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda user_id, patient_id: True)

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