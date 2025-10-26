"""
CareLog Backend - Main Application
==================================

This module defines the FastAPI application for the CareLog system.
It handles user authentication, patient management, clinical observations,
insight logging, and access control for various user roles (Admin, Doctor, Nurse).

Each section is heavily documented for clarity, making it understandable even
for those without coding experience.

Key Responsibilities:
----------------------
1. Initialize the FastAPI backend and database tables.
2. Define authentication and login logic.
3. Implement patient creation and retrieval endpoints.
4. Manage clinical observations and insights.
5. Enforce role-based access control for sensitive operations.
6. Provide predefined options (tags, observation choices) for front-end use.

"""

from fastapi import FastAPI, Depends, HTTPException
from sqlmodel import select
from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional, List

from .database import create_db_and_tables, get_session
from . import models, auth, crud
from .app.routes import admin_routes
from .app.deps import require_role

# -----------------------------------------------------------------------------
# App Initialization
# -----------------------------------------------------------------------------

app = FastAPI(title="CareLog Backend")

# Include routes for admin-related operations (e.g., managing users or settings)
app.include_router(admin_routes.router)

# Create or update the database tables at startup
create_db_and_tables()

# -----------------------------------------------------------------------------
# Seed Admin User (for development/testing convenience)
# -----------------------------------------------------------------------------
# Automatically creates a default admin user when the app first runs.
# This ensures developers and testers can log in immediately without manual setup.

with get_session() as s:
    if not s.exec(select(models.User)).first():
        admin = models.User(
            username="admin",
            hashed_password=auth.get_password_hash("Admin123"),
            role="admin",
        )
        s.add(admin)
        s.commit()

# -----------------------------------------------------------------------------
# Authentication Endpoints
# -----------------------------------------------------------------------------

class LoginIn(BaseModel):
    """
    Represents the expected input for the `/auth/login` endpoint.

    Attributes:
    -----------
    username : str
        The user's username.
    password : str
        The user's plaintext password.
    role : Optional[str]
        (Optional) Role validation. Used to ensure that the user logs in under the correct role type.
    """
    username: str
    password: str
    role: Optional[str] = None


