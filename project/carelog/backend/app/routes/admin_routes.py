from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import uuid4
from backend.models import User, Patient
from backend.schemas import UserCreate, UserUpdate, PatientCreate, PatientUpdate, PatientDeactivate
from backend.auth import get_password_hash as hash_password
from ..deps import get_db, require_role
from ..audit import audit_log
from backend import crud

router = APIRouter(prefix="/admin", tags=["Admin"])

ALLOWED_ROLES = {"admin", "doctor", "nurse"}


def _normalize_role(role: str) -> str:
    return (role or "").strip().lower()


def _ensure_valid_role(role: str):
    normalized = _normalize_role(role)
    if normalized not in ALLOWED_ROLES:
        raise HTTPException(status_code=400, detail=f"Unsupported role '{role}'")
    return normalized

# -----------------------------------------------------
# USER MANAGEMENT
# -----------------------------------------------------
@router.post("/users", status_code=201)
def create_user(payload: UserCreate,
                db: Session = Depends(get_db),
                current_user=Depends(require_role("admin"))):
    # Enforce password policy
    import re
    if not re.match(r'^(?=.*[A-Z])(?=.*\d).{8,}$', payload.password):
        raise HTTPException(status_code=400, detail="Password must be at least 8 chars, include 1 uppercase and 1 number")

    # Ensure unique username
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Username already exists")

    role_value = _ensure_valid_role(payload.role)
    new_user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        role=role_value,
    )
    db.add(new_user)
    db.flush()
    try:
        crud.sync_user_assignments(db, new_user, payload.assigned_patient_ids or [])
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    db.refresh(new_user)
    audit_log(db, current_user.id, "create_user", {"user_id": new_user.id, "role": new_user.role, "assigned": payload.assigned_patient_ids})
    return {"message": f"User '{payload.username}' created", "user_id": new_user.id}


@router.get("/users")
def list_users(db: Session = Depends(get_db), current_user=Depends(require_role("admin"))):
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
def update_user(user_id: int, payload: UserUpdate,
                db: Session = Depends(get_db),
                current_user=Depends(require_role("admin"))):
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
    audit_log(db, current_user.id, "update_user", {"user_id": user.id, "assigned": payload.assigned_patient_ids})
    return {"message": "User updated"}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), current_user=Depends(require_role("admin"))):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    db.delete(user)
    db.commit()
    audit_log(db, current_user.id, "delete_user", {"user_id": user_id})
    return {"message": "User deleted"}


# -----------------------------------------------------
# PATIENT MANAGEMENT
# -----------------------------------------------------
@router.post("/patients", status_code=201)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db), current_user=Depends(require_role("admin"))):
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
def list_patients(db: Session = Depends(get_db), current_user=Depends(require_role("admin"))):
    patients = db.query(Patient).all()
    return [
        {
            "id": p.id,
            "patient_id": p.patient_id,
            "name": p.name,
            "active": p.active,
            "date_of_birth": p.date_of_birth,
        }
        for p in patients
    ]


@router.put("/patients/{patient_id}")
def update_patient(patient_id: str, payload: PatientUpdate,
                   db: Session = Depends(get_db),
                   current_user=Depends(require_role("admin", "doctor", "nurse"))):
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    if current_user.role == "nurse":
        if not crud.is_user_assigned_to_patient(current_user.id, patient.id):
            raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")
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
def set_patient_status(patient_id: str, payload: PatientDeactivate,
                       db: Session = Depends(get_db),
                       current_user=Depends(require_role("admin"))):
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    patient.active = payload.active
    db.commit()
    audit_log(db, current_user.id, "set_patient_status", {"patient_id": patient_id, "active": payload.active})
    return {"message": "Patient status updated", "active": patient.active}
