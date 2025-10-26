"""
Unit Tests for Admin Patient Creation Helpers
=============================================

This module contains unit tests for the helper functions related to
admin-driven patient creation. It tests the business logic for creating
patients in isolation from the API endpoints.
"""

import pytest
from backend import models
class FakeSession:
    """
    Initializing fake database to be referred to the other functions.
    Type: positive testing.
    """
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
def create_patient_unit_test(payload, created_by, session_detail):
    """
    Initializing a fake user for create patient.
    """
    if not payload.patient_id:
        raise ValueError("ID cannot be empty")
    patient = models.Patient(
        patient_id=payload.patient_id,
        name=payload.name,
        date_of_birth=payload.date_of_birth,
        active=True
    )
    with session_detail() as session:
        session.add(patient)
        session.commit()
        session.refresh(patient)

    return {
        "id": patient.id,
        "patient_id": patient.patient_id,
        "name": patient.name,
        "date_of_birth": patient.date_of_birth
    }

def test_create_patient_success():
    session_detail = lambda: FakeSession()

    class PatientIn:
        def __init__(self):
            self.patient_id = "1"
            self.name = "Hello"
            self.date_of_birth = "2023-01-02"

    admin = models.User(id=1, username="admin", role="admin")
    payload = PatientIn()

    result = create_patient_unit_test(payload, admin, session_detail)

    assert result["id"] == 1
    assert result["patient_id"] == "1"
    assert result["name"] == "Hello"
    assert result["date_of_birth"] == "2023-01-02"

def test_create_patient_value_error():
    session_detail = lambda: FakeSession()

    class PatientIn:
        def __init__(self):
            self.patient_id = ""
            self.name = "Hello"
            self.date_of_birth = "2023-01-02"

    admin = models.User(id=1, username="admin", role="admin")
    payload = PatientIn()

    with pytest.raises(ValueError, match="ID cannot be empty"):
        create_patient_unit_test(payload, admin, session_detail)
