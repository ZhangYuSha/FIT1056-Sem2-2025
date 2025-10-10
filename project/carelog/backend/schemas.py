"""
backend/schemas.py

This file defines **data validation and serialization models** using Pydantic.
These models act as “blueprints” for the data that enters and leaves the system 
through API requests and responses.

They ensure that all data follows a strict, predictable structure — 
for example, when creating a new user or updating patient information.

Each class here corresponds to a specific type of action or data structure:
    - User creation and updates
    - Patient creation and updates
    - Deactivation requests
"""

from pydantic import BaseModel, Field
from datetime import date
from typing import List, Optional


# ============================================================
# USER MODELS
# ============================================================

class UserBase(BaseModel):
    """
    Base structure for all User-related data.

    This model defines the common attributes shared across user creation,
    updates, and data retrieval.

    Attributes:
        role (str): 
            The role assigned to the user in the system.
            Example: "admin", "doctor", or "nurse".
        
        assigned_patient_ids (Optional[List[str]]): 
            A list of patient IDs that are assigned to this user.
            For example, a doctor may have multiple patients under their care.
    """
    role: str
    assigned_patient_ids: Optional[List[str]] = Field(
        default_factory=list,
        description="List of unique patient IDs assigned to the user."
    )


class UserCreate(UserBase):
    """
    Schema for creating a new user.

    This model ensures that when someone registers or an admin creates a new user,
    all required details meet the validation criteria.

    Inherits from:
        UserBase (for shared attributes like role and assigned patients)

    Additional Attributes:
        username (str): 
            The unique name used for login or identification.
            Must have at least 3 characters.

        password (str): 
            The secret authentication key chosen by the user.
            Must have at least 8 characters for security.
    """
    username: str = Field(
        min_length=3,
        description="Unique username for the user (min length: 3 characters)."
    )
    password: str = Field(
        min_length=8,
        description="Password for the user (min length: 8 characters)."
    )


class UserUpdate(UserBase):
    """
    Schema for updating an existing user.

    This model is used when modifying user information, 
    such as changing their password or assigned patients.

    Attributes:
        password (Optional[str]): 
            A new password if the user wants to reset or update it.
            Optional — can be left blank if no change is needed.
    """
    password: Optional[str] = Field(
        default=None,
        min_length=8,
        description="Optional password update (min length: 8 characters)."
    )


# ============================================================
# PATIENT MODELS
# ============================================================

class PatientCreate(BaseModel):
    """
    Schema for creating a new patient record.

    This model defines the data structure for adding a new patient to the system.

    Attributes:
        patient_id (str): 
            A unique identifier for the patient (e.g., hospital ID or medical record number).

        name (str): 
            Full name of the patient.

        date_of_birth (date): 
            The patient's date of birth in the format YYYY-MM-DD.

        active (bool): 
            Indicates if the patient is currently active in the system.
            Defaults to True (active).
    """
    patient_id: str = Field(
        description="Unique patient identifier (e.g., hospital record ID)."
    )
    name: str = Field(
        description="Full name of the patient."
    )
    date_of_birth: date = Field(
        description="Date of birth (YYYY-MM-DD)."
    )
    active: bool = Field(
        default=True,
        description="Status flag — True if the patient is active."
    )


class PatientUpdate(BaseModel):
    """
    Schema for updating existing patient details.

    Used when modifying patient information such as name, date of birth, 
    or activation status.

    Attributes:
        name (Optional[str]): 
            The patient's updated name (if applicable).

        date_of_birth (Optional[date]): 
            Updated date of birth (if applicable).

        active (Optional[bool]): 
            Used to toggle the patient’s active/inactive status.
    """
    name: Optional[str] = Field(
        default=None,
        description="Updated name of the patient."
    )
    date_of_birth: Optional[date] = Field(
        default=None,
        description="Updated date of birth (if applicable)."
    )
    active: Optional[bool] = Field(
        default=None,
        description="Update to patient's active status (True or False)."
    )


class PatientDeactivate(BaseModel):
    """
    Schema for deactivating or reactivating a patient.

    This is used when marking a patient as inactive 
    (e.g., discharged or no longer under care).

    Attributes:
        active (bool): 
            Boolean flag indicating whether the patient remains active.
            - True → Active
            - False → Inactive
    """
    active: bool = Field(
        description="Set to False to deactivate the patient, True to reactivate."
    )
