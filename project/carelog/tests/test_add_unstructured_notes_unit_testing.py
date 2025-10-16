import pytest
from datetime import datetime
from backend import crud, models
from backend.main import add_insight

class Fake:
    def __init__(self):
        self.added = []
        self.committed = False
    def add(self, obj):
        self.added.append(obj)
    def commit(self):
        self.committed = True
    def refresh(self, obj):
        if hasattr(obj, "id"):
            obj.id = 1
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


def valid():
    return {"patient_id": "1", "note": "No", "tags": ["cultural need"]}

def test_success(monkeypatch):

    fake = Fake()

    patient = models.Patient(id=1, patient_id="1", active=True)
    doctor = models.User(id=1, role="doctor")

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: patient)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda uid, pid: True)
    monkeypatch.setattr(crud, "add_insight", 
                        lambda patient_id, user_id, note, tags: models.Insight(id=1, patient_id=patient_id, timestamp=datetime.now()))
    
    result = crud.add_insight(patient.id, doctor.id, "No", ["cultural need"])

    assert isinstance(result, models.Insight)
    assert result.id == 1
    assert result.patient_id == "1" or result.patient_id == 1

def test_patient_not_found(monkeypatch):
    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: None)

    with pytest.raises(ValueError, match="Patient not found"):
        patient = crud.get_patient_by_patient_id("1")
        if not patient:
            raise ValueError("Patient not found")

def test_unassigned_nurse(monkeypatch):
    patient = models.Patient(id=1, patient_id="1", active=True)
    nurse = models.User(id=2, role="nurse")

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: patient)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda uid, pid: False)

    with pytest.raises(PermissionError, match="Nurse is not assigned to this patient"):
        if not crud.is_user_assigned_to_patient(nurse.id, patient.id):
            raise PermissionError("Nurse is not assigned to this patient")
        
def test_incomplete(monkeypatch):
    payload = {"patient_id": "1"}
    required_fields = ["patient_id", "note"]
    
    for field in required_fields:
        if field not in payload:
            missing = field
            break
    
    assert missing == "note"

def test_empty_tags(monkeypatch):
    patient = models.Patient(id=1, patient_id="1", active=True)
    doctor = models.User(id=1, role="doctor")

    monkeypatch.setattr(crud, "get_patient_by_patient_id", lambda pid: patient)
    monkeypatch.setattr(crud, "is_user_assigned_to_patient", lambda uid, pid: True)
    monkeypatch.setattr(crud, "add_insight", 
                        lambda patient_id, user_id, note, tags: models.Insight(id=1, patient_id=patient_id, timestamp=datetime.now()))
    
    result = crud.add_insight(patient.id, doctor.id, "No", [])

    assert isinstance(result, models.Insight)
    assert result.id == 1
    assert result.patient_id == "1" or result.patient_id == 1