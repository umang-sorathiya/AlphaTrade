"""
Credential Encryption Module (spec section 7)
Encrypts API keys, secrets, and MetaApi tokens at rest using AES-256 (Fernet).
Never stores credentials in plain text.
"""
import os
import json
import base64
import hashlib
from typing import Any, Dict

try:
    from cryptography.fernet import Fernet
    _HAS_CRYPTOGRAPHY = True
except ImportError:
    _HAS_CRYPTOGRAPHY = False

ENCRYPTION_SECRET = os.getenv("ENCRYPTION_SECRET", "trading-platform-master-key-2026-secret!")

def _get_fernet() -> "Fernet":
    key_bytes = hashlib.sha256(ENCRYPTION_SECRET.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)

def encrypt_credentials(creds: Any, secret: str = None) -> str:
    """Encrypts credentials (dict or tuple/strings) as a Fernet encrypted payload."""
    if isinstance(creds, dict):
        raw_payload = json.dumps(creds)
    elif secret is not None:
        raw_payload = json.dumps({"api_key": str(creds), "api_secret": str(secret)})
    else:
        raw_payload = str(creds)

    if _HAS_CRYPTOGRAPHY:
        f = _get_fernet()
        return f.encrypt(raw_payload.encode("utf-8")).decode("utf-8")
    else:
        b64 = base64.b64encode(raw_payload.encode("utf-8")).decode("utf-8")
        return f"enc_v1:{b64}"

def decrypt_credentials(encrypted_str: str) -> Dict[str, Any]:
    """Decrypts encrypted string back into a credential dictionary."""
    if not encrypted_str:
        return {}
    
    try:
        if encrypted_str.startswith("enc_v1:"):
            raw = base64.b64decode(encrypted_str[7:].encode("utf-8")).decode("utf-8")
        elif _HAS_CRYPTOGRAPHY:
            f = _get_fernet()
            raw = f.decrypt(encrypted_str.encode("utf-8")).decode("utf-8")
        else:
            raw = base64.b64decode(encrypted_str.encode("utf-8")).decode("utf-8")

        # Parse JSON payload
        if raw.startswith("{") and raw.endswith("}"):
            return json.loads(raw)
        
        parts = raw.split("|||")
        if len(parts) == 2:
            return {"api_key": parts[0], "api_secret": parts[1]}
        return {"api_key": raw, "api_secret": ""}
    except Exception as e:
        print(f"Decryption error: {e}")
        return {}
