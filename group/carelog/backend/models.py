# backend/models.py
from typing import Optional, List
from datetime import datetime
from sqlmodel import Relationship, SQLModel, Field, select
from typing import Optional, List

class UserPatientLink(SQLModel, table=True):
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", primary_key=True)
    patient_id: Optional[int] = Field(default=None, foreign_key="patient.id", primary_key=True)

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str
    role: str  # admin / doctor / nurse
    failed_logins: int = 0
    locked: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    assigned_patients: List["Patient"] = Relationship(back_populates="users", link_model=UserPatientLink)
    
class Patient(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: str = Field(index=True, unique=True)  # unique identifier
    name: str
    date_of_birth: Optional[str] = None
    active: bool = True
    created_by: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    users: List[User] = Relationship(back_populates="assigned_patients", link_model=UserPatientLink)

class ClinicalObservation(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id")
    author_id: Optional[int] = None
    mood: Optional[str] = None
    eating_habits: Optional[str] = None
    pain_level: Optional[int] = None
    diagnosis: Optional[str] = None
    vitals: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class InsightTag(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str

class Insight(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id")
    author_id: Optional[int] = None
    note: str
    tags: Optional[str] = None  # comma-separated tag names for MVP
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class AuditLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = None
    action: str
    target_type: Optional[str] = None
    target_id: Optional[int] = None
    details: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
