"""
backend/app/routes/admin_routes.py
==================================

This module defines all **Admin-facing API routes** in the CareLog backend.

It provides functionality for:
    - Creating and managing user accounts
    - Assigning patients to users (e.g., nurses or doctors)
    - Creating, updating, listing, and deactivating patients
    - Automatically recording all admin actions in the audit log

All routes in this file are protected — only users with the "admin" role
can access them (with a few exceptions where doctors/nurses can update patient details).

Key Components:
---------------
- Uses FastAPI's `APIRouter` for clean modular route definitions.
- Integrates with SQLAlchemy ORM for database interaction.
- Depends on authentication and authorization logic from `deps.py`.
- Each action writes to the `AuditLog` table for traceability.

"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.models import User, Patient, ClinicalObservation, Insight
from backend.schemas import UserCreate, UserUpdate, PatientCreate, PatientUpdate, PatientDeactivate
from backend.auth import get_password_hash as hash_password
from ..deps import get_db, require_role
from ..audit import audit_log
from backend import crud
from backend.models import ClinicalObservation
from sqlalchemy import desc
from backend.models import AuditLog
from sqlalchemy import desc, and_
from sqlalchemy.exc import IntegrityError
from datetime import datetime


# -----------------------------------------------------------------------------
# ROUTER CONFIGURATION
# -----------------------------------------------------------------------------

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    responses={403: {"description": "Forbidden - Insufficient Permissions"}},
)

# Allowed roles for validation
ALLOWED_ROLES = {"admin", "doctor", "nurse"}


# -----------------------------------------------------------------------------
# HELPER FUNCTIONS
# -----------------------------------------------------------------------------

def _normalize_role(role: str) -> str:
    """
    Normalize a role string to lowercase and strip whitespace.

    Args:
        role (str): The role value (e.g., "Admin", " DOCTOR ", "nurse").
    Returns:
        str: The normalized lowercase role string (e.g., "admin").
    """
    return (role or "").strip().lower()


def _ensure_valid_role(role: str):
    """
    Validate and normalize a user role.

    Ensures that only supported roles (`admin`, `doctor`, `nurse`)
    can be assigned to new or existing users.

    Args:
        role (str): Role value to validate.
    Returns:
        str: The normalized valid role.

    Raises:
        HTTPException: If the role is invalid or unsupported.
    """
    normalized = _normalize_role(role)
    if normalized not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=400, detail=f"Unsupported role '{role}'. Allowed roles: {', '.join(ALLOWED_ROLES)}"
        )
    return normalized


# -----------------------------------------------------------------------------
# USER MANAGEMENT ROUTES
# -----------------------------------------------------------------------------

@router.post("/users", status_code=201)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Create a new system user (Admin-only action).

    Validations:
    ------------
    - Password must contain at least 8 characters, one uppercase letter, and one number.
    - Username must be unique.
    - Role must be one of: admin, doctor, nurse.

    The new user can optionally be assigned patients during creation.

    Audit Log:
    -----------
    Records `create_user` with the created user's ID, role, and assigned patients.
    """
    import re

    # Validate password strength
    if not re.match(r'^(?=.*[A-Z])(?=.*\d).{8,}$', payload.password):
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 chars long, include 1 uppercase letter and 1 number."
        )

    # Ensure username uniqueness
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Username already exists")

    # Validate role
    role_value = _ensure_valid_role(payload.role)

    # Create new user record
    new_user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        role=role_value,
    )
    db.add(new_user)
    db.flush()  # Temporarily persist to assign an ID

    # Assign patients (if any)
    try:
        crud.sync_user_assignments(db, new_user, payload.assigned_patient_ids or [])
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    db.refresh(new_user)
    audit_log(db, current_user.id, "create_user", {
        "user_id": new_user.id,
        "role": new_user.role,
        "assigned": payload.assigned_patient_ids
    })

    return {"message": f"User '{payload.username}' created", "user_id": new_user.id}


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Retrieve a list of all users in the system (Admin only).

    Returns:
    --------
    A JSON list of users with:
    - ID
    - Username
    - Role
    - Assigned patient IDs
    """
    users = db.query(User).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "role": u.role,
            "assigned_patient_ids": crud.list_assigned_patient_ids(db, u),
        }
        for u in users
    ]


@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Update an existing user's details (Admin only).

    Features:
    ----------
    - Modify user role or password.
    - Reassign patients.

    Raises:
    -------
    - 404 if user not found.
    - 400 if role or patient assignment invalid.

    Logs:
    -----
    Creates an audit log entry "update_user" after successful change.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")

    user.role = _ensure_valid_role(payload.role)

    if payload.password:
        user.hashed_password = hash_password(payload.password)

    try:
        crud.sync_user_assignments(db, user, payload.assigned_patient_ids or [])
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    audit_log(db, current_user.id, "update_user", {
        "user_id": user.id,
        "assigned": payload.assigned_patient_ids
    })
    return {"message": "User updated"}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    """
    Delete a user account from the system (Admin only).

    Raises:
    -------
    - 404 if user not found.

    Logs:
    -----
    Records a `delete_user` entry in the audit log.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")

    db.delete(user)
    db.commit()
    audit_log(db, current_user.id, "delete_user", {"user_id": user_id})
    return {"message": "User deleted"}


