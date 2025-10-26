import pytest
import httpx
from typing import Dict
from uuid import uuid4

# --- Test Group A: Authentication & Password Policy ---

@pytest.mark.api
@pytest.mark.auth
class TestAuthentication:

    def test_a01_valid_login(self, api_client: httpx.Client):
        """A-01: (EP Valid) Valid Login"""
        payload = {"username": "admin", "password": "Admin123"}
        response = api_client.post("/auth/login", json=payload)
        assert response.status_code == 200
        assert "access_token" in response.json()

    @pytest.mark.parametrize("user, pwd, detail", [
        ("admin", "wrongpass", "Invalid credentials"),     # A-03: Invalid Password
        ("nonexistent", "Admin123", "Invalid credentials"), # A-02: Invalid User
    ])
    def test_a02_invalid_login(self, api_client: httpx.Client, user, pwd, detail):
        """A-02, A-03: (EP Invalid) Invalid User / Password"""
        payload = {"username": user, "password": pwd}
        response = api_client.post("/auth/login", json=payload)
        assert response.status_code == 401
        assert response.json()["detail"] == detail

    def test_a04_role_mismatch(self, api_client: httpx.Client):
        """A-04: (EP Invalid) Role Mismatch (NFR04)"""
        payload = {"username": "admin", "password": "Admin123", "role": "nurse"}
        response = api_client.post("/auth/login", json=payload)
        assert response.status_code == 403
        assert response.json()["detail"] == "Role mismatch"

    @pytest.mark.parametrize(
        "username,password,expected_status,detail_fragment",
        [
            ("user_bva_1", "Pass123", 422, "at least 8 characters"),
            ("user_bva_2", "Pass1234", 201, None),
            ("user_ep_1", "pass1234", 400, "uppercase"),
            ("user_ep_2", "Password", 400, "1 number"),
        ],
    )
    def test_a05_password_policy(
        self,
        api_client: httpx.Client,
        admin_headers: Dict[str, str],
        username: str,
        password: str,
        expected_status: int,
        detail_fragment: str,
    ):
        """A-05 to A-08: Password validation returns expected status/error text."""

        unique_username = f"{username}_{uuid4().hex[:6]}"
        payload = {"username": unique_username, "password": password, "role": "nurse"}
        response = api_client.post("/admin/users", json=payload, headers=admin_headers)
        assert response.status_code == expected_status

        # When validation fails, ensure the error payload mentions the expected rule.
        if expected_status >= 400 and detail_fragment:
            body = response.json()
            if isinstance(body, dict):
                detail_text = body.get("detail")
            else:
                detail_text = body
            assert detail_fragment in str(detail_text)

    def test_a10_account_lockout(self, api_client: httpx.Client):
        """A-10: (State) Account Lockout (NFR02)"""
        username = f"lockout_user_{uuid4().hex[:6]}"
        password = f"Lockout123"

        # 1. Create user
        payload = {"username": username, "password": password, "role": "nurse"}
        r_create = api_client.post("/admin/users", json=payload, headers={"Authorization": "Bearer " +
                                                                           api_client.post(
                                                                               "/auth/login",
                                                                                 json={"username": "admin", "password": "Admin123"}
                                                                                ).json()["access_token"]})
        assert r_create.status_code == 201

        # 2. Fail login 5 times
        for _ in range(5):
            r_fail = api_client.post("/auth/login", json={"username": username, "password": "WrongPass"})
            assert r_fail.status_code == 401
        # 3. 6th attempt should indicate account is locked
        r_locked = api_client.post("/auth/login", json={"username": username, "password": password})
        assert r_locked.status_code == 403
        assert "Account locked" in r_locked.json()["detail"]

        # Cleanup: Delete the test user
        admin_token = api_client.post("/auth/login", json={"username": "admin", "password": "Admin123"})
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        api_client.delete(f"/admin/users/{username}", headers=admin_headers)

# --- Test Group B: Role-Based Access Control (RBAC) ---

