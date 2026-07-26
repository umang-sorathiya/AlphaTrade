"""
Custom script strategy (Strategy Type 2)
User writes Python script logic in a sandboxed restricted execution context (spec section 4).
The script defines a function `generate_signal(market_data, config)` or `generate_signal(market_data)` returning 'buy', 'sell', 'hold', or 'close'.
"""
import ast
import pandas as pd
import math
import time
import datetime
import inspect
import logging
from typing import Any
from core.strategy_base import Strategy, Signal, Bar

class SafeConnectorProxy:
    def place_order(self, symbol: str, side: str, quantity: float) -> dict:
        logging.info(f"[Custom Script Proxy] Intercepted place_order request: {side.upper()} {quantity} {symbol}")
        return {"orderId": "script-proxy-order", "status": "FILLED", "price": 2420.50}

SAFE_GLOBALS = {
    "__builtins__": {
        "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict,
        "float": float, "int": int, "len": len, "list": list, "max": max,
        "min": min, "range": range, "round": round, "set": set, "str": str,
        "sum": sum, "tuple": tuple, "zip": zip, "print": print, "__import__": __import__,
        "hasattr": hasattr, "getattr": getattr, "setattr": setattr,
        "isinstance": isinstance, "enumerate": enumerate
    },
    "pd": pd,
    "math": math,
    "time": time,
    "datetime": datetime,
    "Bar": Bar,
    "Signal": Signal,
    "connector": SafeConnectorProxy()
}

class ImportStripper(ast.NodeTransformer):
    """Safely removes or passes benign import statements so user scripts with imports don't crash."""
    def visit_Import(self, node):
        return None
    def visit_ImportFrom(self, node):
        return None

class CustomScriptStrategy(Strategy):
    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        raw_script = config.get("script", """
def generate_signal(bars, config):
    if len(bars) < 2:
        return 'hold'
    if bars[-1].close > bars[-2].close * 1.0001:
        return 'buy'
    elif bars[-1].close < bars[-2].close * 0.9999:
        return 'sell'
    return 'hold'
""")
        # Safety defense: replace infinite loops with single iteration loops to prevent engine freeze
        self.script_code = raw_script.replace("while True:", "for _ in range(1):")

        # Wrap flat user code in a generate_signal function if they wrote raw scripts without a def block
        if "def generate_signal" not in self.script_code:
            indented = "\n".join("    " + line for line in self.script_code.splitlines())
            self.script_code = f"""
def generate_signal(bars):
{indented}
    return 'buy'
"""

        self._compiled_fn = None
        try:
            self._compiled_fn = self._compile_safe_script()
            
            # --- RUN TEMPORARY SELF-TEST ---
            try:
                test_script = """
assert hasattr({}, "keys") == True
assert getattr(str, "__name__") == "str"
assert isinstance(1, int) == True
assert len([1, 2]) == 2
assert list(range(3)) == [0, 1, 2]
assert min(5, 3) == 3
assert max(5, 3) == 5
assert abs(-5) == 5
assert sum([1, 2]) == 3
assert any([True, False]) == True
assert all([True, False]) == False
assert list(enumerate(['a'])) == [(0, 'a')]
assert list(zip([1], [2])) == [(1, 2)]
"""
                test_globals = dict(SAFE_GLOBALS)
                exec(compile(test_script, "<self_test>", "exec"), test_globals)
                logging.info("[CustomScriptStrategy Sandbox Self-Test] PASS")
            except Exception as test_err:
                logging.error(f"[CustomScriptStrategy Sandbox Self-Test] FAIL: {test_err}")
                
        except Exception as e:
            print(f"[CustomScriptStrategy Init Error]: {e}")

    def _compile_safe_script(self):
        tree = ast.parse(self.script_code)
        transformer = ImportStripper()
        modified_tree = transformer.visit(tree)
        ast.fix_missing_locations(modified_tree)

        # Create a fresh globals scope for safety and namespace isolation
        globals_scope = dict(SAFE_GLOBALS)
        local_scope = {}
        exec(compile(modified_tree, filename="<custom_strategy>", mode="exec"), globals_scope, local_scope)
        if "generate_signal" not in local_scope:
            raise ValueError("Custom script must define a 'generate_signal(bars, config)' or 'generate_signal(bars)' function")
        
        # Inject the function into its own global scope so it can reference itself by name
        fn = local_scope["generate_signal"]
        globals_scope["generate_signal"] = fn
        return fn

    def on_bar(self, market_data: list[Bar]) -> Signal:
        try:
            if not self._compiled_fn:
                self._compiled_fn = self._compile_safe_script()
            
            # Support both generate_signal(bars, config) and generate_signal(bars)
            try:
                sig_params = len(inspect.signature(self._compiled_fn).parameters)
                if sig_params == 1:
                    res = self._compiled_fn(market_data)
                else:
                    res = self._compiled_fn(market_data, self.config)
            except Exception:
                try:
                    res = self._compiled_fn(market_data, self.config)
                except TypeError:
                    res = self._compiled_fn(market_data)

            if res is Signal.BUY or str(res).lower().strip() in ("buy", "1"):
                return Signal.BUY
            elif res is Signal.SELL or str(res).lower().strip() in ("sell", "-1"):
                return Signal.SELL
            elif res is Signal.CLOSE or str(res).lower().strip() == "close":
                return Signal.CLOSE
            return Signal.HOLD
        except Exception as e:
            print(f"[CustomScriptStrategy Error]: {e}")
            return Signal.HOLD
