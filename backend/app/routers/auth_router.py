import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, EmailStr

from app.core.db_client import fetch_one, execute_query
from app.core.auth import hash_password, verify_password, create_access_token, get_current_user

router = APIRouter()

class UserRegister(BaseModel):
    email: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str

@router.post("/register", response_model=TokenResponse)
def register(user_in: UserRegister):
    existing = fetch_one("SELECT id FROM users WHERE email = ?", (user_in.email,))
    if existing:
        raise HTTPException(status_code=400, detail="Email address is already registered.")

    user_id = str(uuid.uuid4())
    pw_hash = hash_password(user_in.password)
    now = datetime.utcnow().isoformat()

    execute_query("""
        INSERT INTO users (id, email, password_hash, created_at)
        VALUES (?, ?, ?, ?)
    """, (user_id, user_in.email, pw_hash, now))

    # Initialize risk limits for new user
    execute_query("""
        INSERT INTO risk_limits (id, user_id, max_position_size, max_daily_loss, kill_switch_active, created_at)
        VALUES (?, ?, 10.0, 500.0, 0, ?)
    """, (str(uuid.uuid4()), user_id, now))

    token = create_access_token({"sub": user_id, "email": user_in.email})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user_id,
        "email": user_in.email
    }

@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin):
    user = fetch_one("SELECT * FROM users WHERE email = ?", (credentials.email,))
    if not user or not user["password_hash"] or not verify_password(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = create_access_token({"sub": user["id"], "email": user["email"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user["id"],
        "email": user["email"]
    }

@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {
        "user_id": current_user["id"],
        "email": current_user["email"],
        "created_at": current_user.get("created_at")
    }
