import sys
import os

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
ENGINE_DIR = os.path.join(PARENT_DIR, "execution-engine")

if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from core.strategy_base import Signal
from core.risk_manager import RiskManager, RiskLimits

def test_risk_manager():
    limits = RiskLimits(max_position_size=2.0, max_daily_loss=150.0, kill_switch_active=False)
    rm = RiskManager(limits)

    ok, reason = rm.approve_order(Signal.BUY, current_position_size=0, proposed_size=1.0, daily_pnl_so_far=0)
    assert ok, f"Expected order approval, got: {reason}"

    ok, reason = rm.approve_order(Signal.BUY, current_position_size=1.5, proposed_size=1.0, daily_pnl_so_far=0)
    assert not ok and "max position size" in reason, f"Expected size block, got: {reason}"

    ok, reason = rm.approve_order(Signal.BUY, current_position_size=0, proposed_size=0.5, daily_pnl_so_far=-200.0)
    assert not ok and "daily loss limit" in reason, f"Expected loss block, got: {reason}"

    rm.activate_kill_switch()
    ok, reason = rm.approve_order(Signal.BUY, current_position_size=0, proposed_size=0.5, daily_pnl_so_far=0)
    assert not ok and "kill switch" in reason, f"Expected kill switch block, got: {reason}"

if __name__ == "__main__":
    test_risk_manager()
    print("[OK] test_risk_manager.py passed!")
