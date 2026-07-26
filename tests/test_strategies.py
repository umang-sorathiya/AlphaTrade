import sys
import os

USER_SITE = r"C:\Users\Umang\AppData\Roaming\Python\Python313\site-packages"
if USER_SITE not in sys.path and os.path.exists(USER_SITE):
    sys.path.insert(0, USER_SITE)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
ENGINE_DIR = os.path.join(PARENT_DIR, "execution-engine")

if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from core.strategy_base import Bar, Signal
from strategies.indicator_strategy import IndicatorStrategy
from strategies.custom_script_strategy import CustomScriptStrategy
from strategies.ml_strategy import MLStrategy

def test_indicator_strategy():
    bars = [Bar(timestamp=i*3600, open=100+i, high=105+i, low=95+i, close=100+(i*0.5), volume=10) for i in range(30)]
    strat = IndicatorStrategy({"indicator": "rsi", "period": 14, "buy_below": 80, "sell_above": 90})
    sig = strat.on_bar(bars)
    assert isinstance(sig, Signal), "IndicatorStrategy on_bar failed"

def test_custom_script_strategy():
    script_content = """
def generate_signal(bars, config):
    if len(bars) > 5:
        return 'buy'
    return 'hold'
"""
    bars = [Bar(timestamp=i*3600, open=100, high=105, low=95, close=100, volume=10) for i in range(10)]
    strat = CustomScriptStrategy({"script": script_content})
    sig = strat.on_bar(bars)
    assert sig == Signal.BUY, f"CustomScriptStrategy signal mismatch: {sig}"

def test_ml_strategy():
    bars = [Bar(timestamp=i*3600, open=100+i, high=105+i, low=95+i, close=100+i, volume=10) for i in range(30)]
    strat = MLStrategy({"confidence_threshold": 0.5})
    sig = strat.on_bar(bars)
    assert isinstance(sig, Signal), "MLStrategy on_bar failed"

if __name__ == "__main__":
    test_indicator_strategy()
    test_custom_script_strategy()
    test_ml_strategy()
    print("[OK] test_strategies.py passed!")
