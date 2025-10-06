# backend/app/deps.py

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Iterable
from backend.database import get_session as SessionLocal
from backend.auth import get_current_user

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def _normalize_role(role: str) -> str:
    return (role or "").strip().lower()


def require_role(*roles: str):
    allowed = {_normalize_role(r) for r in roles if r}
    if not allowed:
        raise ValueError("At least one role must be supplied to require_role")

    def role_dependency(current_user=Depends(get_current_user)):
        if _normalize_role(current_user.role) not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user

    return role_dependency


def require_any_role(roles: Iterable[str]):
    return require_role(*roles)


def require_authenticated(current_user=Depends(get_current_user)):
    return current_user

# You need to implement get_current_user, typically from your auth system.