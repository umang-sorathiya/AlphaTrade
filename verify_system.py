"""
System Verification Suite
Validates database, encryption, strategy types, backtester, risk manager, connectors, API routes, and execution runner.
"""
import sys
import os

USER_SITE = r"C:\Users\Umang\AppData\Roaming\Python\Python313\site-packages"
if USER_SITE not in sys.path and os.path.exists(USER_SITE):
    sys.path.insert(0, USER_SITE)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(CURRENT_DIR, "backend")
ENGINE_DIR = os.path.join(CURRENT_DIR, "execution-engine")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from app.core.db_client import init_db, fetch_all, fetch_one, execute_query
from app.core.crypto import encrypt_credentials, decrypt_credentials
from core.strategy_base import Bar, Signal
from core.backtester import run_backtest
from core.risk_manager import RiskManager, RiskLimits
from strategies.indicator_strategy import IndicatorStrategy
from strategies.custom_script_strategy import CustomScriptStrategy
from strategies.ml_strategy import MLStrategy
from connectors.metaapi_connector import MetaApiConnector
from connectors.ccxt_connector import CCXTConnector
from runner import ExecutionRunner

def run_tests():
    print("--- 1. Testing Database & Credential Encryption ---")
    init_db()
    enc = encrypt_credentials("my_secret_api_key", "my_secret_token_123")
    creds = decrypt_credentials(enc)
    key = creds.get("api_key")
    secret = creds.get("api_secret")
    assert key == "my_secret_api_key" and secret == "my_secret_token_123", "Encryption mismatch!"
    print("[OK] Database & AES-256 Encryption passed!")

    print("\n--- 2. Testing 3 Strategy Types ---")
    dummy_bars = [Bar(timestamp=i*3600, open=100+i, high=105+i, low=95+i, close=102+i, volume=10) for i in range(30)]
    
    ind_strat = IndicatorStrategy({"indicator": "rsi", "period": 14, "buy_below": 70, "sell_above": 90})
    sig1 = ind_strat.on_bar(dummy_bars)
    assert isinstance(sig1, Signal), "Indicator strategy failed"

    script_strat = CustomScriptStrategy({"script": "def generate_signal(bars, config):\n    return 'buy'"})
    sig2 = script_strat.on_bar(dummy_bars)
    assert sig2 == Signal.BUY, f"Custom script strategy failed: {sig2}"

    ml_strat = MLStrategy({"confidence_threshold": 0.6})
    sig3 = ml_strat.on_bar(dummy_bars)
    assert isinstance(sig3, Signal), "ML strategy failed"
    print("[OK] All 3 Strategy Types (Indicator, Custom Script, ML) passed!")

    print("\n--- 3. Testing Event-Driven Backtester ---")
    bt_res = run_backtest(ind_strat, dummy_bars, starting_equity=10000)
    assert hasattr(bt_res, "win_rate") and hasattr(bt_res, "sharpe_ratio"), "Backtester failed"
    print(f"[OK] Backtester passed! Win Rate: {bt_res.win_rate*100:.1f}%, Sharpe: {bt_res.sharpe_ratio:.2f}")

    print("\n--- 4. Testing Risk Manager & Kill Switch ---")
    rm = RiskManager(RiskLimits(max_position_size=1.0, max_daily_loss=100.0, kill_switch_active=False))
    approved, msg = rm.approve_order(Signal.BUY, current_position_size=0, proposed_size=0.5, daily_pnl_so_far=0)
    assert approved, f"Risk approval failed: {msg}"
    rm.activate_kill_switch()
    approved_ks, msg_ks = rm.approve_order(Signal.BUY, current_position_size=0, proposed_size=0.5, daily_pnl_so_far=0)
    assert not approved_ks and "kill switch" in msg_ks, "Kill switch enforcement failed"
    print("[OK] Risk Manager & Global Kill Switch passed!")

    print("\n--- 5. Testing Connectors ---")
    meta_conn = MetaApiConnector(token="demo", account_id="demo_acc")
    gold_candles = meta_conn.fetch_ohlcv("XAUUSD", limit=10)
    assert len(gold_candles) == 10, "MetaApi connector failed"
    ccxt_conn = CCXTConnector("binance", "demo", "demo")
    btc_candles = ccxt_conn.fetch_ohlcv("BTC/USDT", limit=10)
    assert len(btc_candles) == 10, "CCXT connector failed"
    print("[OK] MetaApi Gold & CCXT Crypto connectors passed!")

    print("\n--- 6. Testing Router Direct Handler Functions ---")
    from app.routers.accounts import create_account, list_accounts, AccountCreate
    from app.routers.strategies import create_strategy, list_strategies, toggle_live, StrategyCreate, LiveToggle
    from app.routers.trades import trade_summary
    from app.routers.risk import toggle_kill_switch, KillSwitchToggle

    acc_res = create_account(AccountCreate(
        broker_type="mt5",
        asset_class="gold",
        label="Test FTMO Gold Account",
        mt5_login="123456",
        mt5_password="my_password",
        mt5_server="MetaQuotes-Demo"
    ), current_user={"id": "demo-user"})
    assert acc_res["status"] == "created", "Account creation failed"
    acc_id = acc_res["account"]["id"]

    strat_res = create_strategy(StrategyCreate(
        user_id="demo-user",
        name="Test RSI Strategy",
        strategy_type="custom_script",
        config={"script": "def generate_signal(bars, config):\n    return 'buy'"}
    ), current_user={"id": "demo-user"})
    assert strat_res["status"] == "created", "Strategy creation failed"
    strat_id = strat_res["strategy"]["id"]

    toggle_res = toggle_live(LiveToggle(strategy_id=strat_id, account_id=acc_id, enable=True), current_user={"id": "demo-user"})
    assert toggle_res["status"] == "updated", "Live toggle failed"

    sum_res = trade_summary(current_user={"id": "demo-user"})
    assert "pnl" in sum_res and "active_accounts" in sum_res, "Trade summary failed"

    ks_res = toggle_kill_switch(KillSwitchToggle(active=False, user_id="demo-user"), current_user={"id": "demo-user"})
    assert ks_res["status"] == "kill_switch_updated", "Kill switch toggle failed"
    print("[OK] Router endpoints passed!")

    print("\n--- 7. Testing 24/7 Execution Runner Cycle ---")
    runner = ExecutionRunner("demo-user")
    runner.reload_active_links()
    assert len(runner.active_links) > 0, "Execution runner active links reload failed"
    runner.execute_live_cycle()
    print("[OK] Execution Runner live cycle executed successfully!")

    print("\n[SUCCESS] ALL SYSTEM VERIFICATION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
