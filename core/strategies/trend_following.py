import numpy as np
from typing import Optional
from core.strategies.base import BaseStrategyModule, SignalResult


class TrendFollowingStrategy(BaseStrategyModule):
    def __init__(self, weight: float = 1.0, atr_multiplier: float = 2.0, rsi_overbought: float = 70,
                 rsi_oversold: float = 30, kalman_gain: float = 0.1):
        super().__init__("trend_following", weight)
        self.atr_multiplier = atr_multiplier
        self.rsi_overbought = rsi_overbought
        self.rsi_oversold = rsi_oversold
        self.kalman_gain = kalman_gain
        self._stored_signals: list = []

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
        if idx < 60:
            return SignalResult()
        regime_code = (regime_signal or {}).get("code", 3)
        if regime_code in (4, 5, 6, 7):
            return SignalResult(reason="regime unfavourable")
        atr = self._atr(high, low, close, idx)
        rsi = self._rsi(close, idx)
        kalman = self._kalman_filter(close, idx)
        ema_50 = self._ema(close, 50, idx)
        ema_200 = self._ema(close, 200, idx)
        close_price = close[idx]
        result = SignalResult()
        if close_price > ema_200 and close_price > ema_50:
            if rsi > self.rsi_oversold and rsi < self.rsi_overbought:
                if kalman > close_price and rsi > 40:
                    result.action = "long"
                    result.confidence = min((rsi + 30) / 100, 0.85)
                    result.size_pct = self.weight * 0.5
                    result.stop_loss_pct = atr * self.atr_multiplier / close_price
                    result.take_profit_pct = atr * self.atr_multiplier * 2.0 / close_price
                    result.reason = "trend_following_long"
            elif rsi >= self.rsi_overbought and (position or {}).get("side") == "long":
                result.action = "exit_long"
                result.reason = "trend_following_rsi_exit"
        elif close_price < ema_50:
            if rsi < self.rsi_overbought and rsi > 30:
                if kalman < close_price and rsi < 60:
                    result.action = "short"
                    result.confidence = min((70 - rsi) / 100, 0.85)
                    result.size_pct = self.weight * 0.4
                    result.stop_loss_pct = atr * self.atr_multiplier / close_price
                    result.take_profit_pct = atr * self.atr_multiplier * 2.0 / close_price
                    result.reason = "trend_following_short"
        else:
            if (position or {}).get("side") == "long":
                result.action = "exit_long"
                result.reason = "trend_following_trend_lost"
            elif (position or {}).get("side") == "short":
                result.action = "exit_short"
                result.reason = "trend_following_trend_lost"
        self._stored_signals.append(result)
        return result

    def _ema(self, values: np.ndarray, period: int, idx: int) -> float:
        if idx < period:
            return float(values[idx])
        multiplier = 2.0 / (period + 1)
        ema = float(values[0])
        for i in range(1, idx + 1):
            ema = (values[i] - ema) * multiplier + ema
        return ema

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

    def _kalman_filter(self, values: np.ndarray, idx: int) -> float:
        if idx < 5:
            return float(values[idx])
        x = float(values[0])
        p = 1.0
        q = 0.0001
        r = 0.01
        for i in range(1, idx + 1):
            x = x
            p = p + q
            k = p / (p + r)
            x = x + k * (values[i] - x)
            p = (1 - k) * p
        return x
