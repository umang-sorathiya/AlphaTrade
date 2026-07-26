from typing import Optional
from fastapi import APIRouter, Depends
from app.core.db_client import fetch_all, fetch_one
from app.core.auth import get_current_user

router = APIRouter()

@router.get("/")
def list_trades(account_id: Optional[str] = None, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    if account_id:
        trades = fetch_all("""
            SELECT t.*, a.label as account_label, COALESCE(s.name, 'Manual / MT5 Terminal') as strategy_name
            FROM trades t
            LEFT JOIN accounts a ON a.id = t.account_id
            LEFT JOIN strategies s ON s.id = t.strategy_id
            WHERE t.user_id = ? AND t.account_id = ?
            ORDER BY t.opened_at DESC
            LIMIT 200
        """, (user_id, account_id))
    else:
        trades = fetch_all("""
            SELECT t.*, a.label as account_label, COALESCE(s.name, 'Manual / MT5 Terminal') as strategy_name
            FROM trades t
            LEFT JOIN accounts a ON a.id = t.account_id
            LEFT JOIN strategies s ON s.id = t.strategy_id
            WHERE t.user_id = ?
            ORDER BY t.opened_at DESC
            LIMIT 200
        """, (user_id,))
    return {"trades": trades}

@router.get("/open")
def list_open_trades(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    open_trades = fetch_all("""
        SELECT t.*, a.label as account_label, COALESCE(s.name, 'Manual / MT5 Terminal') as strategy_name
        FROM trades t
        LEFT JOIN accounts a ON a.id = t.account_id
        LEFT JOIN strategies s ON s.id = t.strategy_id
        WHERE t.user_id = ? AND t.status = 'open'
        ORDER BY t.opened_at DESC
    """, (user_id,))
    return {"open_positions": open_trades}

@router.get("/summary")
def trade_summary(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    accounts = fetch_all("""
        SELECT id, label, broker_type, asset_class, balance, equity, margin, free_margin, margin_level, floating_pnl, currency
        FROM accounts
        WHERE user_id = ? AND is_active = 1
    """, (user_id,))

    trades = fetch_all("SELECT pnl, status, exit_price FROM trades WHERE user_id = ?", (user_id,))
    
    total_balance = sum(a.get("balance") or 0.0 for a in accounts)
    total_equity = sum(a.get("equity") or 0.0 for a in accounts)
    total_margin = sum(a.get("margin") or 0.0 for a in accounts)
    total_free_margin = sum(a.get("free_margin") or 0.0 for a in accounts)
    floating_pnl = sum(a.get("floating_pnl") or 0.0 for a in accounts)

    total_realized_pnl = sum(t["pnl"] or 0.0 for t in trades if t["status"] == "closed")
    closed_trades = [t for t in trades if t["status"] == "closed"]
    winning_trades = [t for t in closed_trades if (t["pnl"] or 0) > 0]
    win_rate = (len(winning_trades) / len(closed_trades)) if closed_trades else 0.0
    
    real_account_ids = []
    for a in accounts:
        label_lower = (a.get("label") or "").lower()
        broker_lower = (a.get("broker_type") or "").lower()
        is_mock = (
            "demo" in label_lower or "mock" in label_lower or "test" in label_lower or "pytest" in label_lower
            or "demo" in broker_lower or "mock" in broker_lower or "test" in broker_lower or "pytest" in broker_lower
            or broker_lower == "mock"
        )
        if not is_mock and broker_lower == "mt5":
            real_account_ids.append(a["id"])

    open_positions = fetch_all("SELECT id, account_id FROM trades WHERE user_id = ? AND status = 'open'", (user_id,))
    real_open_positions = [t for t in open_positions if t["account_id"] in real_account_ids]
    open_positions_count = len(real_open_positions)
    
    cumulative = 0.0
    peak = 0.0
    max_drawdown = 0.0
    for t in closed_trades:
        cumulative += (t["pnl"] or 0.0)
        if cumulative > peak:
            peak = cumulative
        if peak > 0:
            dd = (peak - cumulative) / peak
            if dd > max_drawdown:
                max_drawdown = dd

    strat_count = fetch_one("SELECT COUNT(*) as cnt FROM strategies WHERE user_id = ? AND is_active = 1", (user_id,))

    per_account = []
    for a in accounts:
        acc_open_trades = [t for t in open_positions if t["account_id"] == a["id"]]
        per_account.append({
            "account_id": a["id"],
            "label": a["label"],
            "broker_type": a["broker_type"],
            "asset_class": a["asset_class"],
            "balance": a.get("balance") or 0.0,
            "equity": a.get("equity") or 0.0,
            "margin": a.get("margin") or 0.0,
            "free_margin": a.get("free_margin") or 0.0,
            "margin_level": a.get("margin_level") or 0.0,
            "floating_pnl": a.get("floating_pnl") or 0.0,
            "currency": a.get("currency") or "USD",
            "open_positions": len(acc_open_trades)
        })

    return {
        "pnl": total_realized_pnl,
        "total_balance": total_balance,
        "total_equity": total_equity,
        "total_margin": total_margin,
        "total_free_margin": total_free_margin,
        "floating_pnl": floating_pnl,
        "win_rate": win_rate,
        "max_drawdown": max_drawdown,
        "open_positions": open_positions_count,
        "active_accounts": len(accounts),
        "active_strategies": strat_count["cnt"] if strat_count else 0,
        "per_account": per_account
    }
