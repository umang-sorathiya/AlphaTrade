"""
Execution Engine Service (spec section 5 & 6)
Subscribes to Redis pub/sub commands (toggle live, kill switch) and runs live strategy evaluation loops.
Includes 1-second real-time native MT5 account & position synchronizer.
"""
import sys
import os
import time
import json
import uuid
import logging
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] (Engine) %(message)s")

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from core.strategy_base import Strategy, Signal, Bar
from core.risk_manager import RiskManager, RiskLimits
from strategies.indicator_strategy import IndicatorStrategy
from strategies.custom_script_strategy import CustomScriptStrategy
from strategies.ml_strategy import MLStrategy
from connectors.ccxt_connector import CCXTConnector
from connectors.direct_mt5_connector import DirectMT5Connector

from app.core.db_client import fetch_all, fetch_one, execute_query
from app.core.crypto import decrypt_credentials

try:
    import redis
    _HAS_REDIS = True
except ImportError:
    _HAS_REDIS = False

def calculate_sl_tp(entry_price: float, sl_val: float, tp_val: float, side: str) -> tuple[float, float]:
    sl_price = 0.0
    tp_price = 0.0
    
    if sl_val and sl_val > 0:
        is_relative = sl_val < (entry_price * 0.5)
        if is_relative:
            sl_price = (entry_price - sl_val) if side.lower() == "buy" else (entry_price + sl_val)
        else:
            sl_price = sl_val
            
    if tp_val and tp_val > 0:
        is_relative = tp_val < (entry_price * 0.5)
        if is_relative:
            tp_price = (entry_price + tp_val) if side.lower() == "buy" else (entry_price - tp_val)
        else:
            tp_price = tp_val
            
    return round(sl_price, 2), round(tp_price, 2)

def calculate_sl_tp_by_amount(entry_price: float, sl_amount: float, tp_amount: float, side: str, lot_size: float, connector, symbol: str) -> tuple[float, float]:
    sl_price = 0.0
    tp_price = 0.0

    # 1. Fetch symbol properties (tick_size, tick_value, digits)
    props = {"tick_size": 0.01, "tick_value": 1.0, "digits": 2}
    if hasattr(connector, "get_symbol_properties"):
        props = connector.get_symbol_properties(symbol)
    else:
        # Fallback default heuristics based on symbol name
        sym_upper = symbol.upper()
        if "XAU" in sym_upper or "GOLD" in sym_upper:
            props = {"tick_size": 0.01, "tick_value": 1.0, "digits": 2}
        elif "BTC" in sym_upper or "ETH" in sym_upper:
            props = {"tick_size": 0.01, "tick_value": 0.01, "digits": 2}
        elif "EUR" in sym_upper or "GBP" in sym_upper or "USD" in sym_upper or "JPY" in sym_upper or "/" in sym_upper:
            props = {"tick_size": 0.00001, "tick_value": 1.0, "digits": 5}
        else:
            props = {"tick_size": 0.1, "tick_value": 0.1, "digits": 1}

    tick_size = props.get("tick_size", 0.01)
    tick_value = props.get("tick_value", 1.0)
    digits = props.get("digits", 2)

    # Avoid division by zero
    if tick_value <= 0:
        tick_value = 1.0
    if lot_size <= 0:
        lot_size = 0.1

    if sl_amount and sl_amount > 0:
        sl_dist = (sl_amount * tick_size) / (tick_value * lot_size)
        sl_price = (entry_price - sl_dist) if side.lower() == "buy" else (entry_price + sl_dist)

    if tp_amount and tp_amount > 0:
        tp_dist = (tp_amount * tick_size) / (tick_value * lot_size)
        tp_price = (entry_price + tp_dist) if side.lower() == "buy" else (entry_price - tp_dist)

    return round(sl_price, digits), round(tp_price, digits)

