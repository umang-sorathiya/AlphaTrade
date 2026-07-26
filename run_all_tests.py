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

from tests.test_auth import test_password_hashing, test_jwt_tokens
from tests.test_strategies import test_indicator_strategy, test_custom_script_strategy, test_ml_strategy
from tests.test_risk_manager import test_risk_manager
from tests.test_execution_runner import test_runner_deduplication
from tests.test_api_endpoints import test_health, test_auth_and_protected_routes
from app.core.db_client import init_db

if __name__ == "__main__":
    print("--- Running Direct Unit & API Test Suite ---")
    init_db()

    test_password_hashing()
    test_jwt_tokens()
    print("[PASS] test_auth: Password hashing and JWT token creation/decoding")

    test_indicator_strategy()
    test_custom_script_strategy()
    test_ml_strategy()
    print("[PASS] test_strategies: Indicator, Custom Script, and ML strategies")

    test_risk_manager()
    print("[PASS] test_risk_manager: Max lot size, daily drawdown limit, kill switch")

    test_runner_deduplication()
    print("[PASS] test_execution_runner: Bar-close signal guard and position state deduplication")

    test_health()
    test_auth_and_protected_routes()
    print("[PASS] test_api_endpoints: Auth endpoints, Account CRUD, Strategy CRUD, Live Toggles, Trade Summary, Risk Controls")

    print("\n[SUCCESS] 100% OF ALL UNIT & API ENDPOINT TESTS PASSED!")
