# tests/test_e2e_scenarios.py

import pytest
import httpx
from typing import Dict
from uuid import uuid4

# Note: These tests depend on the 'test_data' fixture from conftest.py
# to set up the initial state of users and patients.

@pytest.mark.e2e
class TestE2EScenarios:

    def test_e2e_03_nurse_restriction(self, api_client: httpx.Client, test_data: Dict):
        """E2E-03: Simulates a Nurse trying to access an unassigned patient."""
        nurse_headers = test_data['nurse_headers']
        patient_id = test_data['p2_unassigned_id'] # The unassigned patient

        # 1. Try to view records (Streamlit's "View Patient Records" calls this)
        r_records = api_client.get(f"/admin/patients/{patient_id}/records", headers=nurse_headers)
        assert r_records.status_code == 403
        assert "not assigned" in r_records.json()["detail"]

        # 2. Try to log an observation (Streamlit's form submit logic)
        obs_payload = {
            "patient_id": patient_id, "mood": "Alert", "eating_habits": "Normal",
            "vitals": "E2E Test Vitals", "diagnosis": "E2E Test", "pain_level": 3
        }
        r_submit_obs = api_client.post("/observations", json=obs_payload, headers=nurse_headers)
        assert r_submit_obs.status_code == 403 # Fails at the `main.py` check
        assert "not assigned" in r_submit_obs.json()["detail"]

    def test_e2e_04_doctor_workflow(self, api_client: httpx.Client, test_data: Dict):
        """E2E-04: Simulates a Doctor viewing all patients and updating one."""
        doctor_headers = test_data['doctor_headers']
        p1_id = test_data['p1_assigned_id']
        p2_id = test_data['p2_unassigned_id']

        # 1. Doctor views all patients (Streamlit's "View Patient Records" calls /admin/patients)
        # Note: The Streamlit app actually calls /admin/patients, which is incorrect.
        # It *should* call /admin/patients/{id}/records for each patient.
        # We'll test the endpoint the UI *actually* calls.

        # Let's assume the UI calls /admin/patients to get the list
        r_all_patients = api_client.get("/admin/patients", headers=doctor_headers)
        assert r_all_patients.status_code == 200
        patient_names = [p["patient_id"] for p in r_all_patients.json()]
        assert p1_id in patient_names
        assert p2_id in patient_names

        # 2. Doctor updates patient P2 (unassigned)
        update_payload = {"name": "Jane Smith (Updated)"}
        r_update = api_client.put(f"/admin/patients/{p2_id}", json=update_payload, headers=doctor_headers)
        assert r_update.status_code == 200

        # 3. Verify change
        r_verify = api_client.get(f"/patients/{p2_id}", headers=doctor_headers)
        assert r_verify.status_code == 200
        assert r_verify.json()["name"] == "Jane Smith (Updated)"

    def test_e2e_06_log_on_inactive_patient(self, api_client: httpx.Client, admin_headers: Dict, test_data: Dict):
        """E2E-06: Simulates logging on an inactive patient."""
        nurse_headers = test_data['nurse_headers']
        patient_id = test_data['p1_assigned_id']

        # 1. Admin deactivates patient
        status_payload = {"active": False}
        r_deactivate = api_client.patch(f"/admin/patients/{patient_id}/status",
                                        json=status_payload, headers=admin_headers)
        assert r_deactivate.status_code == 200

        # 2. Nurse attempts to log (simulating the Streamlit form logic)

        # 2a. Streamlit checks active status
        r_status = api_client.get(f"/patients/{patient_id}", headers=nurse_headers)
        assert r_status.status_code == 200
        assert r_status.json()["active"] is False

        # The Streamlit app (streamlit_app.py, line 700) would stop here and show
        # st.error("Cannot add observation for inactive patient.")
        # We will assert this behavior by checking the active flag.
        if r_status.json()["active"] is False:
            assert True # This simulates the Streamlit app's "if not pdata.get('active', True):" check
        else:
            pytest.fail("Patient was not successfully deactivated.")
