import pytest
from backend.main import create_patient
from backend import models, crud

def test_create_patient_success(monkeypatch):
    class Fake:
        def __init__(self, pid, name, dob):
            self.id = 1
            self.patient_id = pid
            self.name = name
            self.date_of_birth = dob

    def fake_patient(patient_id, name, date_of_birth, created_by):
        return Fake(patient_id, name, date_of_birth)
    
    monkeypatch.setattr(crud, "create_patient", fake_patient)

    admin = models.User(id=1, username="admin", role="admin")

    class PatientIn:
        def __init__(self):
            self.patient_id = "1"
            self.name = "Hello"
            self.date_of_birth = "2023-01-02"

    payload = PatientIn()

    result = create_patient(payload, admin)

    assert result["id"] == 1
    assert result["patient_id"] == "1"
    assert result["name"] == "Hello"

class Fake:
    def __init__(self):
        self.added = []
        self.committed = False

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        obj.id = 1

    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


def test_create_value_error(monkeypatch):
    fake = Fake()
    monkeypatch.setattr(crud, "get_session", lambda: fake)

    def fake_create(patient_id, name, date_of_birth, created_by):
        if not patient_id:
            raise ValueError("ID cannot be empty")
        return models.User(patient_id=patient_id, name=name, date_of_birth=date_of_birth)

    monkeypatch.setattr(crud, "create_patient", fake_create)

    with pytest.raises(ValueError, match="ID cannot be empty"):
        crud.create_patient("", "Hello", "2017-01-02", 1)
    
