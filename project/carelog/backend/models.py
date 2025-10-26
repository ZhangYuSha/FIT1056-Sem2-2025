"""
CareLog Backend - Database Models
=================================

This module defines the **core database schema** for the CareLog application
using SQLModel (a blend of SQLAlchemy and Pydantic).

Each class in this file represents a **database table** and the structure of data stored in it.

Purpose of Models:
------------------
- `User`: Represents system users (Admins, Doctors, Nurses).
- `Patient`: Represents patients being cared for in the system.
- `UserPatientLink`: Defines relationships between users and patients (many-to-many).
- `ClinicalObservation`: Stores structured clinical notes (e.g., vitals, diagnosis).
- `Insight`: Stores unstructured notes, contextual observations, or non-clinical insights.
- `InsightTag`: Represents optional tagging of insights for categorization.
- `AuditLog`: Tracks all user actions for accountability and traceability.

All timestamps are stored in **UTC** for consistency across systems.

"""

from datetime import datetime, timezone
from typing import Optional, List
from sqlmodel import Relationship, SQLModel, Field, UniqueConstraint

# -----------------------------------------------------------------------------
# Link Model: User ↔ Patient (Many-to-Many)
# -----------------------------------------------------------------------------

class UserPatientLink(SQLModel, table=True):
    """
    Association table linking `User` and `Patient` records.

    Purpose:
    --------
    Enables a **many-to-many relationship** between users and patients:
    - A doctor/nurse can be assigned to multiple patients.
    - A patient can have multiple assigned caregivers.

    Attributes:
    -----------
    user_id : int
        The unique ID of the user (doctor/nurse/admin).
    patient_id : int
        The unique ID of the patient.
    """
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", primary_key=True)
    patient_id: Optional[int] = Field(default=None, foreign_key="patient.id", primary_key=True)


# -----------------------------------------------------------------------------
# User Model
# -----------------------------------------------------------------------------

class User(SQLModel, table=True):
    """
    Represents a system user (Admin, Doctor, or Nurse).

    Each user can log in, perform specific actions based on their role,
    and may be assigned to one or more patients.

    Attributes:
    -----------
    id : int
        Unique identifier for the user.
    username : str
        Login name (must be unique).
    hashed_password : str
        Password hash for secure authentication.
    role : str
        Role in the system (`admin`, `doctor`, or `nurse`).
    failed_logins : int
        Counter for failed login attempts (used for account locking).
    locked : bool
        Indicates if the account is locked after repeated login failures.
    created_at : datetime
        Timestamp of when the account was created.
    assigned_patients : List[Patient]
        List of patients assigned to this user.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str
    role: str  # 'admin' / 'doctor' / 'nurse'
    failed_logins: int = 0
    locked: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationship to the Patient model via UserPatientLink
    assigned_patients: List["Patient"] = Relationship(
        back_populates="users",
        link_model=UserPatientLink
    )
    


# -----------------------------------------------------------------------------
# Patient Model
# -----------------------------------------------------------------------------

class Patient(SQLModel, table=True):
    """
    Represents a patient being cared for in the CareLog system.

    Each patient can have:
    - Multiple clinical observations
    - Multiple insights (contextual notes)
    - Multiple caregivers assigned via the `UserPatientLink`

    Attributes:
    -----------
    id : int
        Auto-generated primary key.
    patient_id : str
        Unique patient identifier (e.g., hospital registration ID).
    name : str
        Full name of the patient.
    date_of_birth : str
        Optional date of birth (string format for MVP simplicity).
    active : bool
        Indicates if the patient record is active.
    created_by : int
        ID of the admin/doctor who created this patient record.
    created_at : datetime
        Timestamp when the record was created.
    users : List[User]
        List of users (caregivers) assigned to this patient.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: str = Field(index=True, unique=True)
    name: str
    date_of_birth: Optional[str] = None
    active: bool = True
    created_by: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationship to User model
    users: List[User] = Relationship(
        back_populates="assigned_patients",
        link_model=UserPatientLink
    )


# -----------------------------------------------------------------------------
# Clinical Observation Model
# -----------------------------------------------------------------------------

class ClinicalObservation(SQLModel, table=True):
    """
    Stores structured clinical data about a patient.

    Used by doctors and nurses to record measurable or observable information
    during patient check-ups (e.g., mood, pain level, diagnosis, vitals).

    Attributes:
    -----------
    id : int
        Unique record ID.
    patient_id : int
        Foreign key linking to the associated patient.
    author_id : int
        ID of the user who created the observation.
    mood : str
        Patient's current mood (e.g., Alert, Calm).
    eating_habits : str
        Eating pattern (e.g., Normal, Reduced).
    pain_level : int
        Pain level on a 1-10 scale.
    diagnosis : str
        Preliminary or observed diagnosis.
    vitals : str
        Text-based summary of vitals (e.g., “BP: 120/80, HR: 72”).
    timestamp : datetime
        When the observation was recorded.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id")
    author_id: Optional[int] = None
    mood: Optional[str] = None
    eating_habits: Optional[str] = None
    pain_level: Optional[int] = None
    diagnosis: Optional[str] = None
    vitals: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# -----------------------------------------------------------------------------
# Insight Tag Model
# -----------------------------------------------------------------------------

class InsightTag(SQLModel, table=True):
    """
    Represents a tag category for insights (optional enhancement for future versions).

    Example tags include:
    - “dietary restriction”
    - “religious preference”
    - “family-related”

    Attributes:
    -----------
    id : int
        Auto-generated tag ID.
    name : str
        Human-readable tag name.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str


# -----------------------------------------------------------------------------
# Insight Model
# -----------------------------------------------------------------------------

class Insight(SQLModel, table=True):
    """
    Stores unstructured insights or notes about a patient.

    These notes provide qualitative context — emotional, cultural, or
    environmental factors that affect patient care — beyond clinical observations.

    Attributes:
    -----------
    id : int
        Unique record ID.
    patient_id : int
        Associated patient.
    author_id : int
        ID of the user who added the note.
    note : str
        Main content of the insight (free text).
    tags : str
        Comma-separated list of tags (simplified for MVP).
    timestamp : datetime
        When the note was created.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id")
    author_id: Optional[int] = None
    note: str
    tags: Optional[str] = None  # Comma-separated tags (e.g., "dietary restriction,emotional support")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        # ensure uniqueness only when patient_id, author_id, note AND tags are identical
        UniqueConstraint("patient_id", "author_id", "note", "tags", name="uq_insight_patient_author_note_tags"),
    )


# -----------------------------------------------------------------------------
# Audit Log Model
# -----------------------------------------------------------------------------

class AuditLog(SQLModel, table=True):
    """
    Tracks all major user actions in the system for auditing and accountability.

    Examples:
    ---------
    - “Admin created new patient”
    - “Nurse added observation for Patient 101”
    - “Doctor edited patient details”

    Attributes:
    -----------
    id : int
        Auto-generated audit record ID.
    user_id : int
        ID of the user who performed the action.
    action : str
        Description of the action (e.g., “CREATE_PATIENT”).
    target_type : str
        Type of entity affected (e.g., “Patient”, “Observation”).
    target_id : int
        ID of the affected record.
    details : str
        Additional context or metadata (optional).
    timestamp : datetime
        When the action occurred (UTC).
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = None
    action: str
    target_type: Optional[str] = None
    target_id: Optional[int] = None
    details: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