@pytest.mark.api
@pytest.mark.auth
class TestRBAC:

    def test_b01_mc_dc_nurse_assigned(self, api_client: httpx.Client, test_data: Dict):
        """B-01: (MC/DC) (Role=Nurse, IsAssigned=True) -> 200 OK"""
        url = f"/patients/{test_data['p1_assigned_id']}"
        response = api_client.get(url, headers=test_data['nurse_headers'])
        assert response.status_code == 200

    def test_b02_mc_dc_nurse_unassigned(self, api_client: httpx.Client, test_data: Dict):
        """B-02: (MC/DC) (Role=Nurse, IsAssigned=False) -> 403 Forbidden"""
        url = f"/patients/{test_data['p2_unassigned_id']}"
        response = api_client.get(url, headers=test_data['nurse_headers'])
        assert response.status_code == 403
        assert "not assigned" in response.json()["detail"]

    def test_b03_mc_dc_doctor_unassigned(self, api_client: httpx.Client, test_data: Dict):
        """B-03: (MC/DC) (Role=Doctor, IsAssigned=False) -> 200 OK"""
        url = f"/patients/{test_data['p2_unassigned_id']}"
        response = api_client.get(url, headers=test_data['doctor_headers'])
        assert response.status_code == 200

    @pytest.mark.parametrize("role, headers_key", [
        ("Nurse", "nurse_headers"),   # B-04
        ("Doctor", "doctor_headers"), # B-05
    ])
    def test_b04_admin_route_protection(self, api_client: httpx.Client, test_data: Dict,
                                     role, headers_key):
        """B-04, B-05: (EP Invalid) Non-admins cannot access admin routes"""
        response = api_client.get("/admin/users", headers=test_data[headers_key])
        assert response.status_code == 403

    def test_b06_admin_route_access(self, api_client: httpx.Client, admin_headers: Dict):
        """B-06: (EP Valid) Admin can access admin routes"""
        response = api_client.get("/admin/users", headers=admin_headers)
        assert response.status_code == 200

# --- Test Group C: Record Management & Validation ---

