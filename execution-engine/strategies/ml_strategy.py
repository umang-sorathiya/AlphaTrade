"""
ML/AI-based signal strategy (Strategy Type 3)
Wraps ML feature engineering & model scoring (e.g. Scikit-learn, ONNX, or serialized model).
Evaluates bar features -> model prediction -> returns Signal.BUY / SELL / HOLD / CLOSE.
"""
import numpy as np
import pandas as pd
from typing import Any
from core.strategy_base import Strategy, Signal, Bar

class MLStrategy(Strategy):
    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self.model_type = config.get("model_type", "mean_reversion_ml")
        self.threshold = config.get("confidence_threshold", 0.65)

    def extract_features(self, market_data: list[Bar]) -> pd.DataFrame:
        df = pd.DataFrame([b.__dict__ for b in market_data])
        df["return_1"] = df["close"].pct_change(1)
        df["return_5"] = df["close"].pct_change(5)
        df["volatility_10"] = df["return_1"].rolling(10).std()
        df["price_sma_ratio"] = df["close"] / (df["close"].rolling(20).mean())
        return df

    def predict_signal(self, features: pd.DataFrame) -> tuple[int, float]:
        """
        Model inference simulation / feature classifier.
        Prediction output: 1 for BUY, -1 for SELL, 0 for HOLD.
        Returns (prediction, confidence_score).
        """
        row = features.iloc[-1]
        p_ratio = row.get("price_sma_ratio", 1.0)
        ret5 = row.get("return_5", 0.0)

        # High-probability mean reversion ML signal model
        if p_ratio < 0.98 and ret5 < -0.02:
            return 1, 0.85
        elif p_ratio > 1.02 and ret5 > 0.02:
            return -1, 0.85
        return 0, 0.50

    def on_bar(self, market_data: list[Bar]) -> Signal:
        if len(market_data) < 25:
            return Signal.HOLD

        try:
            features = self.extract_features(market_data)
            pred, confidence = self.predict_signal(features)

            if confidence >= self.threshold:
                if pred == 1:
                    return Signal.BUY
                elif pred == -1:
                    return Signal.SELL

            return Signal.HOLD
        except Exception as e:
            print(f"[MLStrategy Error]: {e}")
            return Signal.HOLD
