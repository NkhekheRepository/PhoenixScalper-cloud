import numpy as np
import logging
from typing import Dict

logger = logging.getLogger(__name__)


class TrendDetector:
    def __init__(self, fast_ema: int = 12, slow_ema: int = 26, signal_ema: int = 9):
        self.fast_ema = fast_ema
        self.slow_ema = slow_ema
        self.signal_ema = signal_ema

    def compute(self, close: np.ndarray, high: np.ndarray, low: np.ndarray) -> dict:
        n = len(close)
        macd_line, signal_line, histogram = self._compute_macd(close)
        ema_50 = self._ema(close, 50)
        ema_200 = self._ema(close, 200)
        trend_strength = np.zeros(n)
        trend_direction = np.zeros(n)
        trend_label = np.full(n, "NEUTRAL", dtype=object)
        for i in range(1, n):
            macd_aligned = (macd_line[i] > signal_line[i]) and (histogram[i] > 0)
            ema_aligned = ema_50[i] > ema_200[i]
            if macd_aligned and ema_aligned and close[i] > ema_50[i]:
                trend_direction[i] = 1
                trend_label[i] = "BULL"
                trend_strength[i] = abs(macd_line[i] - signal_line[i]) / (close[i] + 1e-10)
            elif not macd_aligned and not ema_aligned and close[i] < ema_50[i]:
                trend_direction[i] = -1
                trend_label[i] = "BEAR"
                trend_strength[i] = abs(macd_line[i] - signal_line[i]) / (close[i] + 1e-10)
            else:
                trend_direction[i] = 0
                trend_label[i] = "NEUTRAL"
                trend_strength[i] = 0.0
        price_vs_ema50 = (close - ema_50) / (ema_50 + 1e-10)
        price_vs_ema200 = (close - ema_200) / (ema_200 + 1e-10)
        return {
            "trend_direction": trend_direction,
            "trend_strength": trend_strength,
            "trend_label": trend_label,
            "macd_line": macd_line,
            "signal_line": signal_line,
            "histogram": histogram,
            "ema_50": ema_50,
            "ema_200": ema_200,
            "price_vs_ema50": price_vs_ema50,
            "price_vs_ema200": price_vs_ema200,
        }

    def _ema(self, values: np.ndarray, period: int) -> np.ndarray:
        result = np.zeros(len(values))
        multiplier = 2.0 / (period + 1)
        result[0] = values[0]
        for i in range(1, len(values)):
            result[i] = (values[i] - result[i-1]) * multiplier + result[i-1]
        return result

    def _compute_macd(self, close: np.ndarray) -> tuple:
        ema_fast = self._ema(close, self.fast_ema)
        ema_slow = self._ema(close, self.slow_ema)
        macd_line = ema_fast - ema_slow
        signal_line = self._ema(macd_line, self.signal_ema)
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram

    def consolidate(self, results: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        n = len(next(iter(results.values())))
        consolidated = np.zeros(n, dtype=int)
        labels = np.full(n, "NEUTRAL", dtype=object)
        for i in range(n):
            score = 0
            if results["trend_direction"][i] > 0:
                score += 1
            if results["trend_direction"][i] < 0:
                score -= 1
            if results["price_vs_ema50"][i] > 0.02:
                score += 1
            elif results["price_vs_ema50"][i] < -0.02:
                score -= 1
            if results["price_vs_ema200"][i] > 0.02:
                score += 1
            elif results["price_vs_ema200"][i] < -0.02:
                score -= 1
            if results["histogram"][i] > 0:
                score += 1
            elif results["histogram"][i] < 0:
                score -= 1
            if score >= 2:
                consolidated[i] = 1
                labels[i] = "BULL"
            elif score <= -2:
                consolidated[i] = -1
                labels[i] = "BEAR"
            else:
                consolidated[i] = 0
                labels[i] = "NEUTRAL"
        return {
            "consolidated_direction": consolidated,
            "consolidated_label": labels,
        }
