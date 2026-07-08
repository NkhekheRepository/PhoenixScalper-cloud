import numpy as np
from typing import Optional
from core.strategies.base import BaseStrategyModule, SignalResult


class MeanReversionStrategy(BaseStrategyModule):
    def __init__(self, weight: float = 1.0, bb_period: int = 20, bb_std: float = 2.0,
                 rsi_threshold: float = 30):
        super().__init__("mean_reversion", weight)
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.rsi_threshold = rsi_threshold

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
        if idx < self.bb_period + 10:
            return SignalResult()
        bb_upper, bb_lower, bb_mid = self._bollinger(close, idx)
        rsi = self._rsi(close, idx)
        atr = self._atr(high, low, close, idx, 7)
        close_price = close[idx]
        result = SignalResult()
        if close_price < bb_lower and rsi < 30:
            result.action = "long"
            result.confidence = min((bb_lower - close_price) / (bb_lower + 1e-10) * 10 + 0.3, 0.8)
            result.size_pct = self.weight * 0.25
            result.stop_loss_pct = atr * 1.5 / close_price
            result.take_profit_pct = (bb_mid - close_price) / close_price
            result.reason = "mean_reversion_long"
        elif close_price > bb_upper and rsi > 70:
            result.action = "short"
            result.confidence = min((close_price - bb_upper) / (bb_upper + 1e-10) * 10 + 0.3, 0.8)
            result.size_pct = self.weight * 0.25
            result.stop_loss_pct = atr * 1.5 / close_price
            result.take_profit_pct = (close_price - bb_mid) / close_price
            result.reason = "mean_reversion_short"
        if (position or {}).get("side") == "long":
            if close_price >= bb_mid:
                result.action = "exit_long"
                result.reason = "mean_reversion_reverted"
        elif (position or {}).get("side") == "short":
            if close_price <= bb_mid:
                result.action = "exit_short"
                result.reason = "mean_reversion_reverted"
        return result

    def _bollinger(self, values: np.ndarray, idx: int) -> tuple:
        window = values[idx - self.bb_period + 1:idx + 1]
        mean = float(np.mean(window))
        std = float(np.std(window))
        return mean + self.bb_std * std, mean - self.bb_std * std, mean

    def _rsi(self, values: np.ndarray, idx: int, period: int = 14) -> float:
        if idx < period:
            return 50.0
        gains = 0.0
        losses = 0.0
        for i in range(idx - period, idx):
            diff = values[i + 1] - values[i]
            if diff > 0:
                gains += diff
            else:
                losses -= diff
        avg_gain = gains / period
        avg_loss = losses / period
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100.0 - 100.0 / (1.0 + rs)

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