@app.post("/auth/login")
def login(payload: LoginIn):
    """
    Authenticate a user and return a JWT token.

    Workflow:
    ---------
    1. Checks username and password against stored credentials.
    2. (Optional) Validates that the user's role matches the provided role.
    3. Generates a secure token containing user details and permissions.

    Raises:
    -------
    HTTPException:
        - 401: Invalid credentials.
        - 403: Role mismatch.
    """
    with get_session() as session:
        user = auth.authenticate_user(session, payload.username, payload.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if payload.role and payload.role.lower() != user.role.lower():
            raise HTTPException(status_code=403, detail="Role mismatch")

        token = auth.create_access_token({
            "sub": user.username,
            "role": user.role,
            "user_id": user.id
        })

        return {
            "access_token": token,
            "token_type": "bearer",
            "role": user.role,
            "user_id": user.id
        }

# -----------------------------------------------------------------------------
# Patient Management
# -----------------------------------------------------------------------------

class PatientIn(BaseModel):
    """
    Represents the input model for creating a new patient record.
    Only admins are allowed to create new patients.

    Attributes:
    -----------
    patient_id : str
        Unique identifier for the patient (e.g., hospital ID).
    name : str
        Patient's full name.
    date_of_birth : Optional[str]
        Date of birth in string format (YYYY-MM-DD).
    """
    patient_id: str
    name: str
    date_of_birth: Optional[str] = None

require_role_admin = require_role("admin")

@app.post("/patients")
def create_patient(payload: PatientIn, current_user: models.User = Depends(require_role_admin)):
    """
    Create a new patient record (Admin only).

    Steps:
    ------
    1. Validates the admin's access.
    2. Creates a new patient entry via the CRUD layer.
    3. Returns the newly created patient details.
    """
    try:
        p = crud.create_patient(payload.patient_id, payload.name, payload.date_of_birth, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"id": p.id, "patient_id": p.patient_id, "name": p.name}


@app.get("/patients/{patient_id}")
def get_patient(patient_id: str, current_user: models.User = Depends(require_role("admin", "doctor", "nurse"))):
    """
    Retrieve patient details by their unique `patient_id`.

    Access Rules:
    -------------
    - Admins: Can view all patients.
    - Doctors: Can view all patients.
    - Nurses: Can only view patients assigned to them.

    Raises:
    -------
    HTTPException:
        - 404: Patient not found.
        - 403: Unauthorized access (for nurses not assigned to patient).
    """
    patient = crud.get_patient_by_patient_id(patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    if current_user.role == "nurse" and not crud.is_user_assigned_to_patient(current_user.id, patient.id):
        raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")

    return {
        "id": patient.id,
        "patient_id": patient.patient_id,
        "name": patient.name,
        "date_of_birth": patient.date_of_birth,
        "active": patient.active,
    }

# -----------------------------------------------------------------------------
# Clinical Observation Logging
# -----------------------------------------------------------------------------

class MoodOption(str, Enum):
    """Predefined mood options for a patient's observation."""
    ALERT = "Alert"
    DROWSY = "Drowsy"
    IRRITABLE = "Irritable"
    CALM = "Calm"


class EatingOption(str, Enum):
    """Predefined eating habit categories."""
    NORMAL = "Normal"
    REDUCED = "Reduced"
    NIL_BY_MOUTH = "Nil by mouth"


class ObsIn(BaseModel):
    """
    Represents clinical observation input data.

    Attributes:
    -----------
    patient_id : str
        Patient's external ID information.
    mood : MoodOption
        Patient's current mood.
    eating_habits : EatingOption
        Eating behavior assessment.
    pain_level : Optional[int]
        Pain score (1-10 scale), scaling, could skip.
    diagnosis : Optional[str]
        Short description of any observed diagnosis.
    vitals : str
        Summary of vital signs.
    """
    patient_id: str
    mood: MoodOption
    eating_habits: EatingOption
    pain_level: Optional[int] = Field(default=None, ge=1, le=10)
    diagnosis: Optional[str]
    vitals: str = Field(min_length=1)

require_doctor_or_nurse = require_role("doctor", "nurse")


@app.post("/observations")
def add_observation(payload: ObsIn, current_user: models.User = Depends(require_doctor_or_nurse)):
    """
    Add a new clinical observation for a patient.

    Access Rules:
    -------------
    - Doctors: Can add observations for any patient.
    - Nurses: Can only add for assigned patients.

    Validations:
    ------------
    - Patient must exist.
    - Vitals field cannot be empty.
    """
    p = crud.get_patient_by_patient_id(payload.patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    if not p.active:
        raise HTTPException(status_code=400, detail="Cannot log observations for inactive patients")

    if current_user.role == "nurse" and not crud.is_user_assigned_to_patient(current_user.id, p.id):
        raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")

    if not payload.vitals.strip():
        raise HTTPException(status_code=400, detail="Vitals cannot be empty")

    try:
        obs = crud.add_clinical_observation(
            p.id, current_user.id,
            mood=payload.mood,
            eating_habits=payload.eating_habits,
            pain_level=payload.pain_level,
            diagnosis=payload.diagnosis,
            vitals=payload.vitals
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"observation_id": obs.id, "timestamp": obs.timestamp.isoformat()}

# -----------------------------------------------------------------------------
# Unstructured Insight Logging
# -----------------------------------------------------------------------------

class InsightIn(BaseModel):
    """
    Represents the model for submitting an insight or observation note.

    Attributes:
    -----------
    patient_id : str
        Patient ID to associate the note with.
    note : str
        Unstructured note written by a doctor or nurse.
    tags : Optional[List[str]]
        List of tags describing the insight (e.g., "dietary restriction").
    """
    patient_id: str
    note: str
    tags: Optional[List[str]] = []

@app.post("/insights")
def add_insight(payload: InsightIn, current_user: models.User = Depends(require_doctor_or_nurse)):
    """
    Add a free-form insight/note about a patient (doctor or nurse only).

    Notes:
    ------
    Insights are used for contextual understanding of patient conditions,
    preferences, or non-clinical needs.
    """
    p = crud.get_patient_by_patient_id(payload.patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    # <-- ADDED: prevent adding insights for inactive patients (same behavior as observations)
    if not p.active:
        raise HTTPException(status_code=400, detail="Cannot log insights for inactive patients")

    if not payload.note or not payload.note.strip():
        raise HTTPException(status_code=422, detail="Note is required")

    if current_user.role == "nurse" and not crud.is_user_assigned_to_patient(current_user.id, p.id):
        raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")

    tags_csv = ",".join(payload.tags or [])
    try:
        insight = crud.add_insight(p.id, current_user.id, payload.note, tags_csv)
    except ValueError as e:
        if "Duplicate insight" in str(e):
            raise HTTPException(status_code=400, detail="Duplicate insight")
        else:
            raise

    return {"insight_id": insight.id, "timestamp": insight.timestamp.isoformat()}

# -----------------------------------------------------------------------------
# Utility Endpoints
# -----------------------------------------------------------------------------

@app.get("/tags")
def get_tags():
    """
    Fetch the predefined list of available tags.

    These tags help categorize patient insights and
    standardize documentation for staff.
    """
    return {
        "tags": [
            "dietary restriction",
            "religious preference",
            "cultural need",
            "emotional support",
            "family-related",
            "NA"
        ]
    }


@app.get("/observation/options")
def get_observation_options():
    """
    Returns the available dropdown options for clinical observations.
    This helps the frontend populate consistent UI elements.
    """
    return {
        "mood": [option.value for option in MoodOption],
        "eating_habits": [option.value for option in EatingOption],
        "pain_scale": list(range(1, 11)),
    }


@app.get("/me/assignments")
def get_my_assignments(current_user: models.User = Depends(require_role("admin", "doctor", "nurse"))):
    """
    Retrieve a list of patient IDs assigned to the currently logged-in user.

    Useful for:
    -----------
    - Nurses: Quickly view which patients they're responsible for.
    - Admins/Doctors: Overview of assignments across the system.
    """
    with get_session() as session:
        user = session.get(models.User, current_user.id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        assigned = crud.list_assigned_patient_ids(session, user)

    return {"assigned_patient_ids": assigned}
