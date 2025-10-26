# tests/conftest.py

import sys
from pathlib import Path

import pytest
import httpx
from typing import Dict, Any

from sqlmodel import select

# Ensure the project root is importable when pytest is invoked from repo root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import auth, models
from backend.database import get_session, create_db_and_tables

# Ensure the SQLite schema exists before tests touch the DB directly.
create_db_and_tables()

# --- Configuration -----------------------------------------

# The base URL of your running FastAPI application
API_BASE_URL = "http://localhost:8000"

# Default seeded admin credentials from main.py
ADMIN_USER = "admin"
ADMIN_PASS = "Admin123"

# --- Client Fixture ----------------------------------------

@pytest.fixture(scope="session")
def api_client():
    """
    A session-scoped httpx client for making API requests.
    """
    with httpx.Client(base_url=API_BASE_URL) as client:
        yield client

# --- Helper Functions --------------------------------------

def get_auth_token(client: httpx.Client, username: str, password: str, role: str = None) -> str:
    """
    Logs in a user and returns their access token.
    """
    payload = {"username": username, "password": password}
    if role:
        payload["role"] = role

    try:
        response = client.post("/auth/login", json=payload)
        response.raise_for_status()  # Raise exception for 4xx/5xx
        return response.json()["access_token"]
    except httpx.HTTPStatusError as e:
        pytest.fail(f"Failed to get auth token for {username}. "
                    f"Status: {e.response.status_code}, Response: {e.response.text}")
    except Exception as e:
        pytest.fail(f"Login failed for {username}. Error: {e}")

def get_auth_headers(token: str) -> Dict[str, str]:
    """
    Returns an authorization header dict from a token.
    """
    return {"Authorization": f"Bearer {token}"}

# --- Internal Helpers ---------------------------------------

def _ensure_admin_unlocked():
    """Reset the seeded admin account so login-based tests stay deterministic."""
    with get_session() as session:
        admin = session.exec(select(models.User).where(models.User.username == ADMIN_USER)).first()
        if not admin:
            admin = models.User(
                username=ADMIN_USER,
                hashed_password=auth.get_password_hash(ADMIN_PASS),
                role="admin",
            )
            session.add(admin)
        else:
            admin.failed_logins = 0
            admin.locked = False
            admin.hashed_password = auth.get_password_hash(ADMIN_PASS)
            session.add(admin)
        session.commit()


# --- Reusable Token Fixtures --------------------------------

@pytest.fixture(scope="session")
def admin_token(api_client: httpx.Client) -> str:
    """
    Returns an auth token for the default admin user.
    """
    _ensure_admin_unlocked()
    return get_auth_token(api_client, ADMIN_USER, ADMIN_PASS, "admin")

@pytest.fixture(scope="session")
def admin_headers(admin_token: str) -> Dict[str, str]:
    """
    Returns auth headers for the default admin user.
    """
    return get_auth_headers(admin_token)


@pytest.fixture(autouse=True)
def reset_seeded_admin_state():
    """Ensure the seeded admin account is unlocked before each test."""
    _ensure_admin_unlocked()
    yield

# --- Test Data Setup Fixture ---------------------------------

@pytest.fixture(scope="function")
def test_data(api_client: httpx.Client, admin_headers: Dict[str, str]):
    """
    This fixture ensures a consistent state for tests. It:
    1. Creates a Doctor
    2. Creates a Nurse
    3. Creates two Patients (one assigned, one unassigned)
    4. Yields all relevant data (tokens, IDs) to the test.
    5. (Future improvement): Could add cleanup logic to delete created items.

    *Note: For a real project, this would ideally clean and re-seed
    the database. For this MVP, we'll just create unique users/patients.*
    """

    # --- Create Test Users ---
    doctor_user = "doctor_a_test"
    doctor_pass = "Doctor123"
    nurse_user = "nurse_a_test"
    nurse_pass = "Nurse123"

    try:
        # Create Doctor
        doc_payload = {"username": doctor_user, "password": doctor_pass, "role": "doctor", "assigned_patient_ids": []}
        r_doc = api_client.post("/admin/users", json=doc_payload, headers=admin_headers)
        # Ignore 400 if user already exists from a previous bad run
        if r_doc.status_code not in [201, 400]:
             r_doc.raise_for_status()

        # Create Nurse
        nurse_payload = {"username": nurse_user, "password": nurse_pass, "role": "nurse", "assigned_patient_ids": []}
        r_nurse = api_client.post("/admin/users", json=nurse_payload, headers=admin_headers)
        if r_nurse.status_code not in [201, 400]:
            r_nurse.raise_for_status()

    except httpx.HTTPStatusError as e:
        pytest.fail(f"Failed to create test users: {e.response.text}")

    # --- Get Tokens for New Users ---
    doctor_token = get_auth_token(api_client, doctor_user, doctor_pass, "doctor")
    nurse_token = get_auth_token(api_client, nurse_user, nurse_pass, "nurse")

    # --- Create Test Patients ---
    patient_1_id = "P101_TEST"
    patient_2_id = "P102_TEST"

    try:
        # --- Create or Activate Test Patients ---
        patient_ids = [patient_1_id, patient_2_id]
        patient_payloads = [
            {"patient_id": patient_1_id, "name": "John Doe (Test)", "date_of_birth": "1980-05-10"},
            {"patient_id": patient_2_id, "name": "Jane Smith (Test)", "date_of_birth": "1992-11-20"}
        ]

        for pid, payload in zip(patient_ids, patient_payloads):
            # Try to create the patient
            r_create = api_client.post("/admin/patients", json=payload, headers=admin_headers)

            # If it already exists (400), that's fine, but we MUST ensure it's active
            if r_create.status_code == 400 and "already exists" in r_create.text:
                # This ensures the patient is active for this test run
                r_activate = api_client.patch(f"/admin/patients/{pid}/status",
                                              json={"active": True}, headers=admin_headers)
                r_activate.raise_for_status()
            # If it's any other error, fail the test
            elif r_create.status_code != 201:
                r_create.raise_for_status()

    except httpx.HTTPStatusError as e:
        pytest.fail(f"Failed to create/activate test patients: {e.response.text}")

    # --- Assign Patient 1 to Nurse ---
    # We need the nurse's DB ID. We'll fetch all users and find it.
    try:
        r_users = api_client.get("/admin/users", headers=admin_headers)
        r_users.raise_for_status()
        all_users = r_users.json()

        nurse_db_id = next((u["id"] for u in all_users if u["username"] == nurse_user), None)
        if not nurse_db_id:
            pytest.fail("Could not find created test nurse to assign patient.")

        # Now, update the nurse to assign P101
        assign_payload = {
            "role": "nurse",
            "assigned_patient_ids": [patient_1_id]
        }
        r_assign = api_client.put(f"/admin/users/{nurse_db_id}", json=assign_payload, headers=admin_headers)
        r_assign.raise_for_status()

    except httpx.HTTPStatusError as e:
        pytest.fail(f"Failed to assign patient to nurse: {e.response.text}")


    # Yield all the data to the test functions
    yield {
        "doctor_token": doctor_token,
        "doctor_headers": get_auth_headers(doctor_token),
        "nurse_token": nurse_token,
        "nurse_headers": get_auth_headers(nurse_token),
        "p1_assigned_id": patient_1_id,
        "p2_unassigned_id": patient_2_id
    }
