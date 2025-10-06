# backend/main.py
from fastapi import FastAPI, Depends, HTTPException
from sqlmodel import select
from .database import create_db_and_tables, get_session
from . import models, auth, crud
from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional, List
from .app.routes import admin_routes
from .app.deps import require_role
app = FastAPI(title="CareLog Backend")

# app.include_router(auth_routes.router)
app.include_router(admin_routes.router)
# app.include_router(patient_routes.router)
# app.include_router(log_routes.router)
# app.include_router(draft_routes.router)

create_db_and_tables()

# seed an admin user for quick testing
with get_session() as s:
    if not s.exec(select(models.User)).first():
        admin = models.User(username="admin", hashed_password=auth.get_password_hash("Admin123"), role="admin")
        s.add(admin); s.commit()

class LoginIn(BaseModel):
    username: str
    password: str
    role: Optional[str] = None

@app.post("/auth/login")
def login(payload: LoginIn):
    with get_session() as session:
        user = auth.authenticate_user(session, payload.username, payload.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        # verify role if provided
        if payload.role and payload.role.lower() != user.role.lower():
            raise HTTPException(status_code=403, detail="Role mismatch")
        token = auth.create_access_token({"sub": user.username, "role": user.role, "user_id": user.id})
        return {"access_token": token, "token_type": "bearer", "role": user.role, "user_id": user.id}

# Patient creation (admin only)
class PatientIn(BaseModel):
    patient_id: str
    name: str
    date_of_birth: Optional[str] = None

@app.post("/patients")
def create_patient(payload: PatientIn, current_user: models.User = Depends(require_role("admin"))):
    try:
        p = crud.create_patient(payload.patient_id, payload.name, payload.date_of_birth, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"id": p.id, "patient_id": p.patient_id, "name": p.name}


@app.get("/patients/{patient_id}")
def get_patient(patient_id: str, current_user: models.User = Depends(require_role("admin", "doctor", "nurse"))):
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

# Clinical observation (doctors & nurses per FR10)
class MoodOption(str, Enum):
    ALERT = "Alert"
    DROWSY = "Drowsy"
    IRRITABLE = "Irritable"
    CALM = "Calm"


class EatingOption(str, Enum):
    NORMAL = "Normal"
    REDUCED = "Reduced"
    NIL_BY_MOUTH = "Nil by mouth"


class ObsIn(BaseModel):
    patient_id: str  # external patient_id
    mood: MoodOption
    eating_habits: EatingOption
    pain_level: Optional[int] = Field(default=None, ge=1, le=10)
    diagnosis: Optional[str]
    vitals: str = Field(min_length=1)

@app.post("/observations")
def add_observation(payload: ObsIn, current_user: models.User = Depends(require_role("doctor", "nurse"))):
    p = crud.get_patient_by_patient_id(payload.patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    if current_user.role == "nurse" and not crud.is_user_assigned_to_patient(current_user.id, p.id):
        raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")
    if not payload.vitals or payload.vitals.strip() == "":
        raise HTTPException(status_code=400, detail="Vitals cannot be empty")
    obs = crud.add_clinical_observation(p.id, current_user.id,
                                       mood=payload.mood,
                                       eating_habits=payload.eating_habits,
                                       pain_level=payload.pain_level,
                                       diagnosis=payload.diagnosis,
                                       vitals=payload.vitals)
    return {"observation_id": obs.id, "timestamp": obs.timestamp.isoformat()}

# Unstructured insight logging (FR13/FR14)
class InsightIn(BaseModel):
    patient_id: str
    note: str
    tags: Optional[List[str]] = []

@app.post("/insights")
def add_insight(payload: InsightIn, current_user: models.User = Depends(require_role("doctor", "nurse"))):
    p = crud.get_patient_by_patient_id(payload.patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    if current_user.role == "nurse" and not crud.is_user_assigned_to_patient(current_user.id, p.id):
        raise HTTPException(status_code=403, detail="Nurse is not assigned to this patient")
    tags_csv = ",".join(payload.tags or [])
    insight = crud.add_insight(p.id, current_user.id, payload.note, tags_csv)
    return {"insight_id": insight.id, "timestamp": insight.timestamp.isoformat()}

# Simple endpoint to fetch available tags (predefined list per NFR14)
@app.get("/tags")
def get_tags():
    # for MVP, return a fixed list
    return {"tags": ["dietary restriction","religious preference","cultural need","emotional support","family-related","NA"]}


@app.get("/observation/options")
def get_observation_options():
    return {
        "mood": [option.value for option in MoodOption],
        "eating_habits": [option.value for option in EatingOption],
        "pain_scale": list(range(1, 11)),
    }


@app.get("/me/assignments")
def get_my_assignments(current_user: models.User = Depends(require_role("admin", "doctor", "nurse"))):
    with get_session() as session:
        user = session.get(models.User, current_user.id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        assigned = crud.list_assigned_patient_ids(session, user)
    return {"assigned_patient_ids": assigned}
