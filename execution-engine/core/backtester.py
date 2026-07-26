"""
Event-driven backtester — walks bar-by-bar like live trading (not vectorized),
to avoid look-ahead bias and to guarantee backtest/live share the same code path
(spec section 5).
"""
from dataclasses import dataclass, field
from core.strategy_base import Strategy, Signal, Bar


@dataclass
class BacktestResult:
    equity_curve: list[float] = field(default_factory=list)
    trades: list[dict] = field(default_factory=list)
    win_rate: float = 0.0
    max_drawdown: float = 0.0

    @property
    def sharpe_ratio(self) -> float:
        if len(self.equity_curve) < 2:
            return 0.0
        returns = [
            (self.equity_curve[i] - self.equity_curve[i - 1]) / self.equity_curve[i - 1]
            for i in range(1, len(self.equity_curve))
            if self.equity_curve[i - 1] != 0
        ]
        if not returns:
            return 0.0
        mean = sum(returns) / len(returns)
        variance = sum((r - mean) ** 2 for r in returns) / len(returns)
        std = variance ** 0.5
        return (mean / std) * (252 ** 0.5) if std > 0 else 0.0


def run_backtest(strategy: Strategy, bars: list[Bar], starting_equity: float = 10_000) -> BacktestResult:
    result = BacktestResult()
    equity = starting_equity
    position = 0.0
    entry_price = None
    wins, total_trades = 0, 0
    peak_equity = equity

    for i in range(len(bars)):
        window = bars[: i + 1]
        signal = strategy.on_bar(window)
        price = bars[i].close

        if signal == Signal.BUY and position == 0:
            position = 1.0
            entry_price = price
        elif signal in (Signal.SELL, Signal.CLOSE) and position != 0:
            pnl = (price - entry_price) * position
            equity += pnl
            total_trades += 1
            if pnl > 0:
                wins += 1
            result.trades.append({"entry": entry_price, "exit": price, "pnl": pnl})
            position = 0.0
            entry_price = None

        result.equity_curve.append(equity)
        peak_equity = max(peak_equity, equity)
        drawdown = (peak_equity - equity) / peak_equity if peak_equity > 0 else 0
        result.max_drawdown = max(result.max_drawdown, drawdown)

    result.win_rate = wins / total_trades if total_trades > 0 else 0.0
    return result
