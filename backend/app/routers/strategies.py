import uuid
import json
from datetime import datetime
from typing import Literal, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.core.db_client import fetch_all, fetch_one, execute_query
from app.core.queue import send_command
from app.core.auth import get_current_user

router = APIRouter()

class StrategyCreate(BaseModel):
    name: str
    strategy_type: Literal["indicator", "custom_script", "ml_model"]
    config: Dict[str, Any]

class LiveToggle(BaseModel):
    strategy_id: str
    account_id: str
    enable: bool
    max_position_size: Optional[float] = 1.0
    max_daily_loss: Optional[float] = 200.0

@router.get("/")
def list_strategies(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    strategies = fetch_all("""
        SELECT id, user_id, name, strategy_type, config, is_active, created_at, updated_at
        FROM strategies
        ORDER BY created_at DESC
    """)

    for strat in strategies:
        try:
            strat["config"] = json.loads(strat["config"])
        except Exception:
            pass
        
        links = fetch_all("""
            SELECT l.id, l.account_id, l.is_live, a.label, a.broker_type, a.asset_class
            FROM strategy_account_links l
            JOIN accounts a ON a.id = l.account_id
            WHERE l.strategy_id = ? AND a.is_active = 1
        """, (strat["id"],))
        strat["account_links"] = links

    return {"strategies": strategies}

@router.post("/")
def create_strategy(strategy: StrategyCreate, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    strat_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    config_json = json.dumps(strategy.config)

    execute_query("""
        INSERT INTO strategies (id, user_id, name, strategy_type, config, is_active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, 1, ?, ?)
    """, (strat_id, user_id, strategy.name, strategy.strategy_type, config_json, now, now))

    active_accs = fetch_all("SELECT id FROM accounts WHERE is_active = 1")
    for acc in active_accs:
        execute_query("""
            INSERT INTO strategy_account_links (id, strategy_id, account_id, is_live, max_position_size, max_daily_loss, created_at)
            VALUES (?, ?, ?, 1, 1.0, 200.0, ?)
            ON CONFLICT(strategy_id, account_id) DO UPDATE SET is_live = 1
        """, (str(uuid.uuid4()), strat_id, acc["id"], now))

    send_command("enable_live", {
        "user_id": user_id,
        "strategy_id": strat_id
    })

    return {
        "status": "created",
        "strategy": {
            "id": strat_id,
            "user_id": user_id,
            "name": strategy.name,
            "strategy_type": strategy.strategy_type,
            "config": strategy.config,
            "is_active": True,
            "created_at": now
        }
    }

@router.delete("/{strategy_id}")
def delete_strategy(strategy_id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    execute_query("DELETE FROM strategy_account_links WHERE strategy_id = ?", (strategy_id,))
    affected = execute_query("DELETE FROM strategies WHERE id = ?", (strategy_id,))
    if not affected:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return {"status": "deleted", "strategy_id": strategy_id}

@router.post("/toggle-live")
def toggle_live(toggle: LiveToggle, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    now = datetime.utcnow().isoformat()
    link_id = str(uuid.uuid4())

    if toggle.enable:
        execute_query("""
            INSERT INTO strategy_account_links (id, strategy_id, account_id, is_live, max_position_size, max_daily_loss, created_at)
            VALUES (?, ?, ?, 1, ?, ?, ?)
            ON CONFLICT(strategy_id, account_id) DO UPDATE SET
                is_live = 1,
                max_position_size = excluded.max_position_size,
                max_daily_loss = excluded.max_daily_loss
        """, (link_id, toggle.strategy_id, toggle.account_id, toggle.max_position_size, toggle.max_daily_loss, now))
        
        execute_query("UPDATE strategies SET is_active = 1, updated_at = ? WHERE id = ?", (now, toggle.strategy_id))
        command = "enable_live"
    else:
        execute_query("""
            UPDATE strategy_account_links SET is_live = 0 WHERE strategy_id = ? AND account_id = ?
        """, (toggle.strategy_id, toggle.account_id))
        command = "disable_live"

    send_command(command, {
        "user_id": user_id,
        "strategy_id": toggle.strategy_id,
        "account_id": toggle.account_id,
        "max_position_size": toggle.max_position_size,
        "max_daily_loss": toggle.max_daily_loss
    })

    return {
        "status": "updated",
        "strategy_id": toggle.strategy_id,
        "account_id": toggle.account_id,
        "is_live": toggle.enable
    }

@router.put("/{strategy_id}")
def update_strategy(strategy_id: str, strategy: StrategyCreate, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    config_json = json.dumps(strategy.config)
    now = datetime.utcnow().isoformat()

    affected = execute_query("""
        UPDATE strategies 
        SET name = ?, strategy_type = ?, config = ?, updated_at = ?
        WHERE id = ?
    """, (strategy.name, strategy.strategy_type, config_json, now, strategy_id))

    if not affected:
        raise HTTPException(status_code=404, detail="Strategy not found")

    return {"status": "updated"}
