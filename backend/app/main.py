import os
import sys
import threading
import logging

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
ENGINE_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "..", "execution-engine"))

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth_router, strategies, accounts, trades, backtests, risk

app = FastAPI(
    title="Multi-Account Automated Trading Strategy Platform",
    description="Backend API for Strategy Builder, Account Linking, Backtesting, Risk Controls, and Trade Analytics",
    version="1.0.0"
)

# CORS Policy for Frontend Next.js integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Router Registration
app.include_router(auth_router.router, prefix="/api/auth", tags=["Auth"])
app.include_router(accounts.router, prefix="/api/accounts", tags=["Accounts"])
app.include_router(strategies.router, prefix="/api/strategies", tags=["Strategies"])
app.include_router(backtests.router, prefix="/api/backtests", tags=["Backtests"])
app.include_router(trades.router, prefix="/api/trades", tags=["Trades"])
app.include_router(risk.router, prefix="/api/risk", tags=["Risk Controls"])

def _start_engine_thread():
    try:
        if os.environ.get("START_ENGINE_THREAD", "false").lower() != "true":
            logging.info("[System Startup] Skipping background Execution Engine thread (run runner.py standalone in CMD).")
            return
        from runner import ExecutionRunner
        runner = ExecutionRunner()
        runner.run(poll_interval=1.0)
    except Exception as e:
        logging.error(f"[System Startup Exception] Failed to start Execution Engine: {e}")

@app.on_event("startup")
def start_engine():
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("TESTING") == "true":
        logging.info("[System Startup] Running in test mode. Skipping background Execution Engine thread.")
        return
    
    t = threading.Thread(target=_start_engine_thread, daemon=True)
    t.start()
    logging.info("[System Startup] Checked background engine launch permission.")

@app.get("/health")
def health_check():
    return {"status": "ok"}
