"""
Risk manager — checked BEFORE every single order, never just at the UI level (spec section 8).
Fail closed: if anything is ambiguous or the connection/state is uncertain, block the trade.
"""
from dataclasses import dataclass
from core.strategy_base import Signal


@dataclass
class RiskLimits:
    max_position_size: float
    max_daily_loss: float
    kill_switch_active: bool = False


class RiskManager:
    def __init__(self, limits: RiskLimits):
        self.limits = limits

    def approve_order(self, signal: Signal, current_position_size: float,
                       proposed_size: float, daily_pnl_so_far: float) -> tuple[bool, str]:
        if self.limits.kill_switch_active:
            return False, "kill switch active"

        if signal in (Signal.HOLD,):
            return False, "no action signal"

        if abs(current_position_size + proposed_size) > self.limits.max_position_size:
            return False, "exceeds max position size"

        if daily_pnl_so_far <= -abs(self.limits.max_daily_loss):
            return False, "daily loss limit reached"

        return True, "approved"

    def activate_kill_switch(self):
        self.limits.kill_switch_active = True

    def deactivate_kill_switch(self):
        self.limits.kill_switch_active = False
