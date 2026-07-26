import sys
import os
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

ENGINE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "execution-engine"))
if ENGINE_PATH not in sys.path:
    sys.path.insert(0, ENGINE_PATH)

from app.core.db_client import fetch_all, fetch_one, execute_query
from app.core.queue import send_command
from app.core.auth import get_current_user

router = APIRouter()

class BacktestRequest(BaseModel):
    strategy_id: Optional[str] = None
    strategy_type: str = "indicator"
    config: Dict[str, Any]
    symbol: str = "BTC/USDT"
    bars_count: int = 200

@router.post("/run")
def run_backtest_endpoint(req: BacktestRequest, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        from core.backtester import run_backtest
        from core.strategy_base import Bar
        from strategies.indicator_strategy import IndicatorStrategy
        from strategies.custom_script_strategy import CustomScriptStrategy
        from strategies.ml_strategy import MLStrategy

        if req.strategy_type == "custom_script":
            strat = CustomScriptStrategy(req.config)
        elif req.strategy_type == "ml_model":
            strat = MLStrategy(req.config)
        else:
            strat = IndicatorStrategy(req.config)

        bars = []
        base_price = 65000.0 if "BTC" in req.symbol else (2400.0 if "XAU" in req.symbol or "GOLD" in req.symbol.upper() else 100.0)
        import random
        random.seed(42)
        price = base_price
        now_ts = datetime.utcnow().timestamp() - (req.bars_count * 3600)

        for i in range(req.bars_count):
            change = (random.random() - 0.49) * (price * 0.015)
            open_p = price
            close_p = price + change
            high_p = max(open_p, close_p) + (random.random() * price * 0.005)
            low_p = min(open_p, close_p) - (random.random() * price * 0.005)
            vol = random.random() * 50.0 + 10.0
            
            bars.append(Bar(
                timestamp=now_ts + (i * 3600),
                open=round(open_p, 2),
                high=round(high_p, 2),
                low=round(low_p, 2),
                close=round(close_p, 2),
                volume=round(vol, 2)
            ))
            price = close_p

        result = run_backtest(strat, bars, starting_equity=10000.0)

        bt_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        if req.strategy_id:
            execute_query("""
                INSERT INTO backtest_results (id, user_id, strategy_id, symbol, date_range_start, date_range_end, equity_curve, win_rate, max_drawdown, sharpe_ratio, trade_list, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                bt_id,
                user_id,
                req.strategy_id,
                req.symbol,
                datetime.fromtimestamp(bars[0].timestamp).strftime("%Y-%m-%d"),
                datetime.fromtimestamp(bars[-1].timestamp).strftime("%Y-%m-%d"),
                json.dumps(result.equity_curve),
                result.win_rate,
                result.max_drawdown,
                result.sharpe_ratio,
                json.dumps(result.trades),
                now
            ))

        send_command("run_backtest", {**req.model_dump(), "user_id": user_id})

        return {
            "status": "success",
            "backtest_id": bt_id,
            "win_rate": result.win_rate,
            "max_drawdown": result.max_drawdown,
            "sharpe_ratio": result.sharpe_ratio,
            "equity_curve": result.equity_curve,
            "trades": result.trades
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Backtest error: {str(e)}")

@router.get("/{strategy_id}")
def get_backtest_results(strategy_id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    results = fetch_all("""
        SELECT * FROM backtest_results WHERE strategy_id = ? AND user_id = ? ORDER BY created_at DESC
    """, (strategy_id, user_id))
    for r in results:
        try:
            r["equity_curve"] = json.loads(r["equity_curve"])
            r["trade_list"] = json.loads(r["trade_list"])
        except Exception:
            pass
    return {"results": results}
