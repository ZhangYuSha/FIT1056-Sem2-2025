# tests/conftest.py

"""
Shared Pytest Fixtures and Helpers
==================================

This module defines shared fixtures and helper functions used across the
CareLog test suite. It simplifies test setup by providing reusable components
for making API requests, managing authentication, and setting up test data.

Fixtures:
---------
- `api_client`: A session-scoped `httpx.Client` for making API requests.
- `admin_token`: An authentication token for the default admin user.
- `admin_headers`: Authorization headers for the default admin user.
- `reset_seeded_admin_state`: An auto-used fixture to unlock the admin account.
- `test_data`: Sets up a consistent state with a doctor, nurse, and patients.

Helpers:
--------
- `get_auth_token`: Logs in a user and returns their access token.
- `get_auth_headers`: Creates authorization headers from a token.
- `_ensure_admin_unlocked`: Resets the admin account's lock status.

This setup ensures that tests are deterministic and independent.
"""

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
    Provides a session-scoped `httpx.Client` for making API requests.

    This fixture is scoped to the entire test session, meaning a single
    client is created and reused for all tests, which is more efficient
    than creating a new client for every test function.

    Yields:
        httpx.Client: An initialized httpx client with the `base_url`
                      set to the running API (http://localhost:8000).
    """
    with httpx.Client(base_url=API_BASE_URL) as client:
        yield client

# --- Helper Functions --------------------------------------

def get_auth_token(client: httpx.Client, username: str, password: str, role: str = None) -> str:
    """
    Logs in a user and returns their access token.

    This is a helper function used by fixtures to authenticate. It will
    force the test suite to fail if login is unsuccessful, as this
    indicates a broken setup state.

    Args:
        client: The `httpx.Client` to use for the request.
        username: The username to log in with.
        password: The password to log in with.
        role: The optional role to specify during login.

    Raises:
        pytest.fail: If the login request fails (e.g., 401, 403, 500).

    Returns:
        The JWT access token string.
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
    Creates an 'Authorization' header dictionary from a token.

    Args:
        token: The JWT access token.

    Returns:
        A dictionary formatted for use in `httpx` headers.
    """
    return {"Authorization": f"Bearer {token}"}

# --- Internal Helpers ---------------------------------------

def _ensure_admin_unlocked():
    """
    Resets the seeded admin account to a known-good, unlocked state.

    This is a critical helper to prevent test pollution. If a test
    (e.g., `test_a10_account_lockout`) locks the admin account, this
    function ensures it is unlocked and the password is correct
    before the next test runs.

    It directly accesses the database session to:
    1. Find the 'admin' user (or create it if it's missing).
    2. Reset `failed_logins` to 0.
    3. Set `locked` to False.
    4. Reset the password to the known `ADMIN_PASS`.
    """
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
    Provides a session-scoped auth token for the default admin user.

    This fixture ensures the admin account is unlocked at the *start*
    of the test session and then fetches a valid JWT token.

    Args:
        api_client: The session-scoped API client.

    Returns:
        A valid JWT access token for the 'admin' user.
    """
    _ensure_admin_unlocked()
    return get_auth_token(api_client, ADMIN_USER, ADMIN_PASS, "admin")

@pytest.fixture(scope="session")
def admin_headers(admin_token: str) -> Dict[str, str]:
    """
    Provides session-scoped auth headers for the default admin user.

    A simple convenience fixture that depends on `admin_token`.

    Args:
        admin_token: The admin's auth token from the `admin_token` fixture.

    Returns:
        The 'Authorization' header dictionary.
    """
    return get_auth_headers(admin_token)


@pytest.fixture(autouse=True)
def reset_seeded_admin_state():
    """
    Auto-use fixture to reset the admin account state before *each test*.

    This fixture is the primary mechanism for preventing test pollution
    from the account lockout test. It automatically runs before every
    test function (due to `autouse=True` and default function scope)
    and calls `_ensure_admin_unlocked` to guarantee the 'admin' user
    is always in a valid, unlocked state.
    """
    _ensure_admin_unlocked()
    yield

# --- Test Data Setup Fixture ---------------------------------

@pytest.fixture(scope="function")
def test_data(api_client: httpx.Client, admin_headers: Dict[str, str]):
    """
    Provides a clean, function-scoped test environment with standard users.

    This fixture is requested by most functional tests. It runs *per test*
    (scope="function") to create a consistent and isolated set of data:

    - Creates User: 'doctor_a_test' (Role: doctor)
    - Creates User: 'nurse_a_test' (Role: nurse)
    - Creates Patient: 'P101_TEST' (Active: True)
    - Creates Patient: 'P102_TEST' (Active: True)
    - Assigns 'P101_TEST' to 'nurse_a_test'.

    It handles cases where data might exist from a previous failed run
    by ignoring "already exists" errors and ensuring patients are "active".

    Args:
        api_client: The session-scoped API client.
        admin_headers: Auth headers for the admin.

    Yields:
        A dictionary containing:
            - 'doctor_token' (str)
            - 'doctor_headers' (dict)
            - 'nurse_token' (str)
            - 'nurse_headers' (dict)
            - 'p1_assigned_id' (str) - Patient assigned to the nurse.
            - 'p2_unassigned_id' (str) - Patient *not* assigned.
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