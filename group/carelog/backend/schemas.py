from pydantic import BaseModel, Field
from datetime import date
from typing import List, Optional


class UserBase(BaseModel):
    role: str
    assigned_patient_ids: Optional[List[str]] = Field(default_factory=list)


class UserCreate(UserBase):
    username: str = Field(min_length=3)
    password: str = Field(min_length=8)


class UserUpdate(UserBase):
    password: Optional[str] = Field(default=None, min_length=8)


class PatientCreate(BaseModel):
    patient_id: str
    name: str
    date_of_birth: date
    active: bool = True


class PatientUpdate(BaseModel):
    name: Optional[str] = None
    date_of_birth: Optional[date] = None
    active: Optional[bool] = None


class PatientDeactivate(BaseModel):
    active: bool
