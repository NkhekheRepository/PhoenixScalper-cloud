import numpy as np
from typing import Optional
from core.strategies.base import BaseStrategyModule, SignalResult


class DefensiveStrategy(BaseStrategyModule):
    def __init__(self, weight: float = 1.0, max_drawdown_pct: float = 0.05,
                 recovery_threshold_pct: float = 0.02):
        super().__init__("defensive", weight)
        self.max_drawdown_pct = max_drawdown_pct
        self.recovery_threshold_pct = recovery_threshold_pct
        self._peak_value: float = 1000.0
        self._is_in_drawdown: bool = False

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
        close_price = close[idx]
        result = SignalResult()
        regime_code = (regime_signal or {}).get("code", 3)
        if regime_code in (5, 6, 7):
            result.action = "close_all"
            result.reason = "defensive_regime_protection"
            result.confidence = 1.0
            return result
        if position and position.get("side"):
            pnl_pct = position.get("pnl_pct", 0.0)
            if pnl_pct < -self.max_drawdown_pct:
                result.action = f"exit_{position['side']}"
                result.reason = f"defensive_max_dd_{position['side']}"
                result.confidence = 1.0
                return result
        ema_9 = self._ema(close, 9, idx)
        ema_50 = self._ema(close, 50, idx)
        if ema_9 < ema_50 * 0.98 and (position or {}).get("side") == "long":
            result.action = "exit_long"
            result.reason = "defensive_ema_cross_exit"
            result.confidence = 0.8
        elif ema_9 > ema_50 * 1.02 and (position or {}).get("side") == "short":
            result.action = "exit_short"
            result.reason = "defensive_ema_cross_exit"
            result.confidence = 0.8
        return result

    def update_peak(self, current_value: float):
        if current_value > self._peak_value:
            self._peak_value = current_value
            self._is_in_drawdown = False
        elif self._peak_value > 0 and (self._peak_value - current_value) / self._peak_value > self.recovery_threshold_pct:
            self._is_in_drawdown = True

    def is_drawdown(self) -> bool:
        return self._is_in_drawdown

    def _ema(self, values: np.ndarray, period: int, idx: int) -> float:
        if idx < period:
            return float(values[idx])
        multiplier = 2.0 / (period + 1)
        ema = float(values[0])
        for i in range(1, idx + 1):
            ema = (values[i] - ema) * multiplier + ema
        return ema
