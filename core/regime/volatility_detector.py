import numpy as np
import pandas as pd
import logging
from typing import Tuple

logger = logging.getLogger(__name__)


class VolatilityDetector:
    def __init__(self, atr_period: int = 14, bb_period: int = 20, bb_std: float = 2.0):
        self.atr_period = atr_period
        self.bb_period = bb_period
        self.bb_std = bb_std

    def compute(self, high: np.ndarray, low: np.ndarray, close: np.ndarray) -> dict:
        n = len(close)
        atr = self._compute_atr(high, low, close)
        atr_pct = atr / (close + 1e-10)
        bb_width = self._compute_bb_width(close)
        bb_width_sma = self._smooth(bb_width, self.bb_period)
        returns = np.diff(np.log(close + 1e-10))
        returns = np.concatenate([[0.0], returns])
        realized_vol = pd.Series(returns).rolling(10).std().fillna(0).values
        vol_regime = np.zeros(n)
        vol_label = np.full(n, "NORMAL", dtype=object)
        for i in range(self.bb_period, n):
            vol_z = (bb_width[i] - bb_width_sma[i]) / (bb_width_sma[i] + 1e-10)
            atr_z = (atr_pct[i] - np.mean(atr_pct[max(0, i-50):i+1])) / (np.std(atr_pct[max(0, i-50):i+1]) + 1e-10)
            if vol_z > 2.0 or atr_z > 2.0:
                vol_regime[i] = 2
                vol_label[i] = "HIGH"
            elif vol_z < -1.0 and atr_z < -0.5:
                vol_regime[i] = 0
                vol_label[i] = "LOW"
            else:
                vol_regime[i] = 1
                vol_label[i] = "NORMAL"
        vol_ratio = bb_width / (bb_width_sma + 1e-10)
        return {
            "vol_regime": vol_regime,
            "vol_label": vol_label,
            "atr": atr,
            "atr_pct": atr_pct,
            "bb_width": bb_width,
            "bb_width_sma": bb_width_sma,
            "vol_ratio": vol_ratio,
            "realized_vol": realized_vol,
        }

    def _compute_atr(self, high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
        tr = np.zeros(len(close))
        tr[0] = high[0] - low[0]
        for i in range(1, len(close)):
            tr1 = high[i] - low[i]
            tr2 = abs(high[i] - close[i-1])
            tr3 = abs(low[i] - close[i-1])
            tr[i] = max(tr1, tr2, tr3)
        atr = np.zeros(len(close))
        atr[self.atr_period-1] = np.mean(tr[:self.atr_period])
        for i in range(self.atr_period, len(close)):
            atr[i] = (atr[i-1] * (self.atr_period - 1) + tr[i]) / self.atr_period
        return atr

    def _compute_bb_width(self, close: np.ndarray) -> np.ndarray:
        width = np.zeros(len(close))
        for i in range(self.bb_period - 1, len(close)):
            window = close[i - self.bb_period + 1:i + 1]
            mean = np.mean(window)
            std = np.std(window)
            upper = mean + self.bb_std * std
            lower = mean - self.bb_std * std
            width[i] = (upper - lower) / (mean + 1e-10)
        return width

    def _smooth(self, values: np.ndarray, period: int) -> np.ndarray:
        smoothed = np.zeros(len(values))
        for i in range(len(values)):
            if i < period:
                smoothed[i] = np.mean(values[:i+1])
            else:
                smoothed[i] = np.mean(values[i-period+1:i+1])
        return smoothed

    def is_high_volatility(self, vol_regime_value: float) -> bool:
        return vol_regime_value >= 2.0

    def is_low_volatility(self, vol_regime_value: float) -> bool:
        return vol_regime_value <= 0.5
