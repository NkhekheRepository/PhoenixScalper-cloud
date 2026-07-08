import numpy as np
from typing import Optional
from core.strategies.base import BaseStrategyModule, SignalResult


class BreakoutStrategy(BaseStrategyModule):
    def __init__(self, weight: float = 1.0, breakout_period: int = 20, volume_threshold: float = 1.5,
                 atr_multiplier: float = 1.5):
        super().__init__("breakout", weight)
        self.breakout_period = breakout_period
        self.volume_threshold = volume_threshold
        self.atr_multiplier = atr_multiplier

    def evaluate(
        self,
        close: np.ndarray,
        high: np.ndarray,
        low: np.ndarray,
        volume: np.ndarray,
        idx: int,
        regime_signal: Optional[dict] = None,
        position: Optional[dict] = None,
    ) -> SignalResult:
        idx = int(idx)
        if idx < self.breakout_period + 5:
            return SignalResult()
        high_max = float(np.max(high[idx - self.breakout_period + 1:idx + 1]))
        low_min = float(np.min(low[idx - self.breakout_period + 1:idx + 1]))
        vol_sma = float(np.mean(volume[max(0, idx - 20):idx + 1]))
        atr = self._atr(high, low, close, idx)
        close_price = close[idx]
        vol_ratio = volume[idx] / (vol_sma + 1e-10)
        result = SignalResult()
        if close_price > high_max and vol_ratio > self.volume_threshold:
            result.action = "long"
            result.confidence = min((vol_ratio - 1.0) * 0.5 + 0.3, 0.9)
            result.size_pct = self.weight * 0.4
            result.stop_loss_pct = atr * self.atr_multiplier / close_price
            result.take_profit_pct = atr * self.atr_multiplier * 2.5 / close_price
            result.reason = "breakout_long_volume_confirmed"
        elif close_price < low_min and vol_ratio > self.volume_threshold:
            result.action = "short"
            result.confidence = min((vol_ratio - 1.0) * 0.5 + 0.3, 0.9)
            result.size_pct = self.weight * 0.4
            result.stop_loss_pct = atr * self.atr_multiplier / close_price
            result.take_profit_pct = atr * self.atr_multiplier * 2.5 / close_price
            result.reason = "breakout_short_volume_confirmed"
        if (position or {}).get("side") == "long" and close_price < high_max:
            result.action = "exit_long"
            result.reason = "breakout_failed"
        elif (position or {}).get("side") == "short" and close_price > low_min:
            result.action = "exit_short"
            result.reason = "breakout_failed"
        return result

    def _atr(self, high: np.ndarray, low: np.ndarray, close: np.ndarray, idx: int, period: int = 14) -> float:
        if idx < period:
            return float(high[idx] - low[idx])
        tr_values = []
        for i in range(max(1, idx - period * 2), idx + 1):
            tr1 = high[i] - low[i]
            tr2 = abs(high[i] - close[i - 1])
            tr3 = abs(low[i] - close[i - 1])
            tr_values.append(max(tr1, tr2, tr3))
        if len(tr_values) < period:
            return float(np.mean(tr_values))
        atr = float(np.mean(tr_values[:period]))
        for i in range(period, len(tr_values)):
            atr = (atr * (period - 1) + tr_values[i]) / period
        return atr
