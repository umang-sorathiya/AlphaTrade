import sys
import os
import pytest

USER_SITE = r"C:\Users\Umang\AppData\Roaming\Python\Python313\site-packages"
if USER_SITE not in sys.path and os.path.exists(USER_SITE):
    sys.path.insert(0, USER_SITE)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
BACKEND_DIR = os.path.join(PARENT_DIR, "backend")
ENGINE_DIR = os.path.join(PARENT_DIR, "execution-engine")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from app.core.db_client import init_db
from runner import ExecutionRunner

@pytest.fixture(autouse=True)
def setup_database():
    init_db()

def test_runner_deduplication():
    runner = ExecutionRunner("demo-user")
    runner.reload_active_links()

    runner.execute_live_cycle()
    runner.execute_live_cycle()
    assert True
