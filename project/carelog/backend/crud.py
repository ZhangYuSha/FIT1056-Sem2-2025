"""
backend/crud.py

This module defines the **CRUD (Create, Read, Update, Delete)** operations for the backend database.
CRUD functions act as the main way the backend interacts with stored data — such as users, patients,
clinical observations, insights, and audit logs.

Each function below performs a specific database operation, such as:
- Creating new users or patients
- Adding observations or insights
- Checking which patients a user can access
- Linking users and patients together

Every operation that modifies data is **logged in an audit trail** for accountability and traceability.

This module uses SQLModel (built on top of SQLAlchemy) for ORM-based data manipulation.
"""

from typing import Iterable, Sequence
from sqlmodel import select, Session
from .models import (
    User,
    Patient,
    ClinicalObservation,
    Insight,
    InsightTag,
    AuditLog,
    UserPatientLink,
)
from .database import get_session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError


def create_user(username: str, hashed_password: str, role: str) -> User:
    """
    Create and store a new user in the database.

    Args:
        username (str): Unique username for the new user.
        hashed_password (str): Securely hashed password (never store plaintext passwords).
        role (str): Role assigned to the user (e.g., 'admin', 'doctor', 'nurse').

    Returns:
        User: The newly created User object.

    Example:
        create_user("alice", "hashedpass123", "doctor")
    """
    with get_session() as session:
        u = User(username=username, hashed_password=hashed_password, role=role)
        session.add(u)
        session.commit()
        session.refresh(u)
        return u


def get_user_by_username(username: str) -> User | None:
    """
    Retrieve a user record based on their username.

    Args:
        username (str): The username to look up.

    Returns:
        User | None: Returns a User object if found, otherwise None.

    Example:
        get_user_by_username("alice")
    """
    with get_session() as session:
        q = select(User).where(User.username == username)
        return session.exec(q).first()


def create_patient(patient_id: str, name: str, dob, creator_id: int) -> Patient:
    """
    Create a new patient record in the system.

    Args:
        patient_id (str): A unique identifier for the patient (e.g., hospital ID).
        name (str): Full name of the patient.
        dob (date): Date of birth of the patient.
        creator_id (int): The user ID of the person creating the record.

    Returns:
        Patient: The newly created Patient object.

    Raises:
        ValueError: If the patient ID already exists.

    Side Effects:
        Logs the creation event to the AuditLog table.

    Example:
        create_patient("P001", "John Doe", date(1980, 5, 20), creator_id=2)
    """
    with get_session() as session:
        q = select(Patient).where(Patient.patient_id == patient_id)
        if session.exec(q).first():
            raise ValueError("Patient ID already exists.")
        p = Patient(patient_id=patient_id, name=name, date_of_birth=dob, created_by=creator_id)
        session.add(p)
        session.commit()
        session.refresh(p)

        # Record the event in the audit log
        log = AuditLog(user_id=creator_id, action="create_patient", target_type="patient", target_id=p.id)
        session.add(log)
        session.commit()
        return p


def add_clinical_observation(patient_db_id: int, author_id: int, **kwargs) -> ClinicalObservation:
    """
    Add a new clinical observation for a specific patient.

    Args:
        patient_db_id (int): Database ID of the patient.
        author_id (int): ID of the user (doctor/nurse) adding the observation.
        **kwargs: Additional observation details such as blood pressure, notes, etc.

    Returns:
        ClinicalObservation: The newly created observation record.

    Side Effects:
        Creates a corresponding AuditLog entry.

    Example:
        add_clinical_observation(1, 3, observation_type="vital_sign", notes="Stable condition")
    """
    with get_session() as session:
        
        # Duplicate-checking section
        normalized_diagnosis = (kwargs.get("diagnosis") or "").strip().lower()
        normalized_vitals = (kwargs.get("vitals") or "").strip().lower()
        normalized_mood = (kwargs.get("mood") or "").strip().lower()
        normalized_eating = (kwargs.get("eating_habits") or "").strip().lower()
        pain_level = kwargs.get("pain_level")

        q = select(ClinicalObservation).where(
            ClinicalObservation.patient_id == patient_db_id,
            func.lower(func.trim(ClinicalObservation.diagnosis)) == normalized_diagnosis,
            func.lower(func.trim(ClinicalObservation.vitals)) == normalized_vitals,
            func.lower(func.trim(ClinicalObservation.mood)) == normalized_mood,
            func.lower(func.trim(ClinicalObservation.eating_habits)) == normalized_eating,
            ClinicalObservation.pain_level == pain_level,
        )
        if session.exec(q).first():
            raise ValueError("Duplicate clinical observation exists for this patient.")

        obs = ClinicalObservation(patient_id=patient_db_id, author_id=author_id, **kwargs)
        session.add(obs)
        session.commit()
        session.refresh(obs)

        log = AuditLog(
            user_id=author_id,
            action="add_clinical_observation",
            target_type="observation",
            target_id=obs.id,
        )
        session.add(log)
        session.commit()
        return obs


