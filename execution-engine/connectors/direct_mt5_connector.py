"""
Direct Native MetaTrader 5 (MT5) Broker Connector using official MetaTrader5 Python package.
No third-party paid API dependencies.
Keeps connection alive, fetches live account metrics, open positions, pending orders, and closed deal history continuously.
"""
import os
import sys
import time
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

try:
    import MetaTrader5 as mt5
    _HAS_MT5_LIB = True
except ImportError:
    _HAS_MT5_LIB = False

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

try:
    from app.core.config import settings
    _ENV_MOCK = settings.USE_MOCK_BROKER
except Exception:
    _ENV_MOCK = os.getenv("USE_MOCK_BROKER", "false").lower() == "true"

TIMEFRAME_MAP = {}
if _HAS_MT5_LIB:
    TIMEFRAME_MAP = {
        "1m": mt5.TIMEFRAME_M1,
        "5m": mt5.TIMEFRAME_M5,
        "15m": mt5.TIMEFRAME_M15,
        "30m": mt5.TIMEFRAME_M30,
        "1h": mt5.TIMEFRAME_H1,
        "4h": mt5.TIMEFRAME_H4,
        "1d": mt5.TIMEFRAME_D1,
        "M1": mt5.TIMEFRAME_M1,
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1,
        "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
    }

import threading