# -----------------------------------------------------------------------------
# PATIENT MANAGEMENT ROUTES
# -----------------------------------------------------------------------------

@router.post("/patients", status_code=201)
def create_patient(
    payload: PatientCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Create a new patient record in the database (Admin only).

    Validations:
    ------------
    - Patient ID must be unique.
    - Name and date of birth must be provided.

    Logs:
    -----
    Records a `create_patient` audit entry with the patient's ID.
    """
    if db.query(Patient).filter(Patient.patient_id == payload.patient_id).first():
        raise HTTPException(400, "Patient ID already exists")

    new_patient = Patient(
        patient_id=payload.patient_id,
        name=payload.name,
        date_of_birth=payload.date_of_birth,
        active=payload.active,
    )

    db.add(new_patient)
    db.commit()
    db.refresh(new_patient)

    audit_log(db, current_user.id, "create_patient", {"patient_id": new_patient.patient_id})
    return {"message": f"Patient {new_patient.name} added", "id": new_patient.id}


@router.get("/patients")
def list_patients(
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin", "doctor", "nurse"))
):
    """
    Retrieve all patient records with all their clinical observations (according to the account type).

    Returns:
    --------
    A list of patient summaries:
    - ID, patient_id, name, active status, and date of birth.
    - All observation logging.
    - All insight logging.
    """
    
    patients = db.query(Patient).all()
    
    result = []
    for p in patients:
        # Get all observations for this patient, ordered by timestamp (most recent first)
        all_obs = (
            db.query(ClinicalObservation)
            .filter(ClinicalObservation.patient_id == p.id)
            .order_by(desc(ClinicalObservation.timestamp))
            .all()
        )
        
        # Get all insights
        all_insights = (
            db.query(Insight)
            .filter(Insight.patient_id == p.id)
            .order_by(desc(Insight.timestamp))
            .all()
        )

        # All observation details
        obs_summaries = []
        for obs in all_obs:
            obs_summary = (
                f"Mood: {obs.mood}\n"
                f"Eating: {obs.eating_habits}\n"
                f"Pain: {obs.pain_level or 'N/A'}\n"
                f"Diagnosis: {obs.diagnosis or 'N/A'}\n"
                f"Vitals: {obs.vitals or 'N/A'}\n"
                f"Timestamp: {obs.timestamp.strftime('%Y-%m-%d %H:%M')}"
            )
            obs_summaries.append(obs_summary)

        # All insight details
        insight_summaries = []
        for ins in all_insights:
            ins_summary = (
                f"{ins.note}\n"
                f"Tags: {ins.tags or 'None'}\n"
                f"Timestamp: {ins.timestamp.strftime('%Y-%m-%d %H:%M')}"
            )
            insight_summaries.append(ins_summary)
        
        # build structured insights for frontend
        insight_structured = []
        for ins in all_insights:
            insight_structured.append({
                "id": ins.id,
                "author_id": ins.author_id,
                "note": ins.note,
                # tags stored as CSV in DB -> expose as list for frontend
                "tags": (ins.tags or "").split(",") if ins.tags else [],
                "timestamp": ins.timestamp.isoformat() if ins.timestamp else None,
            })

        result.append({
            "id": p.id,
            "patient_id": p.patient_id,
            "name": p.name,
            "active": p.active,
            "date_of_birth": p.date_of_birth,
            "all_observations": obs_summaries if obs_summaries else ["None"],
            "all_insights": insight_summaries if insight_summaries else ["None"],
            "insights": insight_structured,  # <- added for frontend.view_patient_records
        })
    
    return result

@router.put("/patients/{patient_id}")
def update_patient(
    patient_id: str,
    payload: PatientUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "doctor", "nurse"))
):
    """
    Update patient details.

    Access Control:
    ----------------
    - Admins & Doctors: Can update any patient.
    - Nurses: Can only update patients assigned to them.

    Updates supported:
    - Name
    - Date of birth
    - Active status

    Logs:
    -----
    Records an `update_patient` audit entry.
    """
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    if current_user.role == "nurse":
        if not crud.is_user_assigned_to_patient(current_user.id, patient.id):
            raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")
        
    if current_user.role != "admin" and not patient.active:
        raise HTTPException(status_code = 400, detail="Cannot update inactive patient details")


    if payload.name is not None:
        patient.name = payload.name
    if payload.date_of_birth is not None:
        patient.date_of_birth = payload.date_of_birth
    if payload.active is not None:
        patient.active = payload.active

    db.commit()
    audit_log(db, current_user.id, "update_patient", {"patient_id": patient_id})
    return {"message": "Patient updated"}


@router.patch("/patients/{patient_id}/status")
def set_patient_status(
    patient_id: str,
    payload: PatientDeactivate,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("admin"))
):
    """
    Activate or deactivate a patient record (Admin only).

    Purpose:
    ---------
    Used for soft deletion — instead of permanently removing a patient,
    their active status can be toggled off.

    Logs:
    -----
    Records `set_patient_status` action in the audit log.
    """
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    patient.active = payload.active
    db.commit()

    audit_log(db, current_user.id, "set_patient_status", {
        "patient_id": patient_id,
        "active": payload.active
    })
    return {"message": "Patient status updated", "active": patient.active}

@router.get("/audit-logs")
def show_audit_logs(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin"))
):
    logs = (
        db.query(AuditLog)
        .order_by(AuditLog.timestamp.desc())
        .limit(50)
        .all()
    )
    
    seen_ids = set()
    result = []
    for log in logs:
        if log.id not in seen_ids:
            seen_ids.add(log.id)
            result.append({"id": log.id,
                           "user_id": log.user_id,
                           "action": log.action,
                           "target_type": log.target_type,
                           "target_id": log.target_id,
                           "details": log.details,
                           "timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                           })
        
    return result



# ------- For preventing duplication of observations & insights -------


# -----------------------------------------------------------------------------
# CLINICAL OBSERVATION ROUTES
# -----------------------------------------------------------------------------
@router.post("/patients/{patient_id}/observations", status_code=201)
def create_observation(
    patient_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("doctor", "nurse"))
):
    """
    Create a new clinical observation for a patient.
    Prevents duplicates based on mood, eating_habits, and diagnosis.
    """
    existing = db.query(ClinicalObservation).filter_by(
        patient_id=patient_id,
        author_id=current_user.id,
        mood=payload.get("mood"),
        eating_habits=payload.get("eating_habits"),
        diagnosis=payload.get("diagnosis")
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Duplicate observation detected for this patient."
        )

    new_obs = ClinicalObservation(
        patient_id=patient_id,
        author_id=current_user.id,
        mood=payload.get("mood"),
        eating_habits=payload.get("eating_habits"),
        pain_level=payload.get("pain_level"),
        diagnosis=payload.get("diagnosis"),
        vitals=payload.get("vitals"),
        timestamp=datetime.utcnow()
    )

    try:
        db.add(new_obs)
        db.commit()
        db.refresh(new_obs)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Duplicate clinical observation detected.")

    audit_log(db, current_user.id, "CREATE_OBSERVATION", "ClinicalObservation", new_obs.id)
    return {"message": "Observation recorded successfully", "observation_id": new_obs.id}


# -----------------------------------------------------------------------------
# HUMAN-CENTERED INSIGHT ROUTES
# -----------------------------------------------------------------------------
@router.post("/patients/{patient_id}/insights", status_code=201)
def create_insight(
    patient_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    current_user = Depends(require_role("doctor", "nurse"))
):
    """
    Create a new human-centered insight (note) for a patient.
    Only treat as duplicate when the note AND the stored canonical tags string are identical.
    Different tags for the same note will NOT be considered duplicates.
    """
    def _normalize_tags(raw):
        # Accept either a list or a comma-separated string; return canonical string and a set (lowercased)
        if raw is None:
            return "", set()
        if isinstance(raw, (list, tuple)):
            items = [str(t).strip() for t in raw if str(t).strip()]
        else:
            items = [t.strip() for t in str(raw).split(",") if t.strip()]
        # Normalize casing for comparison but keep original-case canonical string sorted for storage
        unique = sorted({it for it in items}, key=lambda s: s.lower())
        canonical = ",".join(unique)
        canonical_set = {it.lower() for it in unique}
        return canonical, canonical_set

    note_text = payload.get("note")
    canonical_tags, _ = _normalize_tags(payload.get("tags"))

    # Only consider it a duplicate if note AND canonical tags string match an existing record
    existing = (
        db.query(Insight)
        .filter(
            Insight.patient_id == patient_id,
            Insight.author_id == current_user.id,
            Insight.note == note_text,
            Insight.tags == (canonical_tags or None)  # handle empty string vs NULL consistently
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Duplicate insight detected for this patient."
        )

    # Create new insight
    new_insight = Insight(
        patient_id=patient_id,
        author_id=current_user.id,
        note=note_text,
        tags=canonical_tags,
        timestamp=datetime.utcnow()
    )

    try:
        db.add(new_insight)
        db.commit()
        db.refresh(new_insight)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Duplicate insight detected.")

    audit_log(db, current_user.id, "CREATE_INSIGHT", "Insight", new_insight.id)
    return {"message": "Insight added successfully", "insight_id": new_insight.id}


# new endpoint — put it under the other /patients routes
@router.get("/patients/{patient_id}/records")
def patient_records(
    patient_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "doctor", "nurse")),
):
    """
    Return a patient's observations and insights in structured JSON.
    Used by the frontend for display and duplicate-checking.
    """
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    # nurses only see assigned patients
    if current_user.role == "nurse":
        if not crud.is_user_assigned_to_patient(current_user.id, patient.id):
            raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")

    observations = (
        db.query(ClinicalObservation)
        .filter(ClinicalObservation.patient_id == patient.id)
        .order_by(desc(ClinicalObservation.timestamp))
        .all()
    )
    insights = (
        db.query(Insight)
        .filter(Insight.patient_id == patient.id)
        .order_by(desc(Insight.timestamp))
        .all()
    )

    obs_list = [
        {
            "id": o.id,
            "author_id": o.author_id,
            "mood": o.mood,
            "eating_habits": o.eating_habits,
            "pain_level": o.pain_level,
            "diagnosis": o.diagnosis,
            "vitals": o.vitals,
            "timestamp": o.timestamp.isoformat(),
        }
        for o in observations
    ]

    ins_list = [
        {
            "id": i.id,
            "author_id": i.author_id,
            "note": i.note,
            "tags": (i.tags or "").split(",") if i.tags else [],
            "timestamp": i.timestamp.isoformat(),
        }
        for i in insights
    ]

    return {"patient": {"id": patient.id, "patient_id": patient.patient_id, "name": patient.name}, "observations": obs_list, "insights": ins_list}
