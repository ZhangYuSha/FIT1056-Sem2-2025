# backend/crud.py
from typing import Iterable, Sequence
from sqlmodel import select, Session
from .models import User, Patient, ClinicalObservation, Insight, InsightTag, AuditLog, UserPatientLink
from .database import get_session

def create_user(username, hashed_password, role):
    with get_session() as session:
        u = User(username=username, hashed_password=hashed_password, role=role)
        session.add(u); session.commit(); session.refresh(u)
        return u

def get_user_by_username(username):
    with get_session() as session:
        q = select(User).where(User.username == username)
        return session.exec(q).first()

def create_patient(patient_id, name, dob, creator_id):
    with get_session() as session:
        q = select(Patient).where(Patient.patient_id == patient_id)
        if session.exec(q).first():
            raise ValueError("Patient ID already exists.")
        p = Patient(patient_id=patient_id, name=name, date_of_birth=dob, created_by=creator_id)
        session.add(p); session.commit(); session.refresh(p)
        log = AuditLog(user_id=creator_id, action="create_patient", target_type="patient", target_id=p.id)
        session.add(log); session.commit()
        return p

def add_clinical_observation(patient_db_id, author_id, **kwargs):
    with get_session() as session:
        obs = ClinicalObservation(patient_id=patient_db_id, author_id=author_id, **kwargs)
        session.add(obs); session.commit(); session.refresh(obs)
        log = AuditLog(user_id=author_id, action="add_clinical_observation", target_type="observation", target_id=obs.id)
        session.add(log); session.commit()
        return obs

def add_insight(patient_db_id, author_id, note, tags_csv):
    with get_session() as session:
        insight = Insight(patient_id=patient_db_id, author_id=author_id, note=note, tags=tags_csv)
        session.add(insight); session.commit(); session.refresh(insight)
        log = AuditLog(user_id=author_id, action="add_insight", target_type="insight", target_id=insight.id)
        session.add(log); session.commit()
        return insight

def get_patient_by_patient_id(pid):
    with get_session() as session:
        q = select(Patient).where(Patient.patient_id == pid)
        return session.exec(q).first()


def sync_user_assignments(db: Session, user: User, patient_ids: Iterable[str]):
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
    stmt = (
        select(Patient.patient_id)
        .join(UserPatientLink, UserPatientLink.patient_id == Patient.id)
        .where(UserPatientLink.user_id == user.id)
    )
    return [row[0] for row in db.exec(stmt).all()]


def is_user_assigned_to_patient(user_id: int, patient_db_id: int) -> bool:
    with get_session() as session:
        stmt = select(UserPatientLink).where(
            UserPatientLink.user_id == user_id,
            UserPatientLink.patient_id == patient_db_id,
        )
        return session.exec(stmt).first() is not None