class DirectMT5Connector:
    _connection_lock = threading.Lock()

    def __init__(self, login: Optional[Any] = None, password: Optional[str] = None, server: Optional[str] = None, use_mock: bool = False, magic: int = 202601):
        self.login = int(login) if login and str(login).isdigit() else None
        self.password = str(password) if password else ""
        self.server = str(server) if server else "MetaQuotes-Demo"
        self.is_connected = False
        self.magic = int(magic)
        
        # Enable mock simulation mode if explicitly requested, environment mock enabled, or test/demo credentials passed
        self.is_mock = (
            use_mock 
            or _ENV_MOCK 
            or not self.login 
            or not _HAS_MT5_LIB 
            or str(login).lower() in ("demo", "mock", "test", "50123984", "123456", "999999")
            or "test" in str(login).lower()
            or "demo" in str(login).lower()
        )

    def ensure_connected(self) -> bool:
        """Ensures local MT5 terminal is initialized and logged into the specified account."""
        if self.is_mock or not _HAS_MT5_LIB:
            return True

        with DirectMT5Connector._connection_lock:
            try:
                if not mt5.initialize():
                    err_code, err_str = mt5.last_error()
                    logging.error(f"[Direct MT5 Error] Terminal initialization failed: [{err_code}] {err_str}")
                    return False

                if self.login:
                    authorized = mt5.login(login=self.login, password=self.password, server=self.server)
                    if not authorized:
                        err_code, err_str = mt5.last_error()
                        logging.error(f"[Direct MT5 Error] Login failed for account {self.login} on {self.server}: [{err_code}] {err_str}")
                        return False
                
                self.is_connected = True
                return True
            except Exception as e:
                logging.error(f"[Direct MT5 Exception] Connection error for {self.login}: {e}")
                return False

    def resolve_symbol(self, symbol: str) -> str:
        """Resolves broker-specific symbol variations (e.g. XAUUSD vs XAUUSDm vs GOLD)."""
        if self.is_mock or not _HAS_MT5_LIB or not self.ensure_connected():
            return symbol

        info = mt5.symbol_info(symbol)
        if info:
            if not info.select:
                mt5.symbol_select(symbol, True)
            return symbol

        variations = [
            symbol + "m", symbol + ".m", symbol + ".a", symbol + ".r", symbol + "c",
            "GOLD" if "XAU" in symbol else symbol,
            "XAUUSD" if "GOLD" in symbol.upper() else symbol
        ]
        all_symbols = [s.name for s in (mt5.symbols_get() or [])]
        for v in variations:
            if v in all_symbols:
                mt5.symbol_select(v, True)
                logging.info(f"[Symbol Resolver] Mapped standard symbol '{symbol}' -> broker MT5 symbol '{v}'")
                return v

        return symbol

    def get_symbol_properties(self, symbol: str) -> Dict[str, Any]:
        actual_symbol = self.resolve_symbol(symbol)
        
        # Simulation / Mock defaults per asset class (or if lib missing/disconnected)
        sym_upper = actual_symbol.upper()
        if "XAU" in sym_upper or "GOLD" in sym_upper:
            fallback = {"tick_size": 0.01, "tick_value": 1.0, "digits": 2}
        elif "BTC" in sym_upper or "ETH" in sym_upper:
            fallback = {"tick_size": 0.01, "tick_value": 0.01, "digits": 2}
        elif "EUR" in sym_upper or "GBP" in sym_upper or "USD" in sym_upper or "JPY" in sym_upper or "/" in sym_upper:
            fallback = {"tick_size": 0.00001, "tick_value": 1.0, "digits": 5}
        else:
            fallback = {"tick_size": 0.1, "tick_value": 0.1, "digits": 1}

        if self.is_mock or not _HAS_MT5_LIB:
            return fallback

        if not self.ensure_connected():
            return fallback

        info = mt5.symbol_info(actual_symbol)
        if not info:
            return fallback

        return {
            "tick_size": float(info.trade_tick_size) if info.trade_tick_size else fallback["tick_size"],
            "tick_value": float(info.trade_tick_value) if info.trade_tick_value else fallback["tick_value"],
            "digits": int(info.digits) if info.digits is not None else fallback["digits"]
        }

    def validate_connection(self) -> Dict[str, Any]:
        """Validates direct connection to MT5 terminal / broker server."""
        if self.is_mock:
            return {
                "status": "connected",
                "mode": "simulation",
                "server": self.server or "MetaQuotes-Demo",
                "broker": "MetaTrader 5 Native (Direct Terminal Simulation)",
                "login": self.login or 12345678,
                "equity": 50000.0,
                "currency": "USD"
            }

        if not self.ensure_connected():
            err_code, err_str = mt5.last_error() if _HAS_MT5_LIB else (-1, "MT5 Library Missing")
            return {
                "status": "failed",
                "error": f"MT5 Direct Connection Failed: [{err_code}] {err_str}",
                "mode": "error"
            }

        acc_info = mt5.account_info()
        if not acc_info:
            return {"status": "failed", "error": "Could not read MT5 account_info()", "mode": "error"}

        info_dict = acc_info._asdict()
        return {
            "status": "connected",
            "mode": "live",
            "server": info_dict.get("server", self.server),
            "broker": info_dict.get("company", "MetaTrader 5 Broker"),
            "login": info_dict.get("login", self.login),
            "equity": float(info_dict.get("equity", 0.0)),
            "balance": float(info_dict.get("balance", 0.0)),
            "margin": float(info_dict.get("margin", 0.0)),
            "free_margin": float(info_dict.get("margin_free", 0.0)),
            "currency": info_dict.get("currency", "USD")
        }

    def get_account_info(self) -> Dict[str, Any]:
        """Returns live account metrics: Balance, Equity, Margin, Free Margin, Margin Level, Floating P/L."""
        if self.is_mock or not _HAS_MT5_LIB:
            return {
                "balance": 50000.0,
                "equity": 50000.0,
                "margin": 0.0,
                "free_margin": 50000.0,
                "margin_level": 0.0,
                "floating_pnl": 0.0,
                "currency": "USD",
                "is_live": False
            }

        if not self.ensure_connected():
            return {
                "balance": 0.0, "equity": 0.0, "margin": 0.0, "free_margin": 0.0,
                "margin_level": 0.0, "floating_pnl": 0.0, "currency": "USD", "is_live": False
            }

        info = mt5.account_info()
        if not info:
            return {
                "balance": 0.0, "equity": 0.0, "margin": 0.0, "free_margin": 0.0,
                "margin_level": 0.0, "floating_pnl": 0.0, "currency": "USD", "is_live": False
            }

        margin_lvl = float(info.margin_level) if info.margin > 0 else 0.0
        return {
            "balance": float(info.balance),
            "equity": float(info.equity),
            "margin": float(info.margin),
            "free_margin": float(info.margin_free),
            "margin_level": margin_lvl,
            "floating_pnl": float(info.profit),
            "currency": str(info.currency),
            "leverage": int(info.leverage),
            "is_live": True
        }

    def get_open_positions(self) -> List[Dict[str, Any]]:
        """Returns every open position from MT5 (opened from desktop, mobile, or external apps)."""
        if self.is_mock or not _HAS_MT5_LIB:
            return []

        if not self.ensure_connected():
            return []

        positions = mt5.positions_get()
        if positions is None:
            err_code, err_str = mt5.last_error()
            logging.warning(f"[Direct MT5 Warning] positions_get() returned None: [{err_code}] {err_str}")
            return []

        output = []
        for p in positions:
            side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            ts_iso = datetime.fromtimestamp(p.time).isoformat() if p.time else datetime.utcnow().isoformat()
            output.append({
                "ticket": str(p.ticket),
                "symbol": str(p.symbol),
                "side": side,
                "volume": float(p.volume),
                "entry_price": float(p.price_open),
                "current_price": float(p.price_current),
                "sl": float(p.sl),
                "tp": float(p.tp),
                "pnl": float(p.profit),
                "open_time": ts_iso,
                "magic": int(p.magic),
                "comment": str(p.comment)
            })
        return output

    def get_history_deals(self, from_timestamp: Optional[float] = None) -> List[Dict[str, Any]]:
        """Reads closed trade deals from MT5 history."""
        if self.is_mock or not _HAS_MT5_LIB:
            return []

        if not self.ensure_connected():
            return []

        from_date = datetime.fromtimestamp(from_timestamp) if from_timestamp else datetime(2020, 1, 1)
        to_date = datetime.utcnow()

        deals = mt5.history_deals_get(from_date, to_date)
        if deals is None:
            return []

        output = []
        for d in deals:
            if d.entry == mt5.DEAL_ENTRY_OUT or d.entry == mt5.DEAL_ENTRY_INOUT:
                side = "BUY" if d.type == mt5.DEAL_TYPE_BUY else "SELL"
                ts_iso = datetime.fromtimestamp(d.time).isoformat()
                output.append({
                    "ticket": str(d.ticket),
                    "order_id": str(d.order),
                    "symbol": str(d.symbol),
                    "side": side,
                    "volume": float(d.volume),
                    "price": float(d.price),
                    "pnl": float(d.profit + d.commission + d.swap),
                    "profit": float(d.profit),
                    "commission": float(d.commission),
                    "swap": float(d.swap),
                    "time": ts_iso,
                    "comment": str(d.comment)
                })
        return output

    def fetch_ohlcv(self, symbol: str = "XAUUSD", timeframe: str = "1h", limit: int = 100) -> List[List]:
        actual_symbol = self.resolve_symbol(symbol)
        if self.is_mock or not _HAS_MT5_LIB:
            return self._generate_simulated_candles(actual_symbol, timeframe, limit)

        if not self.ensure_connected():
            return self._generate_simulated_candles(actual_symbol, timeframe, limit)

        # 1. Select the symbol in Market Watch first
        try:
            mt5.symbol_select(actual_symbol, True)
        except Exception as e:
            logging.debug(f"[Direct MT5 Optional Symbol Select Failed] {e}")

        tf = TIMEFRAME_MAP.get(timeframe, mt5.TIMEFRAME_H1)

        # 2. Try to open chart and switch timeframe if possible (Optional, must NEVER block)
        try:
            mt5.chart_open(actual_symbol, tf)
        except Exception as e:
            logging.debug(f"[Direct MT5 Optional Chart Open Failed] {e}")

        rates = mt5.copy_rates_from_pos(actual_symbol, tf, 0, limit)

        if rates is None or len(rates) == 0:
            return self._generate_simulated_candles(actual_symbol, timeframe, limit)

        output = []
        for r in rates:
            ts = int(r["time"]) * 1000
            output.append([ts, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r["tick_volume"])])
        return output

    def place_order(self, symbol: str, side: str, quantity: float, position: Optional[int] = None, sl: Optional[float] = None, tp: Optional[float] = None) -> Dict[str, Any]:
        """Places a direct market deal on MT5 with detailed request and response logging."""
        actual_symbol = self.resolve_symbol(symbol)
        side_upper = side.upper()
        logging.info(f"[Calling place_order()] Preparing {side_upper} order for {quantity} {actual_symbol} (Position: {position}, SL: {sl}, TP: {tp})...")

        if self.is_mock or not _HAS_MT5_LIB:
            sim_ticket = f"direct_mt5_sim_{int(time.time()*1000)}"
            logging.info(f"[MT5 order_send Request] [SIMULATION] action=DEAL, symbol={actual_symbol}, volume={quantity}, type={side_upper}, position={position}, sl={sl}, tp={tp}")
            logging.info(f"[MT5 order_send Response] [SIMULATION] Retcode: 10009 (TRADE_RETCODE_DONE), Order Ticket: #{sim_ticket}, Fill Price: $2420.50")
            return {
                "orderId": sim_ticket,
                "symbol": actual_symbol,
                "type": side_upper,
                "volume": quantity,
                "status": "FILLED",
                "price": 2420.50
            }

        if not self.ensure_connected():
            logging.error(f"[Direct MT5 Error] Cannot execute order because MT5 is not connected.")
            raise RuntimeError(f"MT5 is not connected. Login: {self.login}, Server: {self.server}")

        order_type = mt5.ORDER_TYPE_BUY if side.lower() == "buy" else mt5.ORDER_TYPE_SELL
        symbol_info = mt5.symbol_info_tick(actual_symbol)
        price = symbol_info.ask if (symbol_info and side.lower() == "buy") else (symbol_info.bid if symbol_info else 2420.50)

        # Dynamically determine the correct type_filling mode from symbol info
        sym_prop = mt5.symbol_info(actual_symbol)
        filling_mode = mt5.ORDER_FILLING_FOK
        if sym_prop:
            if sym_prop.filling_mode == 2:
                filling_mode = mt5.ORDER_FILLING_IOC
            elif sym_prop.filling_mode == 1 or sym_prop.filling_mode == 3:
                filling_mode = mt5.ORDER_FILLING_FOK
            else:
                filling_mode = mt5.ORDER_FILLING_FOK

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": actual_symbol,
            "volume": float(quantity),
            "type": order_type,
            "price": price,
            "deviation": 20,
            "magic": self.magic,
            "comment": "AlphaTrade",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling_mode,
        }
        if position is not None:
            request["position"] = int(position)
        if sl and sl > 0:
            request["sl"] = float(sl)
        if tp and tp > 0:
            request["tp"] = float(tp)

        logging.info(f"[MT5 order_send Request] {request}")
        result = mt5.order_send(request)

        if result is None:
            # Diagnose MT5 issues as requested by the user
            err_code, err_str = mt5.last_error()
            logging.error(f"[MT5 DIAGNOSTIC] mt5.order_send() returned None!")
            logging.error(f"[MT5 DIAGNOSTIC] 1. mt5.last_error(): [{err_code}] {err_str}")
            
            s_info = mt5.symbol_info(actual_symbol)
            logging.error(f"[MT5 DIAGNOSTIC] 2. mt5.symbol_info('{actual_symbol}'): {s_info._asdict() if s_info else None}")
            
            s_tick = mt5.symbol_info_tick(actual_symbol)
            logging.error(f"[MT5 DIAGNOSTIC] 3. mt5.symbol_info_tick('{actual_symbol}'): {s_tick._asdict() if s_tick else None}")
            
            acc = mt5.account_info()
            logging.error(f"[MT5 DIAGNOSTIC] 4. mt5.account_info(): {acc._asdict() if acc else None}")
            
            term = mt5.terminal_info()
            logging.error(f"[MT5 DIAGNOSTIC] 5. mt5.terminal_info(): {term._asdict() if term else None}")

            # Verify variables
            init_ok = mt5.initialize()
            login_ok = mt5.login(login=self.login, password=self.password, server=self.server) if self.login else False
            sym_sel = mt5.symbol_select(actual_symbol, True)
            
            logging.error(f"[MT5 DIAGNOSTIC] VERIFICATIONS:")
            logging.error(f"  - mt5.initialize() returns: {init_ok}")
            logging.error(f"  - mt5.login() returns: {login_ok}")
            logging.error(f"  - mt5.symbol_select('{actual_symbol}', True) returns: {sym_sel}")
            
            if s_info:
                logging.error(f"  - Symbol exists in Market Watch: {s_info.select}")
                logging.error(f"  - symbol.trade_mode: {s_info.trade_mode}")
                logging.error(f"  - symbol.visible: {s_info.visible}")
                logging.error(f"  - symbol.trade_execution: {s_info.trade_exemode}")
                logging.error(f"  - symbol.filling_mode: {s_info.filling_mode}")
            else:
                logging.error(f"  - Symbol '{actual_symbol}' NOT found or not selected!")
                
            if acc:
                logging.error(f"  - Account trade permission (trade_allowed): {acc.trade_allowed}")
            if term:
                logging.error(f"  - AutoTrading enabled: {term.trade_allowed}")
                logging.error(f"  - Terminal trading enabled (tradeapi_disabled): {not term.tradeapi_disabled}")
                
            raise RuntimeError(f"mt5.order_send() returned None. MT5 Error: [{err_code}] {err_str}")

        if result.retcode == mt5.TRADE_RETCODE_DONE:
            pos_id = str(result.position) if (hasattr(result, "position") and result.position) else str(result.order)
            logging.info(f"[MT5 order_send Response] Success! Retcode: {result.retcode}, Order Ticket: #{result.order}, Position Ticket: #{pos_id}, Fill Price: ${result.price:.2f}, Comment: {result.comment}")
            return {
                "orderId": str(result.order),
                "positionId": pos_id,
                "symbol": actual_symbol,
                "type": side_upper,
                "volume": float(quantity),
                "status": "FILLED",
                "price": float(result.price)
            }
        else:
            logging.error(f"[MT5 order_send Response] Error! Retcode: {result.retcode}, Comment: {result.comment}")
            raise RuntimeError(f"MT5 order placement failed. Retcode: {result.retcode}, Comment: {result.comment}")

    def fetch_balance(self) -> Dict[str, float]:
        info = self.get_account_info()
        return {
            "free": info.get("free_margin", 50000.0),
            "total": info.get("equity", 50000.0),
            "used": info.get("margin", 0.0)
        }

    def _generate_simulated_candles(self, symbol: str, timeframe: str, limit: int) -> List[List]:
        now = int(time.time())
        interval = 3600 if timeframe == "1h" else 60
        candles = []
        price = 2415.50 if "XAU" in symbol or "GOLD" in symbol.upper() else 65000.0
        import random
        random.seed(42)

        for i in range(limit):
            ts = (now - ((limit - i) * interval)) * 1000
            delta = (random.random() - 0.49) * (price * 0.002)
            open_p = price
            close_p = price + delta
            high_p = max(open_p, close_p) + random.random() * (price * 0.001)
            low_p = min(open_p, close_p) - random.random() * (price * 0.001)
            vol = random.random() * 50.0 + 10.0
            candles.append([ts, round(open_p, 2), round(high_p, 2), round(low_p, 2), round(close_p, 2), round(vol, 2)])
            price = close_p
        return candles
