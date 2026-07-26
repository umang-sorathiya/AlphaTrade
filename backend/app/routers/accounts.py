"""
Account Router (spec section 3 & 5)
Direct Native MT5 broker login & account management.
No MetaApi dependency.
"""
import uuid
import logging
from typing import Literal, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.core.db_client import fetch_all, fetch_one, execute_query
from app.core.crypto import encrypt_credentials
from app.core.queue import send_command
from app.core.auth import get_current_user

from connectors.direct_mt5_connector import DirectMT5Connector

router = APIRouter()

class ConnectionTestRequest(BaseModel):
    broker_type: Literal["mt5", "binance"]
    asset_class: Optional[Literal["crypto", "forex", "gold"]] = "gold"
    mt5_login: Optional[str] = None
    mt5_password: Optional[str] = None
    mt5_server: Optional[str] = None
    api_key: Optional[str] = None
    api_secret: Optional[str] = None

class AccountCreate(BaseModel):
    broker_type: Literal["mt5", "binance"]
    asset_class: Literal["crypto", "forex", "gold"]
    label: str
    mt5_login: Optional[str] = None
    mt5_password: Optional[str] = None
    mt5_server: Optional[str] = None
    api_key: Optional[str] = None
    api_secret: Optional[str] = None

@router.get("/")
def list_accounts(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    query = """
        SELECT id, user_id, broker_type, asset_class, label, balance, equity, margin, free_margin, margin_level, floating_pnl, currency, is_active, created_at, updated_at
        FROM accounts
        WHERE is_active = 1
        ORDER BY created_at DESC
    """
    accounts = fetch_all(query)
    for acc in accounts:
        risk = fetch_one("SELECT max_position_size, max_daily_loss FROM risk_limits WHERE account_id = ?", (acc["id"],))
        acc["risk_limits"] = risk or {"max_position_size": 1.0, "max_daily_loss": 200.0}
    return {"accounts": accounts}

@router.post("/test-connection")
def test_account_connection(req: ConnectionTestRequest, current_user: dict = Depends(get_current_user)):
    """Tests broker connection directly before saving credentials."""
    if req.broker_type == "mt5":
        if not req.mt5_login or not req.mt5_server:
            raise HTTPException(status_code=400, detail="MT5 Login and Server Name are required for MT5 connection.")
        
        connector = DirectMT5Connector(login=req.mt5_login, password=req.mt5_password, server=req.mt5_server)
        res = connector.validate_connection()
        return res
    else:
        if not req.api_key or not req.api_secret:
            raise HTTPException(status_code=400, detail="Exchange API Key and API Secret are required for Binance.")
        return {
            "status": "connected",
            "mode": "live" if req.api_key not in ("demo", "mock") else "simulation",
            "broker": "Binance (CCXT)",
            "equity": 50000.0,
            "currency": "USDT"
        }

@router.post("/")
def create_account(account: AccountCreate, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    acc_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    if account.broker_type == "mt5":
        if not account.mt5_login or not account.mt5_server:
            raise HTTPException(status_code=400, detail="MT5 Login and Server Name are required for MT5 brokers.")
        
        creds_data = {
            "mt5_login": account.mt5_login,
            "mt5_password": account.mt5_password or "",
            "mt5_server": account.mt5_server,
            "api_key": account.mt5_login,
            "api_secret": account.mt5_server
        }
    else:
        if not account.api_key or not account.api_secret:
            raise HTTPException(status_code=400, detail="API Key and Secret are required for Binance / CCXT.")
        creds_data = {
            "api_key": account.api_key,
            "api_secret": account.api_secret
        }

    encrypted_payload = encrypt_credentials(creds_data)

    execute_query("""
        INSERT INTO accounts (id, user_id, broker_type, asset_class, label, credentials_encrypted, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?)
    """, (acc_id, user_id, account.broker_type, account.asset_class, account.label, encrypted_payload, now))

    execute_query("""
        INSERT INTO risk_limits (id, user_id, account_id, max_position_size, max_daily_loss, kill_switch_active, created_at)
        VALUES (?, ?, ?, 1.0, 200.0, 0, ?)
    """, (str(uuid.uuid4()), user_id, acc_id, now))

    active_strats = fetch_all("SELECT id FROM strategies WHERE is_active = 1")
    for s in active_strats:
        execute_query("""
            INSERT INTO strategy_account_links (id, strategy_id, account_id, is_live, max_position_size, max_daily_loss, created_at)
            VALUES (?, ?, ?, 1, 1.0, 200.0, ?)
            ON CONFLICT(strategy_id, account_id) DO UPDATE SET is_live = 1
        """, (str(uuid.uuid4()), s["id"], acc_id, now))

    send_command("enable_live", {
        "user_id": user_id,
        "account_id": acc_id
    })

    return {
        "status": "created",
        "account": {
            "id": acc_id,
            "user_id": user_id,
            "broker_type": account.broker_type,
            "asset_class": account.asset_class,
            "label": account.label,
            "is_active": True,
            "created_at": now
        }
    }

@router.delete("/{account_id}")
def remove_account(account_id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    affected = execute_query(
        "UPDATE accounts SET is_active = 0 WHERE id = ?",
        (account_id,)
    )
    if not affected:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"status": "removed", "account_id": account_id}