@pytest.mark.api
@pytest.mark.records
class TestRecordManagement:

    PATIENT_ID = "P_REC_MGMT_TEST"

    @pytest.fixture(scope="class", autouse=True)
    def setup_patient(self, api_client: httpx.Client, admin_headers: Dict):
        """Create a patient for this test class."""
        payload = {"patient_id": self.PATIENT_ID, "name": "Record Mgmt", "date_of_birth": "2000-01-01"}
        api_client.post("/admin/patients", json=payload, headers=admin_headers)
        yield
        # No cleanup, assume test DB

    def test_c02_create_duplicate_patient(self, api_client: httpx.Client, admin_headers: Dict):
        """C-02: (EP Invalid) Create Duplicate Patient (FR06-AC#2)"""
        payload = {"patient_id": self.PATIENT_ID, "name": "Duplicate", "date_of_birth": "2000-01-01"}
        response = api_client.post("/admin/patients", json=payload, headers=admin_headers)
        assert response.status_code == 400
        assert response.json()["detail"] == "Patient ID already exists"

    def test_c03_log_on_inactive_patient(self, api_client: httpx.Client, admin_headers: Dict, test_data: Dict):
        """C-03, C-04: (EP Invalid) Log Observation/Insight on Inactive Patient"""
        # 1. Deactivate patient
        status_payload = {"active": False}
        r_deactivate = api_client.patch(f"/admin/patients/{self.PATIENT_ID}/status",
                                        json=status_payload, headers=admin_headers)
        assert r_deactivate.status_code == 200

        # 2. Try to log observation
        obs_payload = {
            "patient_id": self.PATIENT_ID, "mood": "Calm", "eating_habits": "Normal",
            "vitals": "Test", "diagnosis": "Test"
        }
        r_obs = api_client.post("/observations", json=obs_payload, headers=test_data['doctor_headers'])
        assert r_obs.status_code == 400
        assert "inactive" in r_obs.json()["detail"]

        # 3. Try to log insight
        ins_payload = {"patient_id": self.PATIENT_ID, "note": "Test", "tags": []}
        r_ins = api_client.post("/insights", json=ins_payload, headers=test_data['doctor_headers'])
        assert r_ins.status_code == 400
        assert "inactive" in r_ins.json()["detail"]

    @pytest.mark.parametrize("pain_level, expected_code", [
        (0, 422),  # C-05: BVA (Min-1)
        (1, 200),  # C-06: BVA (Min)
        (10, 200), # C-07: BVA (Max)
        (11, 422), # C-08: BVA (Max+1)
    ])
    def test_c05_pain_scale_bva(self, api_client: httpx.Client, test_data: Dict, pain_level, expected_code):
        """C-05 to C-08: (BVA) Pain Level Scale Validation (FR11)"""
        payload = {
            "patient_id": test_data['p1_assigned_id'], "mood": "Calm", "eating_habits": "Normal",
            "vitals": "Test", "pain_level": pain_level, "diagnosis": None
        }
        response = api_client.post("/observations", json=payload, headers=test_data['doctor_headers'])
        assert response.status_code == expected_code

    def test_c09_vitals_required(self, api_client: httpx.Client, test_data: Dict):
        """C-09: (EP Invalid) Vitals field is required (FR10-AC#3)"""
        payload = {
            "patient_id": test_data['p1_assigned_id'], "mood": "Calm", "eating_habits": "Normal",
            "vitals": "  ", "diagnosis": "Test" # Empty string
        }
        response = api_client.post("/observations", json=payload, headers=test_data['doctor_headers'])
        assert response.status_code == 400
        assert "Vitals cannot be empty" in response.json()["detail"]

    def test_c10_duplicate_observation(self, api_client: httpx.Client, test_data: Dict):
        """(FR12) API should prevent exact duplicate clinical observations."""
        payload = {
            "patient_id": test_data['p1_assigned_id'], "mood": "Irritable", "eating_habits": "Reduced",
            "vitals": "Duplicate test vitals", "pain_level": 8, "diagnosis": "Duplicate Test"
        }

        # 1. First post should succeed
        r_first = api_client.post("/observations", json=payload, headers=test_data['doctor_headers'])
        assert r_first.status_code == 200

        # 2. Second post with exact same data should fail
        r_second = api_client.post("/observations", json=payload, headers=test_data['doctor_headers'])
        assert r_second.status_code == 400
        assert "Duplicate clinical observation" in r_second.json()["detail"]

    def test_c11_duplicate_insight(self, api_client: httpx.Client, test_data: Dict):
        """(FR13) API should prevent exact duplicate insights (note + tags)."""
        # reset test data to avoid interference

        payload = {
            "patient_id": test_data['p1_assigned_id'],
            "note": "This is a duplicate insight test.",
            "tags": ["cultural need", "family-related"]
        }

        # 1. First post should succeed
        r_first = api_client.post("/insights", json=payload, headers=test_data['doctor_headers'])
        assert r_first.status_code == 200

        # 2. Second post with exact same data should fail
        r_second = api_client.post("/insights", json=payload, headers=test_data['doctor_headers'])
        assert r_second.status_code == 400
        assert "Duplicate insight" in r_second.json()["detail"]

    def test_c12_insight_same_note_different_tags_is_not_duplicate(self, api_client: httpx.Client, test_data: Dict):
        """(FR13) API should ALLOW insights with the same note but different tags."""
        base_note = f"Unique note {uuid4().hex[:6]}"
        payload_1 = {
            "patient_id": test_data['p1_assigned_id'],
            "note": base_note,
            "tags": ["cultural need"]
        }
        payload_2 = {
            "patient_id": test_data['p1_assigned_id'],
            "note": base_note,
            "tags": ["family-related"] # Different tags
        }

        # 1. First post should succeed
        r_first = api_client.post("/insights", json=payload_1, headers=test_data['doctor_headers'])
        assert r_first.status_code == 200

        # 2. Second post with different tags should ALSO succeed
        r_second = api_client.post("/insights", json=payload_2, headers=test_data['doctor_headers'])
        assert r_second.status_code == 200

    @pytest.mark.parametrize("payload, expected_code, detail_fragment", [
        # (NFR26 / Pydantic Enum Validation)
        ({"mood": "Happy", "eating_habits": "Normal", "vitals": "Test"}, 422, "Input should be"),
        ({"mood": "Calm", "eating_habits": "A Lot", "vitals": "Test"}, 422, "Input should be"),
        # (main.py:271) Insight note cannot be empty
        ({"note": "  ", "tags": []}, 422, "Note is required"),
    ])
    def test_c13_record_input_validation(self, api_client: httpx.Client, test_data: Dict,
                                          payload, expected_code, detail_fragment):
        """(NFR26) Test for invalid Enum values and empty/whitespace notes."""
        headers = test_data['doctor_headers']
        pid = test_data['p1_assigned_id']

        if "vitals" in payload: # It's an observation
            payload["patient_id"] = pid
            if "diagnosis" not in payload: payload["diagnosis"] = None
            r = api_client.post("/observations", json=payload, headers=headers)
        else: # It's an insight
            payload["patient_id"] = pid
            r = api_client.post("/insights", json=payload, headers=headers)

        assert r.status_code == expected_code
        assert detail_fragment in r.text

    def test_c14_observation_has_timestamp(self, api_client: httpx.Client, test_data: Dict):
        """(FR12) Verify that a created observation includes an automatic timestamp."""
        payload = {
            "patient_id": test_data['p1_assigned_id'], "mood": "Calm", "eating_habits": "Normal",
            "vitals": f"Timestamp test {uuid4().hex[:6]}", "pain_level": 5, "diagnosis": "Timestamp"
        }

        r_create = api_client.post("/observations", json=payload, headers=test_data['doctor_headers'])
        assert r_create.status_code == 200

        # Verify the timestamp by fetching the record
        r_records = api_client.get(f"/admin/patients/{test_data['p1_assigned_id']}/records",
                                   headers=test_data['doctor_headers'])
        assert r_records.status_code == 200

        new_obs_list = [
            obs for obs in r_records.json()["observations"]
            if obs["vitals"] == payload["vitals"]
        ]

        assert len(new_obs_list) == 1, "Created observation was not found"
        assert "timestamp" in new_obs_list[0]
        assert new_obs_list[0]["timestamp"] is not None
        # A basic check for ISO format (e.g., "2025-10-26T12:34:56.789012")
        assert len(new_obs_list[0]["timestamp"]) > 20
        assert "T" in new_obs_list[0]["timestamp"]