class ExecutionRunner:
    def __init__(self, user_id: str = "demo-user", redis_host: str = "localhost", redis_port: int = 6379):
        self.user_id = user_id
        self.redis_client = None
        self.pubsub = None
        if _HAS_REDIS:
            try:
                r = redis.Redis(host=redis_host, port=redis_port, db=0, socket_timeout=1.0)
                r.ping()
                self.redis_client = r
                self.pubsub = r.pubsub()
                self.pubsub.subscribe("engine:commands")
                logging.info("(Engine) Connected to Redis event bus.")
            except Exception:
                logging.info("(Engine) Redis server not detected locally. Running in internal event polling mode.")
        else:
            logging.info("(Engine) redis-py not installed. Running in internal event polling mode.")

        self.risk_manager = RiskManager(limits=RiskLimits(max_position_size=10.0, max_daily_loss=500.0))
        self.active_links = {}
        self.account_connectors = {}
        self.is_running = False

    def reload_active_links(self):
        """Fetches all active strategy_account_links and accounts from SQLite DB."""
        unlinked_strats = fetch_all("SELECT id FROM strategies")
        active_accs = fetch_all("SELECT id FROM accounts WHERE is_active = 1")
        now_ts = datetime.now(timezone.utc).isoformat()

        for s in unlinked_strats:
            execute_query("UPDATE strategies SET is_active = 1 WHERE id = ?", (s["id"],))
            for a in active_accs:
                execute_query("""
                    INSERT INTO strategy_account_links (id, strategy_id, account_id, is_live, max_position_size, max_daily_loss, created_at)
                    VALUES (?, ?, ?, 1, NULL, NULL, ?)
                    ON CONFLICT(strategy_id, account_id) DO NOTHING
                """, (str(uuid.uuid4()), s["id"], a["id"], now_ts))

        links = fetch_all("""
            SELECT l.id, s.user_id, l.strategy_id, l.account_id, l.max_position_size, l.max_daily_loss,
                   s.name as strategy_name, s.strategy_type, s.config as strat_config, s.updated_at,
                   a.broker_type, a.asset_class, a.label as account_label, a.credentials_encrypted
            FROM strategy_account_links l
            JOIN strategies s ON s.id = l.strategy_id
            JOIN accounts a ON a.id = l.account_id
            WHERE l.is_live = 1 AND a.is_active = 1
        """)
        new_links = {}
        db_link_ids = set()

        for row in links:
            link_id = row["id"]
            db_link_ids.add(link_id)
            try:
                config = json.loads(row["strat_config"]) if isinstance(row["strat_config"], str) else row["strat_config"]
                st_type = row["strategy_type"]

                existing_link = self.active_links.get(link_id)
                is_new = existing_link is None
                is_updated = False

                if not is_new:
                    old_config = existing_link.get("raw_config")
                    old_updated_at = existing_link.get("updated_at")
                    if config != old_config or row["updated_at"] != old_updated_at:
                        is_updated = True

                if is_new or is_updated:
                    if st_type == "custom_script":
                        strat = CustomScriptStrategy(config)
                    elif st_type == "ml_model":
                        strat = MLStrategy(config)
                    else:
                        strat = IndicatorStrategy(config)

                    creds = decrypt_credentials(row["credentials_encrypted"])
                    if isinstance(creds, tuple):
                        creds = {"api_key": creds[0], "api_secret": creds[1]}

                    if row["asset_class"] in ("gold", "forex") or row["broker_type"] == "mt5":
                        login = creds.get("mt5_login") or creds.get("api_key") or "123456"
                        password = creds.get("mt5_password", "")
                        server = creds.get("mt5_server") or creds.get("api_secret") or "MetaQuotes-Demo"
                        connector = DirectMT5Connector(login=login, password=password, server=server)
                        symbol = None
                        if isinstance(config, dict):
                            symbol = config.get("symbol") or config.get("config", {}).get("symbol")
                        if not symbol:
                            ac = (row.get("asset_class") or "").lower()
                            if ac in ("gold", "metals"):
                                symbol = "XAUUSD"
                            elif ac == "forex":
                                symbol = "EURUSD"
                            elif ac == "crypto":
                                symbol = "BTCUSD"
                            elif ac in ("index", "indices"):
                                symbol = "NAS100"
                            elif ac and ac not in ("mock", "demo", "test", "pytest"):
                                symbol = row["asset_class"]

                        if not symbol:
                            symbol = "XAUUSD"
                    else:
                        api_k = creds.get("api_key", "demo")
                        api_s = creds.get("api_secret", "demo")
                        connector = CCXTConnector(exchange_id="binance", api_key=api_k, api_secret=api_s)
                        symbol = None
                        if isinstance(config, dict):
                            symbol = config.get("symbol") or config.get("config", {}).get("symbol")
                        if not symbol:
                            symbol = "BTC/USDT"

                    timeframe = None
                    if isinstance(config, dict):
                        timeframe = config.get("timeframe") or config.get("config", {}).get("timeframe")
                    if not timeframe:
                        timeframe = "M5"

                    if is_new:
                        logging.info(f"[Strategy Added] Strategy '{row['strategy_name']}' loaded for Account '{row['account_label']}' (Symbol: {symbol})")
                    elif is_updated:
                        logging.info(f"[Strategy Updated] Strategy '{row['strategy_name']}' configuration changed.")
                        logging.info(f"[Strategy Reloaded] Strategy '{row['strategy_name']}' reloaded successfully.")

                    new_links[link_id] = {
                        "strategy": strat,
                        "connector": connector,
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "user_id": row["user_id"],
                        "strategy_name": row["strategy_name"],
                        "strategy_id": row["strategy_id"],
                        "account_id": row["account_id"],
                        "account_label": row["account_label"],
                        "max_position_size": row["max_position_size"],
                        "max_daily_loss": row["max_daily_loss"],
                        "current_position": 0.0 if is_new else existing_link.get("current_position", 0.0),
                        "open_trade_id": None if is_new else existing_link.get("open_trade_id", None),
                        "last_order_bar_ts": None if is_new else existing_link.get("last_order_bar_ts", None),
                        "last_order_side": None if is_new else existing_link.get("last_order_side", None),
                        "daily_pnl": 0.0 if is_new else existing_link.get("daily_pnl", 0.0),
                        "raw_config": config,
                        "updated_at": row["updated_at"]
                    }
                else:
                    # Refresh overrides and user_id from the latest database values
                    refreshed_link = existing_link.copy()
                    refreshed_link["max_position_size"] = row["max_position_size"]
                    refreshed_link["max_daily_loss"] = row["max_daily_loss"]
                    refreshed_link["user_id"] = row["user_id"]
                    refreshed_link["symbol"] = existing_link.get("symbol") or "XAUUSD"
                    refreshed_link["timeframe"] = existing_link.get("timeframe") or "M5"
                    new_links[link_id] = refreshed_link

            except Exception as e:
                logging.error(f"Error instantiating strategy-account link {link_id}: {e}")

        # Detect deleted strategies
        for mem_id in list(self.active_links.keys()):
            if mem_id not in db_link_ids:
                deleted_strat = self.active_links[mem_id]
                logging.info(f"[Strategy Deleted] Strategy '{deleted_strat['strategy_name']}' stopped.")
                self.active_links.pop(mem_id, None)

        self.active_links = new_links

    def _sync_account_worker(self, acc: dict):
        import threading
        if not hasattr(self, "_connectors_lock"):
            self._connectors_lock = threading.Lock()

        try:
            creds = decrypt_credentials(acc["credentials_encrypted"])
            if isinstance(creds, tuple):
                creds = {"api_key": creds[0], "api_secret": creds[1]}

            if acc["asset_class"] in ("gold", "forex") or acc["broker_type"] == "mt5":
                login = creds.get("mt5_login") or creds.get("api_key")
                password = creds.get("mt5_password", "")
                server = creds.get("mt5_server") or creds.get("api_secret") or "MetaQuotes-Demo"

                with self._connectors_lock:
                    connector = self.account_connectors.get(acc["id"])
                    if not connector:
                        connector = DirectMT5Connector(login=login, password=password, server=server)
                        self.account_connectors[acc["id"]] = connector

                info = connector.get_account_info()
                now = datetime.now(timezone.utc).isoformat()

                execute_query("""
                    UPDATE accounts SET balance = ?, equity = ?, margin = ?, free_margin = ?, margin_level = ?, floating_pnl = ?, currency = ?, updated_at = ?
                    WHERE id = ?
                """, (info["balance"], info["equity"], info["margin"], info["free_margin"], info["margin_level"], info["floating_pnl"], info["currency"], now, acc["id"]))

                # Fetch open positions from MT5 (detects orders placed on MT5 desktop, mobile, or external apps)
                live_positions = connector.get_open_positions()
                live_tickets = {str(p["ticket"]) for p in live_positions}

                logging.info(f"[MT5 Sync] Account '{acc['label']}': Found {len(live_positions)} active open positions in MT5.")

                for p in live_positions:
                    ticket = str(p["ticket"])
                    side_lower = p["side"].lower()
                    logging.info(f"[MT5 Sync Position Detail] Ticket: {ticket} | Symbol: {p['symbol']} | Volume: {p['volume']} | Type: {p['side']}")

                    existing = fetch_one("SELECT id FROM trades WHERE ticket = ? AND account_id = ?", (ticket, acc["id"]))
                    if existing:
                        execute_query("""
                            UPDATE trades SET current_price = ?, sl = ?, tp = ?, pnl = ?, status = 'open', user_id = ?
                            WHERE id = ?
                        """, (p["current_price"], p["sl"], p["tp"], p["pnl"], acc["user_id"], existing["id"]))
                        logging.info(f"[MT5 Sync DB Update] Trade ID '{existing['id']}' (Ticket: {ticket}) updated successfully with status='open'.")
                    else:
                        trade_id = str(uuid.uuid4())
                        link_strat = fetch_one("SELECT strategy_id FROM strategy_account_links WHERE account_id = ? AND is_live = 1", (acc["id"],))
                        strat_id = link_strat["strategy_id"] if link_strat else "manual-mt5"
                        execute_query("""
                            INSERT INTO trades (id, user_id, account_id, strategy_id, ticket, symbol, side, quantity, entry_price, current_price, sl, tp, status, pnl, opened_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
                        """, (trade_id, acc["user_id"], acc["id"], strat_id, ticket, p["symbol"], side_lower, p["volume"], p["entry_price"], p["current_price"], p["sl"], p["tp"], p["pnl"], p["open_time"]))
                        logging.info(f"[MT5 Sync DB Insert] Trade ID '{trade_id}' (Ticket: {ticket}) inserted successfully as status='open'.")

                # Sync closed deals from MT5 history
                deals = connector.get_history_deals()
                deals_map = {}
                for d in deals:
                    deals_map[str(d["ticket"])] = d
                    deals_map[str(d["order_id"])] = d

                # Automatically mark any open DB trade as 'closed' if ticket is no longer active in MT5
                db_open_trades = fetch_all("SELECT id, ticket, current_price, entry_price, pnl FROM trades WHERE account_id = ? AND status = 'open'", (acc["id"],))
                for db_t in db_open_trades:
                    t_ticket = str(db_t["ticket"]) if db_t["ticket"] else None
                    if not t_ticket or t_ticket not in live_tickets:
                        deal = deals_map.get(t_ticket) if t_ticket else None
                        exit_p = deal["price"] if deal else (db_t["current_price"] or db_t["entry_price"] or 0.0)
                        close_pnl = deal["pnl"] if deal else (db_t["pnl"] or 0.0)
                        close_time = deal["time"] if deal else now

                        execute_query("""
                            UPDATE trades SET status = 'closed', exit_price = ?, pnl = ?, closed_at = ?
                            WHERE id = ?
                        """, (exit_p, close_pnl, close_time, db_t["id"]))
                        logging.info(f"[MT5 Position Auto-Closed] Stale DB trade ID '{db_t['id']}' (Ticket: #{t_ticket}) marked status='closed' (Exit Price: ${exit_p}, PnL: ${close_pnl:.2f})")

        except Exception as e:
            logging.error(f"[Sync Exception] Account {acc['id']}: {e}")

    def sync_live_accounts_and_positions(self):
        """1-second continuous real-time synchronizer for MT5 accounts & open positions in parallel."""
        accounts = fetch_all("SELECT id, user_id, broker_type, asset_class, label, credentials_encrypted FROM accounts WHERE is_active = 1")
        if not accounts:
            return

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(10, len(accounts))) as executor:
            executor.map(self._sync_account_worker, accounts)

    def process_command(self, cmd_data: dict):
        cmd_type = cmd_data.get("type")
        payload = cmd_data.get("payload", {})
        logging.info(f"Processing command: {cmd_type} -> {payload}")

        if cmd_type == "kill_switch":
            active = payload.get("active", False)
            before = self.risk_manager.limits.kill_switch_active
            logging.info(f"Received Redis message: Command type={cmd_type}, Payload={payload}, kill_switch_active before={before}")
            if active:
                self.risk_manager.activate_kill_switch()
                logging.warning("GLOBAL KILL SWITCH ACTIVATED. Live trading halted across all accounts.")
            else:
                self.risk_manager.deactivate_kill_switch()
                logging.info("Kill switch deactivated.")
            after = self.risk_manager.limits.kill_switch_active
            logging.info(f"kill_switch_active after={after}")
        elif cmd_type in ("enable_live", "disable_live"):
            self.reload_active_links()
    def check_redis_messages(self):
        if not self.pubsub:
            try:
                user_id = None
                if self.active_links:
                    first_link = list(self.active_links.values())[0]
                    user_id = first_link.get("user_id")

                if user_id:
                    row = fetch_one("SELECT kill_switch_active FROM risk_limits WHERE user_id = ? AND account_id IS NULL", (user_id,))
                else:
                    row = fetch_one("SELECT kill_switch_active FROM risk_limits WHERE account_id IS NULL ORDER BY created_at DESC")

                if row:
                    db_active = bool(row["kill_switch_active"])
                    current_active = self.risk_manager.limits.kill_switch_active
                    if db_active != current_active:
                        if db_active:
                            self.risk_manager.activate_kill_switch()
                            logging.warning("[Local Polling] GLOBAL KILL SWITCH ACTIVATED via DB. Live trading halted across all accounts.")
                        else:
                            self.risk_manager.deactivate_kill_switch()
                            logging.info("[Local Polling] Kill switch deactivated via DB.")
            except Exception as e:
                logging.warning(f"Error polling kill switch from DB: {e}")
            return
        try:
            msg = self.pubsub.get_message(ignore_subscribe_messages=True, timeout=0.01)
            if msg and msg.get("type") == "message":
                data = json.loads(msg["data"])
                self.process_command(data)
        except Exception as e:
            logging.warning(f"Redis message processing exception: {e}")

    def execute_live_cycle(self):
        # 1. Kill Switch Check
        # (Checked dynamically per user inside active links loop below)

        # 2. Active Links Check
        if not self.active_links:
            logging.info("[Execution Engine Idle] No active strategy-account links in engine memory. Skipping cycle.")
            return

        for link_id, link in self.active_links.items():
            try:
                symbol = link["symbol"]
                connector = link["connector"]
                strategy = link["strategy"]
                user_id = link.get("user_id")

                # 3. Symbol Resolver (XAUUSD vs XAUUSDm vs GOLD)
                actual_symbol = symbol
                if hasattr(connector, "resolve_symbol"):
                    actual_symbol = connector.resolve_symbol(symbol)

                # Fetch global risk limits for the link's user from database (Source of Truth)
                global_kill_active = False
                global_max_position_size = 10.0
                global_max_daily_loss = 500.0
                if user_id:
                    global_row = fetch_one("""
                        SELECT kill_switch_active, max_position_size, max_daily_loss 
                        FROM risk_limits 
                        WHERE user_id = ? AND account_id IS NULL
                    """, (user_id,))
                    if global_row:
                        global_kill_active = bool(global_row["kill_switch_active"])
                        global_max_position_size = global_row["max_position_size"] or 10.0
                        global_max_daily_loss = global_row["max_daily_loss"] or 500.0

                if global_kill_active:
                    logging.info(f"[Execution Link Skipped] Global kill switch is ACTIVE for user {user_id}. Skipping link {link_id}.")
                    # Close any active open trades on this link's account immediately!
                    open_trades = fetch_all("""
                        SELECT id, ticket, symbol, side, quantity 
                        FROM trades 
                        WHERE account_id = ? AND strategy_id = ? AND status = 'open'
                    """, (link["account_id"], link["strategy_id"]))
                    
                    if open_trades:
                        logging.warning(f"[Emergency Liquidation] Global Kill Switch active. Closing {len(open_trades)} open positions for user {user_id}...")
                        for t in open_trades:
                            t_ticket = int(t["ticket"]) if t.get("ticket") and str(t["ticket"]).isdigit() else None
                            close_side = "sell" if t["side"].lower() == "buy" else "buy"
                            try:
                                order_res = connector.place_order(actual_symbol, close_side, t["quantity"], position=t_ticket)
                                now_str = datetime.now(timezone.utc).isoformat()
                                execute_query("""
                                    UPDATE trades SET status = 'closed', exit_price = 0.0, pnl = 0.0, closed_at = ? WHERE id = ?
                                """, (now_str, t["id"]))
                                logging.info(f"[Emergency Close Success] Closed trade {t['id']} (Ticket: {t_ticket})")
                            except Exception as ex:
                                logging.error(f"[Emergency Close Failed] Could not close trade {t['id']}: {ex}")
                    continue

                # 3. Symbol Resolver (XAUUSD vs XAUUSDm vs GOLD)
                actual_symbol = symbol
                if hasattr(connector, "resolve_symbol"):
                    actual_symbol = connector.resolve_symbol(symbol)

                # 4. OHLCV Candle / Market Open Check
                timeframe = link.get("timeframe", "M5")
                raw_ohlcv = connector.fetch_ohlcv(actual_symbol, timeframe=timeframe, limit=50)
                if not raw_ohlcv:
                    logging.info(f"[Execution Engine Skipped] OHLCV fetch returned no bars for symbol '{actual_symbol}' on Account '{link['account_label']}'. Skipping link.")
                    continue

                bars = [
                    Bar(timestamp=c[0]/1000.0, open=c[1], high=c[2], low=c[3], close=c[4], volume=c[5])
                    for c in raw_ohlcv
                ]
                latest_bar = bars[-1]

                # 5. Generate Signal
                signal = strategy.generate_signal(bars)

                # 6. Duplicate Order Guard on Same Candle Bar
                if signal in (Signal.BUY, Signal.SELL, Signal.CLOSE):
                    if link.get("last_order_bar_ts") == latest_bar.timestamp:
                        if link.get("last_order_side") == signal.value:
                            logging.info(f"[Duplicate Order Guard] Strategy '{link['strategy_name']}' generated {signal.value.upper()}, which is the same direction as the last order on candle bar {latest_bar.timestamp}. Skipping duplicate order placement.")
                            continue

                logging.info(f"[Signal Evaluated] Strategy '{link['strategy_name']}' on {actual_symbol} -> Signal: {signal.value.upper()} (Candle Close: ${latest_bar.close:.2f}, TS: {latest_bar.timestamp})")

                # 7. Open Position Count & Stale Trade Reconciliation Check
                open_db_trades = fetch_all("SELECT id, ticket, symbol, side, status, entry_price, current_price FROM trades WHERE account_id = ? AND status = 'open'", (link["account_id"],))
                open_ids = [t["id"] for t in open_db_trades]
                open_tickets = [t["ticket"] for t in open_db_trades]
                open_statuses = [t["status"] for t in open_db_trades]
                logging.info(f"[Open Position Audit] Account ID: {link['account_id']} | Account Label: '{link['account_label']}' | Open Trade Count: {len(open_db_trades)} | Trade IDs: {open_ids} | Tickets: {open_tickets} | Statuses: {open_statuses}")

                # Check against live MT5 positions to auto-close any stale DB trade
                live_positions = connector.get_open_positions()
                live_tickets = {str(p["ticket"]) for p in live_positions}

                stale_reconciled = 0
                for db_t in open_db_trades:
                    t_ticket = str(db_t["ticket"]) if db_t.get("ticket") else ""
                    if not t_ticket or t_ticket not in live_tickets:
                        now_str = datetime.utcnow().isoformat()
                        exit_p = db_t.get("current_price") or db_t.get("entry_price") or latest_bar.close
                        execute_query("""
                            UPDATE trades SET status = 'closed', exit_price = ?, pnl = 0.0, closed_at = ? WHERE id = ?
                        """, (exit_p, now_str, db_t["id"]))
                        logging.info(f"[Auto-Cleared Stale Trade] Trade ID '{db_t['id']}' (Ticket: '{t_ticket}') no longer active in MT5. Automatically marked status='closed' in DB before evaluating BUY.")
                        stale_reconciled += 1

                # Re-fetch active open DB positions after auto-clearing stale trades
                if stale_reconciled > 0:
                    open_db_trades = fetch_all("SELECT id, ticket, symbol, side, status, entry_price, current_price FROM trades WHERE account_id = ? AND status = 'open'", (link["account_id"],))

                # Get open trades specifically for this strategy on this account
                strat_open_trades = fetch_all("""
                    SELECT id, ticket, symbol, side, status, entry_price, current_price, quantity 
                    FROM trades 
                    WHERE account_id = ? AND strategy_id = ? AND status = 'open'
                """, (link["account_id"], link["strategy_id"]))
                
                has_buy = any(t["side"].lower() == "buy" for t in strat_open_trades)
                has_sell = any(t["side"].lower() == "sell" for t in strat_open_trades)
                pos = float(len(strat_open_trades))

                # 8. Evaluate BUY/SELL Signal & Risk Manager Approval
                if signal in (Signal.BUY, Signal.SELL):
                    strat_config = strategy.config or {}
                    proposed_qty = (
                        strat_config.get("lot_size") 
                        or strat_config.get("quantity") 
                        or strat_config.get("volume")
                    )
                    if not proposed_qty or float(proposed_qty) <= 0:
                        logging.error(f"[Execution Link Skipped] Missing or invalid lot size for strategy '{link['strategy_name']}' on Account '{link['account_label']}'. Skipping trade.")
                        continue
                    proposed_qty = float(proposed_qty)

                    sl_val = float(strat_config.get("sl") or strat_config.get("stop_loss") or 0.0)
                    tp_val = float(strat_config.get("tp") or strat_config.get("take_profit") or 0.0)
                    sl_amount = float(strat_config.get("sl_amount") or 0.0)
                    tp_amount = float(strat_config.get("tp_amount") or 0.0)

                    if sl_amount > 0 or tp_amount > 0:
                        sl_price, tp_price = calculate_sl_tp_by_amount(latest_bar.close, sl_amount, tp_amount, signal.value, proposed_qty, connector, symbol)
                    else:
                        sl_price, tp_price = calculate_sl_tp(latest_bar.close, sl_val, tp_val, signal.value)

                if signal == Signal.BUY:
                    if has_buy:
                        logging.info(f"[Order Skipped - Position Exists] BUY signal generated for Strategy '{link['strategy_name']}' on {actual_symbol}, but active open BUY position exists on Account '{link['account_label']}'. Order skipped.")
                    else:
                        if has_sell:
                            # Reversal: close SELL position first
                            for t in strat_open_trades:
                                if t["side"].lower() == "sell":
                                    t_ticket = int(t["ticket"]) if t.get("ticket") and str(t["ticket"]).isdigit() else None
                                    logging.info(f"[Reversal - Close Short First] Submitting closing BUY order of {t['quantity']} {actual_symbol} (Position: {t_ticket}) to connector...")
                                    order_res = connector.place_order(actual_symbol, "buy", t["quantity"], position=t_ticket)
                                    
                                    # Wait until MT5 confirms the ticket no longer exists
                                    if t_ticket and not connector.is_mock:
                                        confirmed_closed = False
                                        for attempt in range(50):  # 50 * 0.1s = 5 seconds max wait
                                            time.sleep(0.1)
                                            active_positions = connector.get_open_positions()
                                            active_tickets = {p["ticket"] for p in active_positions}
                                            logging.info(f"[Reversal Verification] Attempt {attempt+1}: Checking ticket #{t_ticket} in active MT5 positions: {active_tickets}")
                                            if t_ticket not in active_tickets:
                                                confirmed_closed = True
                                                logging.info(f"[Reversal Verification] Verified ticket #{t_ticket} has successfully closed on MT5 broker server.")
                                                break
                                        if not confirmed_closed:
                                            logging.warning(f"[Reversal Warning] Ticket #{t_ticket} did not close within 5 seconds timeout on MT5 server.")
                                    
                                    now_str = datetime.now(timezone.utc).isoformat()
                                    entry_p = t["entry_price"]
                                    pnl = (entry_p - latest_bar.close) * t["quantity"]
                                    execute_query("""
                                        UPDATE trades SET status = 'closed', exit_price = ?, pnl = ?, closed_at = ? WHERE id = ?
                                    """, (latest_bar.close, pnl, now_str, t["id"]))
                                    link["daily_pnl"] += pnl
                            
                            link["current_position"] = 0.0
                            link["open_trade_id"] = None
                            logging.info(f"[Reversal - Close Short Success] Closed short positions.")
                        
                        # Determine position size limit with fallback hierarchy
                        active_max_position_size = (
                            link["max_position_size"] if link.get("max_position_size") is not None
                            else global_max_position_size
                        )
                        # Determine daily loss limit with fallback hierarchy
                        active_max_daily_loss = (
                            link["max_daily_loss"] if link.get("max_daily_loss") is not None
                            else global_max_daily_loss
                        )

                        logging.info(f"[Risk Manager Evaluation] Checking limits for BUY {proposed_qty} {actual_symbol} (Account: '{link['account_label']}', Max Lot: {active_max_position_size}, Max Daily Loss: ${active_max_daily_loss})...")
                        
                        self.risk_manager.limits.kill_switch_active = global_kill_active
                        self.risk_manager.limits.max_position_size = active_max_position_size
                        self.risk_manager.limits.max_daily_loss = active_max_daily_loss
                        approved, reason = self.risk_manager.approve_order(
                            signal=signal,
                            current_position_size=link.get("current_position", 0.0),
                            proposed_size=proposed_qty,
                            daily_pnl_so_far=link["daily_pnl"]
                        )

                        if approved:
                            logging.info(f"[Calling place_order()] Submitting BUY {proposed_qty} {actual_symbol} order to connector for Account '{link['account_label']}'...")
                            order_res = connector.place_order(actual_symbol, "buy", proposed_qty, sl=sl_price, tp=tp_price)
                            now = datetime.now(timezone.utc).isoformat()
                            trade_id = str(uuid.uuid4())
                            ticket_id = str(order_res.get("positionId") or order_res.get("orderId") or trade_id[:8])

                            execute_query("""
                                INSERT INTO trades (id, user_id, account_id, strategy_id, ticket, symbol, side, quantity, entry_price, current_price, sl, tp, status, pnl, opened_at)
                                VALUES (?, ?, ?, ?, ?, ?, 'buy', ?, ?, ?, ?, ?, 'open', 0.0, ?)
                            """, (trade_id, link["user_id"], link["account_id"], link["strategy_id"], ticket_id, actual_symbol, proposed_qty, latest_bar.close, latest_bar.close, sl_price, tp_price, now))
                            
                            link["current_position"] = proposed_qty
                            link["open_trade_id"] = trade_id
                            link["last_order_bar_ts"] = latest_bar.timestamp
                            link["last_order_side"] = "buy"
                            logging.info(f"[Order Placed Success] BUY {proposed_qty} {actual_symbol} filled on {link['account_label']} @ ${latest_bar.close:.2f} (Ticket: #{ticket_id})")
                        else:
                            logging.info(f"[Order Skipped - Risk Blocked] BUY order for {actual_symbol} blocked by Risk Manager: {reason}")

                elif signal == Signal.SELL:
                    if has_sell:
                        logging.info(f"[Order Skipped - Position Exists] SELL signal generated for Strategy '{link['strategy_name']}' on {actual_symbol}, but active open SELL position exists on Account '{link['account_label']}'. Order skipped.")
                    else:
                        if has_buy:
                            # Reversal: close BUY position first
                            for t in strat_open_trades:
                                if t["side"].lower() == "buy":
                                    t_ticket = int(t["ticket"]) if t.get("ticket") and str(t["ticket"]).isdigit() else None
                                    logging.info(f"[Reversal - Close Long First] Submitting closing SELL order of {t['quantity']} {actual_symbol} (Position: {t_ticket}) to connector...")
                                    order_res = connector.place_order(actual_symbol, "sell", t["quantity"], position=t_ticket)
                                    
                                    # Wait until MT5 confirms the ticket no longer exists
                                    if t_ticket and not connector.is_mock:
                                        confirmed_closed = False
                                        for attempt in range(50):  # 50 * 0.1s = 5 seconds max wait
                                            time.sleep(0.1)
                                            active_positions = connector.get_open_positions()
                                            active_tickets = {p["ticket"] for p in active_positions}
                                            logging.info(f"[Reversal Verification] Attempt {attempt+1}: Checking ticket #{t_ticket} in active MT5 positions: {active_tickets}")
                                            if t_ticket not in active_tickets:
                                                confirmed_closed = True
                                                logging.info(f"[Reversal Verification] Verified ticket #{t_ticket} has successfully closed on MT5 broker server.")
                                                break
                                        if not confirmed_closed:
                                            logging.warning(f"[Reversal Warning] Ticket #{t_ticket} did not close within 5 seconds timeout on MT5 server.")
                                    
                                    now_str = datetime.now(timezone.utc).isoformat()
                                    entry_p = t["entry_price"]
                                    pnl = (latest_bar.close - entry_p) * t["quantity"]
                                    execute_query("""
                                        UPDATE trades SET status = 'closed', exit_price = ?, pnl = ?, closed_at = ? WHERE id = ?
                                    """, (latest_bar.close, pnl, now_str, t["id"]))
                                    link["daily_pnl"] += pnl
                            
                            link["current_position"] = 0.0
                            link["open_trade_id"] = None
                            logging.info(f"[Reversal - Close Long Success] Closed long positions.")
                        
                        # Determine position size limit with fallback hierarchy
                        active_max_position_size = (
                            link["max_position_size"] if link.get("max_position_size") is not None
                            else global_max_position_size
                        )
                        # Determine daily loss limit with fallback hierarchy
                        active_max_daily_loss = (
                            link["max_daily_loss"] if link.get("max_daily_loss") is not None
                            else global_max_daily_loss
                        )

                        logging.info(f"[Risk Manager Evaluation] Checking limits for SELL {proposed_qty} {actual_symbol} (Account: '{link['account_label']}', Max Lot: {active_max_position_size}, Max Daily Loss: ${active_max_daily_loss})...")
                        
                        self.risk_manager.limits.kill_switch_active = global_kill_active
                        self.risk_manager.limits.max_position_size = active_max_position_size
                        self.risk_manager.limits.max_daily_loss = active_max_daily_loss
                        approved, reason = self.risk_manager.approve_order(
                            signal=signal,
                            current_position_size=link.get("current_position", 0.0),
                            proposed_size=proposed_qty,
                            daily_pnl_so_far=link["daily_pnl"]
                        )

                        if approved:
                            logging.info(f"[Calling place_order()] Submitting SELL {proposed_qty} {actual_symbol} order to connector for Account '{link['account_label']}'...")
                            order_res = connector.place_order(actual_symbol, "sell", proposed_qty, sl=sl_price, tp=tp_price)
                            now = datetime.now(timezone.utc).isoformat()
                            trade_id = str(uuid.uuid4())
                            ticket_id = str(order_res.get("positionId") or order_res.get("orderId") or trade_id[:8])

                            execute_query("""
                                INSERT INTO trades (id, user_id, account_id, strategy_id, ticket, symbol, side, quantity, entry_price, current_price, sl, tp, status, pnl, opened_at)
                                VALUES (?, ?, ?, ?, ?, ?, 'sell', ?, ?, ?, ?, ?, 'open', 0.0, ?)
                            """, (trade_id, link["user_id"], link["account_id"], link["strategy_id"], ticket_id, actual_symbol, proposed_qty, latest_bar.close, latest_bar.close, sl_price, tp_price, now))
                            
                            link["current_position"] = -proposed_qty
                            link["open_trade_id"] = trade_id
                            link["last_order_bar_ts"] = latest_bar.timestamp
                            link["last_order_side"] = "sell"
                            logging.info(f"[Order Placed Success] SELL {proposed_qty} {actual_symbol} filled on {link['account_label']} @ ${latest_bar.close:.2f} (Ticket: #{ticket_id})")
                        else:
                            logging.info(f"[Order Skipped - Risk Blocked] SELL order for {actual_symbol} blocked by Risk Manager: {reason}")

                elif signal == Signal.CLOSE:
                    if not has_buy and not has_sell:
                        logging.info(f"[Order Skipped - No Position] CLOSE signal generated for Strategy '{link['strategy_name']}' on {actual_symbol}, but no open position exists on Account '{link['account_label']}'.")
                    else:
                        for t in strat_open_trades:
                            t_ticket = int(t["ticket"]) if t.get("ticket") and str(t["ticket"]).isdigit() else None
                            close_side = "sell" if t["side"].lower() == "buy" else "buy"
                            logging.info(f"[Calling place_order()] Submitting CLOSE {close_side} {t['quantity']} {actual_symbol} (Position: {t_ticket}) to connector for Account '{link['account_label']}'...")
                            order_res = connector.place_order(actual_symbol, close_side, t["quantity"], position=t_ticket)
                            
                            now_str = datetime.now(timezone.utc).isoformat()
                            entry_p = t["entry_price"]
                            if t["side"].lower() == "buy":
                                pnl = (latest_bar.close - entry_p) * t["quantity"]
                            else:
                                pnl = (entry_p - latest_bar.close) * t["quantity"]
                            execute_query("""
                                UPDATE trades SET status = 'closed', exit_price = ?, pnl = ?, closed_at = ? WHERE id = ?
                            """, (latest_bar.close, pnl, now_str, t["id"]))
                            link["daily_pnl"] += pnl
                        
                        link["current_position"] = 0.0
                        link["open_trade_id"] = None
                        link["last_order_bar_ts"] = latest_bar.timestamp
                        link["last_order_side"] = "close"
                        logging.info(f"[Order Placed Success] CLOSE filled on {link['account_label']} @ ${latest_bar.close:.2f}")

            except Exception as e:
                logging.error(f"[Execution Error] Strategy link {link_id}: {e}")

    def run(self, poll_interval: float = 1.0):
        logging.info(f"Execution Engine Service started. Real-time polling & strategy evaluation every {poll_interval}s...")
        self.reload_active_links()

        last_reload_time = time.time()
        while True:
            try:
                now_t = time.time()
                if now_t - last_reload_time >= 2.0:
                    self.reload_active_links()
                    last_reload_time = now_t

                self.check_redis_messages()
                self.sync_live_accounts_and_positions()
                self.execute_live_cycle()
            except Exception as e:
                logging.error(f"Engine main loop error: {e}")
            time.sleep(poll_interval)

if __name__ == "__main__":
    runner = ExecutionRunner()
    runner.run(poll_interval=1.0)