def add_insight(patient_db_id: int, author_id: int, note: str, tags_csv: str) -> Insight:
    """
    Add an insight (a medical note or interpretation) for a patient.

    Args:
        patient_db_id (int): Database ID of the patient.
        author_id (int): ID of the user adding the insight.
        note (str): The main content or message of the insight.
        tags_csv (str): A comma-separated string of tags describing the insight (e.g., "diabetes, follow-up").

    Returns:
        Insight: The created Insight record.

    Side Effects:
        Logs the event into the AuditLog table.

    Example:
        add_insight(1, 2, "Blood sugar stable, reduce dosage", "diabetes,medication")
    """

    with get_session() as session:
        normalized_note = (note or "").strip().lower()

        # build canonical tags: preserve a deterministic canonical form (lowercased, sorted)
        items = [t.strip() for t in (tags_csv or "").split(",") if t.strip()]
        canonical_list = sorted({it for it in items}, key=lambda s: s.lower())
        canonical_lower = ",".join([it.lower() for it in canonical_list])

        # check for exact duplicate using canonical lowercased tags
        q = select(Insight).where(
            Insight.patient_id == patient_db_id,
            func.lower(func.trim(Insight.note)) == normalized_note,
            func.coalesce(func.lower(func.trim(Insight.tags)), "") == canonical_lower,
        )
        if session.exec(q).first():
            raise ValueError("Duplicate insight exists for this patient.")

        # store the canonical lowercased tags to keep DB consistent
        insight = Insight(patient_id=patient_db_id, author_id=author_id, note=note, tags=(canonical_lower or None))
        session.add(insight)
        try:
            session.commit()
            session.refresh(insight)
        except IntegrityError:
            session.rollback()
            # surface as ValueError so upper layer can return 400 instead of 500
            raise ValueError("Duplicate insight exists for this patient.")

        log = AuditLog(user_id=author_id, action="add_insight", target_type="insight", target_id=insight.id)
        session.add(log)
        session.commit()
        return insight


def get_patient_by_patient_id(pid: str) -> Patient | None:
    """
    Retrieve a patient by their unique patient ID.

    Args:
        pid (str): The patient's unique ID (not the database ID).

    Returns:
        Patient | None: The Patient object if found, otherwise None.

    Example:
        get_patient_by_patient_id("P001")
    """
    with get_session() as session:
        q = select(Patient).where(Patient.patient_id == pid)
        return session.exec(q).first()
    



def sync_user_assignments(db: Session, user: User, patient_ids: Iterable[str]) -> None:
    """
    Synchronize the list of patients assigned to a given user.

    This function ensures the user's patient list matches the provided `patient_ids`.
    If any of the given IDs don't exist, it raises an error.

    Args:
        db (Session): The current database session.
        user (User): The user whose assignments will be updated.
        patient_ids (Iterable[str]): List of patient IDs to assign.

    Raises:
        ValueError: If any patient IDs are invalid or not found in the system.

    Example:
        sync_user_assignments(db, doctor_user, ["P001", "P002"])
    """
    patient_ids = [pid for pid in patient_ids if pid]
    user.assigned_patients.clear()

    if not patient_ids:
        return

    patients = db.exec(select(Patient).where(Patient.patient_id.in_(patient_ids))).all()
    found_ids = {patient.patient_id for patient in patients}
    missing = set(patient_ids) - found_ids

    if missing:
        raise ValueError(f"Unknown patient ids: {', '.join(sorted(missing))}")

    user.assigned_patients.extend(patients)


def list_assigned_patient_ids(db: Session, user: User) -> Sequence[str]:
    """
    List all patient IDs currently assigned to a specific user.

    Args:
        db (Session): The active database session.
        user (User): The user whose patient assignments are being queried.

    Returns:
        Sequence[str]: A list of assigned patient IDs.

    Example:
        list_assigned_patient_ids(db, doctor_user)
        → ["P001", "P002"]
    """
    stmt = (
        select(Patient.patient_id)
        .join(UserPatientLink, UserPatientLink.patient_id == Patient.id)
        .where(UserPatientLink.user_id == user.id)
    )
    return [row[0] for row in db.exec(stmt).all()]


def is_user_assigned_to_patient(user_id: int, patient_db_id: int) -> bool:
    """
    Check if a specific user has access to a particular patient.

    Args:
        user_id (int): ID of the user.
        patient_db_id (int): Database ID of the patient.

    Returns:
        bool: True if the user is assigned to the patient, False otherwise.

    Example:
        is_user_assigned_to_patient(3, 10)
        → True
    """
    with get_session() as session:
        stmt = select(UserPatientLink).where(
            UserPatientLink.user_id == user_id,
            UserPatientLink.patient_id == patient_db_id,
        )
        return session.exec(stmt).first() is not None
