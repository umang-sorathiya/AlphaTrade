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

from app.core.auth import hash_password, verify_password, create_access_token, decode_access_token
from app.core.db_client import init_db

@pytest.fixture(autouse=True)
def setup_database():
    init_db()

def test_password_hashing():
    raw_pw = "TraderPassword2026!"
    hashed = hash_password(raw_pw)
    assert hashed != raw_pw
    assert verify_password(raw_pw, hashed)
    assert not verify_password("WrongPassword", hashed)

def test_jwt_tokens():
    payload = {"sub": "usr_test_123", "email": "test@alphatrade.io"}
    token = create_access_token(payload)
    assert isinstance(token, str) and len(token) > 20

    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "usr_test_123"
    assert decoded["email"] == "test@alphatrade.io"
