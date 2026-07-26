from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional

from app.core.db_client import fetch_one, execute_query
from app.core.queue import send_command
from app.core.auth import get_current_user

router = APIRouter()

class KillSwitchToggle(BaseModel):
    active: bool
    account_id: Optional[str] = None

class GlobalRiskUpdate(BaseModel):
    max_position_size: float
    max_daily_loss: float

@router.get("/")
def get_risk_status(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    risk = fetch_one("SELECT * FROM risk_limits WHERE user_id = ? AND account_id IS NULL", (user_id,))
    if not risk:
        risk = {"max_position_size": 10.0, "max_daily_loss": 500.0, "kill_switch_active": 0}
    return {
        "user_id": user_id,
        "max_position_size": risk["max_position_size"],
        "max_daily_loss": risk["max_daily_loss"],
        "kill_switch_active": bool(risk["kill_switch_active"])
    }

@router.post("/kill-switch")
def toggle_kill_switch(payload: KillSwitchToggle, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    active_val = 1 if payload.active else 0
    if payload.account_id:
        execute_query("""
            UPDATE risk_limits SET kill_switch_active = ? WHERE user_id = ? AND account_id = ?
        """, (active_val, user_id, payload.account_id))
    else:
        execute_query("""
            UPDATE risk_limits SET kill_switch_active = ? WHERE user_id = ? AND account_id IS NULL
        """, (active_val, user_id))

    send_command("kill_switch", {
        "active": payload.active,
        "account_id": payload.account_id,
        "user_id": user_id
    })

    return {
        "status": "kill_switch_updated",
        "active": payload.active,
        "scope": "account" if payload.account_id else "global"
    }

@router.post("/limits")
def update_risk_limits(limits: GlobalRiskUpdate, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    
    row = fetch_one("SELECT id FROM risk_limits WHERE user_id = ? AND account_id IS NULL", (user_id,))
    if row:
        execute_query("""
            UPDATE risk_limits SET max_position_size = ?, max_daily_loss = ?
            WHERE user_id = ? AND account_id IS NULL
        """, (limits.max_position_size, limits.max_daily_loss, user_id))
    else:
        import uuid
        from datetime import datetime
        execute_query("""
            INSERT INTO risk_limits (id, user_id, max_position_size, max_daily_loss, kill_switch_active, created_at)
            VALUES (?, ?, ?, ?, 0, ?)
        """, (str(uuid.uuid4()), user_id, limits.max_position_size, limits.max_daily_loss, datetime.utcnow().isoformat()))

    return {"status": "limits_updated", "limits": limits}
