import numpy as np
from typing import Optional
from core.strategies.base import BaseStrategyModule, SignalResult


class ScalpingStrategy(BaseStrategyModule):
    def __init__(self, weight: float = 1.0, rsi_oversold: float = 28, rsi_overbought: float = 72,
                 pullback_pct: float = 0.005, atr_multiplier: float = 1.5):
        super().__init__("scalping", weight)
        self.rsi_oversold = rsi_oversold
        self.rsi_overbought = rsi_overbought
        self.pullback_pct = pullback_pct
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
        if idx < 30:
            return SignalResult()
        atr = self._atr(high, low, close, idx)
        rsi = self._rsi(close, idx)
        ema_9 = self._ema(close, 9, idx)
        ema_21 = self._ema(close, 21, idx)
        close_price = close[idx]
        result = SignalResult()
        if close_price < ema_9 and ema_9 < ema_21:
            if rsi < self.rsi_oversold:
                result.action = "long"
                result.confidence = min((self.rsi_oversold - rsi) / 30 + 0.3, 0.8)
                result.size_pct = self.weight * 0.3
                result.stop_loss_pct = atr * self.atr_multiplier / close_price
                result.take_profit_pct = (atr * self.atr_multiplier * 1.5) / close_price
                result.reason = "scalping_oversold_long"
            elif rsi > 50 and (position or {}).get("side") == "long":
                result.action = "exit_long"
                result.reason = "scalping_profit_taken"
        elif close_price > ema_9 and ema_9 > ema_21:
            if rsi > self.rsi_overbought:
                result.action = "short"
                result.confidence = min((rsi - self.rsi_overbought) / 30 + 0.3, 0.8)
                result.size_pct = self.weight * 0.3
                result.stop_loss_pct = atr * self.atr_multiplier / close_price
                result.take_profit_pct = (atr * self.atr_multiplier * 1.5) / close_price
                result.reason = "scalping_overbought_short"
            elif rsi < 50 and (position or {}).get("side") == "short":
                result.action = "exit_short"
                result.reason = "scalping_profit_taken"
        if close_price > ema_9 and rsi > 60 and (position or {}).get("side") == "long":
            result.action = "exit_long"
            result.reason = "scalping_rsi_exit"
        elif close_price < ema_9 and rsi < 40 and (position or {}).get("side") == "short":
            result.action = "exit_short"
            result.reason = "scalping_rsi_exit"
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
