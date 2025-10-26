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
        payload_fail = {"username": "admin", "password": "wrongpassword"}

        # 1. Fail 5 times
        for _ in range(5):
            response_fail = api_client.post("/auth/login", json=payload_fail)
            assert response_fail.status_code == 401

        # 2. Succeed on 6th attempt (should be locked)
        payload_ok = {"username": "admin", "password": "Admin123"}
        response_ok = api_client.post("/auth/login", json=payload_ok)

        assert response_ok.status_code == 403
        assert "Account locked" in response_ok.json()["detail"]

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
