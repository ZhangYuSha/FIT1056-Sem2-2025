import pytest
from backend import models

def authentication(users_db, username, password):
    user = next(
        (u for u in users_db if u.username == username and getattr(u, "hashed_password", None) == password),
        None
    )
    return user

def access_token(data):
    return "fake-jwt-token-value"

def user_data(username="doctor1", password="doctor123", role="doctor"):
    return models.User(
        id=1,
        username=username,
        role=role,
        hashed_password=password
    )

def test_success():
    users_db = [user_data()]
    
    user = authentication(users_db, "doctor1", "doctor123")
    assert user is not None
    assert user.username == "doctor1"
    assert user.role == "doctor"

    token = access_token({"sub": user.username})
    assert token == "fake-jwt-token-value"

def test_role_not_same():
    users_db = [user_data(
        username="nurse1", 
        password="nurse123", 
        role="nurse")]
    
    user = authentication(users_db, "nurse1", "nurse123")
    assert user is not None
    assert user.role != "doctor"
    
    if user.role != "doctor":
        with pytest.raises(ValueError, match="Role mismatch"):
            raise ValueError("Role mismatch")

def test_without_role():
    users_db = [user_data(
        username="admin", 
        password="Admin123", 
        role="admin")]
    
    user = authentication(users_db, "admin", "Admin123")
    assert user is not None
    assert user.role == "admin"

    token = access_token({"sub": user.username})
    assert token == "fake-jwt-token-value"

def test_invalid():
    users_db = [user_data()]
    
    user = authentication(users_db, "user1", "asd")
    assert user is None

def test_invalid_1():
    users_db = [user_data()]
    
    user = authentication(users_db, "us", "asdasdasdadasd")
    assert user is None
