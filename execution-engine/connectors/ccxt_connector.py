"""
Crypto broker connector via ccxt — unified API across Binance and other exchanges.
Phase 1 MVP integration (spec section 6, roadmap step 1).
Includes fallback simulation when ccxt library is not installed locally.
"""
import time
from typing import Dict, Any, List

try:
    import ccxt
    _HAS_CCXT = True
except ImportError:
    _HAS_CCXT = False

class CCXTConnector:
    def __init__(self, exchange_id: str, api_key: str, api_secret: str):
        self.exchange_id = exchange_id
        self.is_mock = not _HAS_CCXT or not api_key or api_key == "demo"
        if _HAS_CCXT and not self.is_mock:
            exchange_class = getattr(ccxt, exchange_id)
            self.exchange = exchange_class({
                "apiKey": api_key,
                "secret": api_secret,
                "enableRateLimit": True,
            })
        else:
            self.exchange = None

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 200) -> List[List]:
        if self.is_mock:
            now = int(time.time())
            interval = 3600 if timeframe == "1h" else 60
            candles = []
            price = 65200.00
            import random
            random.seed(42)
            for i in range(limit):
                ts = (now - ((limit - i) * interval)) * 1000
                delta = (random.random() - 0.49) * 150.0
                open_p = price
                close_p = price + delta
                high_p = max(open_p, close_p) + random.random() * 80.0
                low_p = min(open_p, close_p) - random.random() * 80.0
                vol = random.random() * 20.0 + 5.0
                candles.append([ts, round(open_p, 2), round(high_p, 2), round(low_p, 2), round(close_p, 2), round(vol, 2)])
                price = close_p
            return candles

        return self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)

    def place_order(self, symbol: str, side: str, quantity: float) -> Dict[str, Any]:
        if self.is_mock:
            return {
                "id": f"crypto_mock_{int(time.time()*1000)}",
                "symbol": symbol,
                "side": side,
                "amount": quantity,
                "status": "closed",
                "price": 65350.0
            }

        return self.exchange.create_market_order(symbol, side, quantity)

    def fetch_balance(self) -> Dict[str, Any]:
        if self.is_mock:
            return {"free": {"USDT": 10000.0, "BTC": 0.5}, "total": {"USDT": 10000.0, "BTC": 0.5}}

        return self.exchange.fetch_balance()
