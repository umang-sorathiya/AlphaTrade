"""
Thin wrapper around Redis command queue.
Decouples API triggers from live execution engine worker.
Supports graceful fallback mode when Redis server or redis-py is offline.
"""
import json

try:
    import redis
    _redis_conn = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
    _redis_conn.ping()
    _HAS_REDIS = True
except Exception:
    _redis_conn = None
    _HAS_REDIS = False

COMMAND_CHANNEL = "engine:commands"

def send_command(command_type: str, payload: dict):
    """
    command_type: 'enable_live', 'disable_live', 'kill_switch', 'run_backtest'
    payload: dict with parameters
    """
    message = json.dumps({"type": command_type, "payload": payload})
    if _HAS_REDIS and _redis_conn:
        try:
            _redis_conn.publish(COMMAND_CHANNEL, message)
            print(f"[Queue Published]: {command_type}")
            return
        except Exception as e:
            print(f"[Queue Publish Error]: {e}")
    
    print(f"[Queue Local Dispatch]: {command_type} -> {payload}")
