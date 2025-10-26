import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import pytest
from backend.app.routes.admin_routes import update_patient

class FakePatient:
    def __init__(self):
        self.id = 1
        self.patient_id = "P001"
        self.name = "Emily"
        self.date_of_birth = "2006-10-25"
        self.active = True

class FakeDB:
    def __init__(self):
        self.patient = FakePatient()
        self.committed = False
        self.added = []

    def query(self, model):
        return self
    
    def filter(self, cond):
        return self
    
    def first(self):
        return self.patient
    
    def add(self, obj):
        self.added.append(obj)
    
    def commit(self):
        self.committed = True

class FakeUser:
    def __init__(self, role, id = 15):
        self.role = role
        self.id = id

class FakePayload:
    def __init__(self, name = None, date_of_birth = None, active = True):
        self.name = name 
        self.date_of_birth = date_of_birth
        self.active = active

def test_update_patient_by_admin_success(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "admin")
    payload = FakePayload(name = "Emma Updated", date_of_birth="2000-01-05")
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert result["message"] == "Patient updated"
    assert fake_db.patient.name == "Emma Updated"
    assert fake_db.patient.date_of_birth == "2000-01-05"
    assert fake_db.committed

def test_update_only_patient_name_by_admin_suceess(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "admin")
    payload = FakePayload(name = "Emma Updated")
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert result["message"] == "Patient updated"
    assert fake_db.patient.name == "Emma Updated"
    assert fake_db.committed

def test_update_only_patient_dob_by_admin_success(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "admin")
    payload = FakePayload(date_of_birth="2000-01-05")
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert result["message"] == "Patient updated"
    assert fake_db.patient.date_of_birth == "2000-01-05"
    assert fake_db.committed

def test_update_patient_no_changes_by_admin(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "admin")
    payload = FakePayload(name = None, date_of_birth=None)
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert fake_db.patient.name == "Emily"
    assert fake_db.patient.date_of_birth == "2006-10-25"
    assert fake_db.committed

def test_update_patient_incorrect_dob_by_admin_negative(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "admin")
    payload = FakePayload(date_of_birth="2001/01/05")
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert fake_db.patient.date_of_birth == "2006-10-25"
    assert fake_db.committed

def test_update_patient_by_doctor(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "doctor")
    payload = FakePayload(name = "Emma Updated", date_of_birth="2000-01-05")
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert result["message"] == "Patient updated"
    assert fake_db.patient.name == "Emma Updated"
    assert fake_db.patient.date_of_birth == "2000-01-05"
    assert fake_db.committed

def test_update_patient_by_nurse_success(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "nurse")
    monkeypatch.setattr("backend.app.routes.admin_routes.crud.is_user_assigned_to_patient",lambda user_id, patient_id: True)
    payload = FakePayload(name = "Emma Updated", date_of_birth="2000-01-05")
    
    result = update_patient("P001", payload, db = fake_db, current_user=fake_user)

    assert result["message"] == "Patient updated"
    assert fake_db.patient.name == "Emma Updated"
    assert fake_db.patient.date_of_birth == "2000-01-05"
    assert fake_db.committed

def test_update_not_assigned_patient_by_nurse_negative(monkeypatch):
    fake_db = FakeDB()
    fake_user = FakeUser(role = "nurse")
    monkeypatch.setattr("backend.app.routes.admin_routes.crud.is_user_assigned_to_patient",lambda user_id, patient_id: False)
    payload = FakePayload(name = "Update fail", date_of_birth="2000-01-05")
    
    try:
        update_patient("P001", payload, db = fake_db, current_user=fake_user)
    except Exception:
        pass

    assert fake_db.patient.name == "Emily"
    assert fake_db.patient.date_of_birth == "2006-10-25"
    assert fake_db.committed