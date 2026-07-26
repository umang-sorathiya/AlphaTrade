import sys
import os
import pytest

USER_SITE = r"C:\Users\Umang\AppData\Roaming\Python\Python313\site-packages"
if USER_SITE not in sys.path and os.path.exists(USER_SITE):
    sys.path.insert(0, USER_SITE)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
BACKEND_DIR = os.path.join(PARENT_DIR, "backend")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.core.db_client import init_db

@pytest.fixture(autouse=True)
def setup_db():
    init_db()

def test_health():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

def test_auth_and_protected_routes():
    client = TestClient(app)
    email = f"pytest_{os.urandom(4).hex()}@alphatrade.io"
    reg_res = client.post("/api/auth/register", json={"email": email, "password": "TestPassword123!"})
    assert reg_res.status_code == 200
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == email

    test_conn_res = client.post("/api/accounts/test-connection", headers=headers, json={
        "broker_type": "mt5",
        "mt5_login": "50123984",
        "mt5_password": "TestPassword123!",
        "mt5_server": "Exness-MT5Real"
    })
    assert test_conn_res.status_code == 200
    assert test_conn_res.json()["status"] == "connected"

    acc_res = client.post("/api/accounts/", headers=headers, json={
        "broker_type": "mt5",
        "asset_class": "gold",
        "label": "Pytest Gold Account",
        "mt5_login": "50123984",
        "mt5_password": "TestPassword123!",
        "mt5_server": "Exness-MT5Real"
    })
    assert acc_res.status_code == 200
    acc_id = acc_res.json()["account"]["id"]

    list_acc = client.get("/api/accounts/", headers=headers)
    assert list_acc.status_code == 200
    assert len(list_acc.json()["accounts"]) > 0

    strat_res = client.post("/api/strategies/", headers=headers, json={
        "name": "Pytest MA Crossover",
        "strategy_type": "indicator",
        "config": {"indicator": "ma_cross", "fast_period": 10, "slow_period": 30}
    })
    assert strat_res.status_code == 200
    strat_id = strat_res.json()["strategy"]["id"]

    toggle_res = client.post("/api/strategies/toggle-live", headers=headers, json={
        "strategy_id": strat_id,
        "account_id": acc_id,
        "enable": True
    })
    assert toggle_res.status_code == 200

    sum_res = client.get("/api/trades/summary", headers=headers)
    assert sum_res.status_code == 200
    assert "pnl" in sum_res.json()

    risk_res = client.get("/api/risk/", headers=headers)
    assert risk_res.status_code == 200
    
    ks_res = client.post("/api/risk/kill-switch", headers=headers, json={"active": True})
    assert ks_res.status_code == 200
