"""
Common interface all 3 strategy types implement.
This is what makes backtesting and live trading share the exact same code path
(spec section 4) — the backtester and the live runner both call `on_bar()` / `generate_signal()`.
"""
from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
from typing import Any


class Signal(Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    CLOSE = "close"


@dataclass
class Bar:
    timestamp: float
    open: float
    high: float
    low: float
    close: float
    volume: float

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


class Strategy(ABC):
    def __init__(self, config: dict[str, Any]):
        self.config = config

    @abstractmethod
    def on_bar(self, market_data: list[Bar]) -> Signal:
        """
        Called once per bar with the rolling window of market data
        (most recent bar last). Must return a Signal.
        """
        raise NotImplementedError

    def generate_signal(self, market_data: list[Bar]) -> Signal:
        """Continuously called by execution engine to generate trading signals."""
        return self.on_bar(market_data)
