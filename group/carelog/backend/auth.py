# backend/auth.py
import re
from datetime import datetime, timedelta
from jose import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, Header
from sqlmodel import Session, select
from .models import User
from .database import get_session

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SECRET_KEY = "CHANGE_THIS_TO_A_STRONG_SECRET_IN_PROD"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 8

PASSWORD_REGEX = re.compile(r"^(?=.{8,})(?=.*[A-Z])(?=.*\d).*$")

def _truncate_for_bcrypt(secret: str) -> str:
    """Return ``secret`` capped at 72 characters to satisfy bcrypt limits."""

    return secret[:72]


def verify_password(plain: str, hashed: str) -> bool:
    """Return True when ``plain`` matches ``hashed`` after bcrypt-friendly truncation."""

    return pwd_context.verify(_truncate_for_bcrypt(plain), hashed)

def get_password_hash(password: str) -> str:
    """Hash ``password`` after trimming to bcrypt's 72 character limit."""

    return pwd_context.hash(_truncate_for_bcrypt(password))

def validate_password_policy(password: str):
    if not PASSWORD_REGEX.match(password):
        raise HTTPException(status_code=400, detail="Password must be >=8 chars, include one uppercase and one number.")

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def authenticate_user(session: Session, username: str, password: str):
    statement = select(User).where(User.username == username)
    user = session.exec(statement).first()
    if not user:
        return None
    if user.locked:
        raise HTTPException(status_code=403, detail="Account locked due to failed login attempts.")
    if not verify_password(password, user.hashed_password):
        user.failed_logins += 1
        if user.failed_logins >= 5:
            user.locked = True  # lock after 5 fails per FR01 acceptance criteria. :contentReference[oaicite:6]{index=6}
        session.add(user); session.commit()
        return None
    # success
    user.failed_logins = 0
    session.add(user); session.commit()
    return user

def get_current_user(authorization: str = Header(...)):
    try:
        scheme, token = authorization.split()
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        role = payload.get("role")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
    with get_session() as session:
        u = session.exec(select(User).where(User.username == username)).first()
        if not u:
            raise HTTPException(status_code=401, detail="User not found")
        return u
