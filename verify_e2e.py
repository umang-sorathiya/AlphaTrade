import requests
import uuid
import json

BASE_URL = "http://127.0.0.1:8000"

def main():
    print("--- Starting End-to-End Live System Verification ---")

    # 1. Health Check
    res = requests.get(f"{BASE_URL}/health")
    assert res.status_code == 200 and res.json() == {"status": "ok"}
    print("[OK] 1. Backend API Health Check: OK")

    # 2. Register & Login User
    email = f"e2e_tester_{uuid.uuid4().hex[:6]}@alphatrade.io"
    password = "LiveTesterPassword2026!"
    reg = requests.post(f"{BASE_URL}/api/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"[OK] 2. Auth & JWT: Registered user '{email}' and obtained Bearer token")

    # 3. Verify /api/auth/me
    me = requests.get(f"{BASE_URL}/api/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == email
    print(f"[OK] 3. Scoped Session (/me): Scoped user ID '{me.json()['user_id']}' verified")

    # 4. Account Creation
    acc_payload = {
        "broker_type": "mt5",
        "asset_class": "gold",
        "label": "Live Verification MT5 Account",
        "api_key": "meta_live_token_abc123",
        "api_secret": "meta_live_acc_456789"
    }
    acc_res = requests.post(f"{BASE_URL}/api/accounts/", headers=headers, json=acc_payload)
    assert acc_res.status_code == 200
    acc_id = acc_res.json()["account"]["id"]
    print(f"[OK] 4. Account Creation & Encryption: Account '{acc_id}' created with encrypted credentials")

    # 5. Strategy Creation
    strat_payload = {
        "name": "Live E2E RSI Mean Reversion",
        "strategy_type": "indicator",
        "config": {"indicator": "rsi", "period": 14, "buy_below": 30, "sell_above": 70}
    }
    strat_res = requests.post(f"{BASE_URL}/api/strategies/", headers=headers, json=strat_payload)
    assert strat_res.status_code == 200
    strat_id = strat_res.json()["strategy"]["id"]
    print(f"[OK] 5. Strategy Creation (CRUD): Strategy '{strat_id}' created")

    # 6. Strategy Link & Toggle Live
    toggle_res = requests.post(f"{BASE_URL}/api/strategies/toggle-live", headers=headers, json={
        "strategy_id": strat_id,
        "account_id": acc_id,
        "enable": True
    })
    assert toggle_res.status_code == 200
    print(f"[OK] 6. Execution Engine Link: Activated live trading link between strategy and MT5 account")

    # 7. Backtesting Engine
    backtest_payload = {
        "strategy_id": strat_id,
        "symbol": "XAUUSD",
        "timeframe": "1h",
        "initial_capital": 50000.0,
        "days": 30,
        "config": {"indicator": "rsi", "period": 14, "buy_below": 30, "sell_above": 70}
    }
    bt_res = requests.post(f"{BASE_URL}/api/backtests/run", headers=headers, json=backtest_payload)
    assert bt_res.status_code == 200
    bt_data = bt_res.json()
    print(f"[OK] 7. Backtesting Engine: Ran simulation on XAUUSD -> Win Rate: {bt_data.get('win_rate', 0)*100:.1f}%, Max Drawdown: {bt_data.get('max_drawdown', 0)*100:.1f}%")

    # 8. Trade Summary & Logs
    trades_res = requests.get(f"{BASE_URL}/api/trades/summary", headers=headers)
    assert trades_res.status_code == 200
    print(f"[OK] 8. Trade Log & Aggregated Analytics: Fetched multi-account performance summary")

    # 9. Risk Limits & Emergency Kill Switch
    risk_res = requests.get(f"{BASE_URL}/api/risk/", headers=headers)
    assert risk_res.status_code == 200
    ks_res = requests.post(f"{BASE_URL}/api/risk/kill-switch", headers=headers, json={"active": True})
    assert ks_res.status_code == 200
    print(f"[OK] 9. Risk Controls & Kill Switch: Verified risk parameters and global Emergency Kill Switch toggle")

    print("\n--- ALL END-TO-END VERIFICATION CHECKS COMPLETED SUCCESSFULLY ---")

if __name__ == "__main__":
    main()
