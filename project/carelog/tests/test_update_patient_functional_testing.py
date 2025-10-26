import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_update_patient_by_admin_sucess():
    payload = {"name": "Updated Name", "date_of_birth": "2006-10-25"}

    response = client.put("/admin/patients/P001", headers = {"Authorization": "Be"})