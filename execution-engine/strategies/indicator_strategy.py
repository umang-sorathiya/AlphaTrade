"""
Indicator-based strategy (Strategy Type 1)
Supports: RSI, Moving Average Crossover (SMA/EMA), MACD, and Bollinger Bands.
Stores rules as JSON/config. Shares exact code path with backtest and live execution.
"""
import pandas as pd
from core.strategy_base import Strategy, Signal, Bar

try:
    import pandas_ta as ta
    _HAS_PANDAS_TA = True
except ImportError:
    _HAS_PANDAS_TA = False

class IndicatorStrategy(Strategy):
    def on_bar(self, market_data: list[Bar]) -> Signal:
        indicator = self.config.get("indicator", "rsi").lower()
        period = self.config.get("period", 14)

        if len(market_data) < period + 10:
            return Signal.HOLD

        df = pd.DataFrame([b.__dict__ for b in market_data])

        # 1. RSI Strategy
        if indicator == "rsi":
            buy_below = self.config.get("buy_below", 30)
            sell_above = self.config.get("sell_above", 70)
            
            if _HAS_PANDAS_TA:
                df["rsi"] = ta.rsi(df["close"], length=period)
            else:
                # Fallback RSI calculation using pure pandas
                delta = df["close"].diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
                rs = gain / (loss.replace(0, 1e-9))
                df["rsi"] = 100 - (100 / (1 + rs))

            latest_rsi = df["rsi"].iloc[-1]
            if pd.isna(latest_rsi):
                return Signal.HOLD

            if latest_rsi < buy_below:
                return Signal.BUY
            elif latest_rsi > sell_above:
                return Signal.SELL
            return Signal.HOLD

        # 2. Moving Average Crossover (Fast vs Slow)
        elif indicator in ("ma_cross", "sma_cross", "ema_cross"):
            fast_p = self.config.get("fast_period", 10)
            slow_p = self.config.get("slow_period", 50)
            ma_type = self.config.get("ma_type", "sma").lower()

            if ma_type == "ema":
                df["fast"] = df["close"].ewm(span=fast_p, adjust=False).mean()
                df["slow"] = df["close"].ewm(span=slow_p, adjust=False).mean()
            else:
                df["fast"] = df["close"].rolling(window=fast_p).mean()
                df["slow"] = df["close"].rolling(window=slow_p).mean()

            if pd.isna(df["fast"].iloc[-1]) or pd.isna(df["slow"].iloc[-1]):
                return Signal.HOLD

            # Bullish crossover
            if df["fast"].iloc[-2] <= df["slow"].iloc[-2] and df["fast"].iloc[-1] > df["slow"].iloc[-1]:
                return Signal.BUY
            # Bearish crossover
            elif df["fast"].iloc[-2] >= df["slow"].iloc[-2] and df["fast"].iloc[-1] < df["slow"].iloc[-1]:
                return Signal.SELL
            return Signal.HOLD

        # 3. MACD Strategy
        elif indicator == "macd":
            fast_p = self.config.get("fast_period", 12)
            slow_p = self.config.get("slow_period", 26)
            signal_p = self.config.get("signal_period", 9)

            ema_fast = df["close"].ewm(span=fast_p, adjust=False).mean()
            ema_slow = df["close"].ewm(span=slow_p, adjust=False).mean()
            macd_line = ema_fast - ema_slow
            signal_line = macd_line.ewm(span=signal_p, adjust=False).mean()

            if macd_line.iloc[-2] <= signal_line.iloc[-2] and macd_line.iloc[-1] > signal_line.iloc[-1]:
                return Signal.BUY
            elif macd_line.iloc[-2] >= signal_line.iloc[-2] and macd_line.iloc[-1] < signal_line.iloc[-1]:
                return Signal.SELL
            return Signal.HOLD

        # 4. Bollinger Bands Strategy
        elif indicator == "bollinger":
            std_dev = self.config.get("std_dev", 2.0)
            ma = df["close"].rolling(window=period).mean()
            std = df["close"].rolling(window=period).std()
            df["lower"] = ma - (std_dev * std)
            df["upper"] = ma + (std_dev * std)

            last_close = df["close"].iloc[-1]
            if last_close < df["lower"].iloc[-1]:
                return Signal.BUY
            elif last_close > df["upper"].iloc[-1]:
                return Signal.SELL
            return Signal.HOLD

        return Signal.HOLD
