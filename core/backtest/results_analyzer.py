import logging
import numpy as np
from typing import List, Dict

from core.backtest.engine import BacktestResult

logger = logging.getLogger(__name__)


class ResultsAnalyzer:
    @staticmethod
    def compare(results: List[BacktestResult], labels: List[str]) -> Dict:
        summaries = []
        for label, r in zip(labels, results):
            s = r.summary()
            s["label"] = label
            summaries.append(s)
        best_idx = int(np.argmax([r.total_pnl_pct for r in results])) if results else 0
        return {
            "runs": summaries,
            "best_run": labels[best_idx] if labels else "",
            "best_total_pnl_pct": results[best_idx].total_pnl_pct if results else 0.0,
        }

    @staticmethod
    def equity_curve_stats(equity: List[float]) -> Dict:
        arr = np.array(equity)
        if len(arr) < 2:
            return {}
        returns = np.diff(arr) / arr[:-1]
        cumulative = (arr[-1] - arr[0]) / arr[0] if arr[0] > 0 else 0.0
        peak = np.maximum.accumulate(arr)
        drawdowns = (peak - arr) / peak
        max_dd = float(np.max(drawdowns))
        sharpe = 0.0
        if np.std(returns) > 0:
            sharpe = float(np.mean(returns) / np.std(returns)) * np.sqrt(365 * 24 * 12)
        return {
            "start_equity": float(arr[0]),
            "end_equity": float(arr[-1]),
            "cumulative_return": round(cumulative * 100, 2),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "sharpe_ratio": round(sharpe, 2),
            "volatility_pct": round(float(np.std(returns)) * 100, 4),
        }

    @staticmethod
    def regime_performance(result: BacktestResult) -> Dict[str, Dict]:
        regimes: Dict[str, list] = {}
        for t in result.trades:
            if t.exit_time is None:
                continue
            tag = t.tag or "unknown"
            if tag not in regimes:
                regimes[tag] = []
            regimes[tag].append(t.pnl_pct)
        output = {}
        for tag, pnls in regimes.items():
            arr = np.array(pnls)
            wins = arr[arr > 0]
            losses = arr[arr < 0]
            total_gain = float(np.sum(wins)) if len(wins) > 0 else 0.0
            total_loss = abs(float(np.sum(losses))) if len(losses) > 0 else 1.0
            output[tag] = {
                "trades": len(pnls),
                "win_rate": round(len(wins) / len(pnls), 4) if pnls else 0.0,
                "total_pnl_pct": round(float(np.sum(pnls)), 2),
                "avg_pnl_pct": round(float(np.mean(pnls)), 2),
                "profit_factor": round(total_gain / total_loss, 2) if total_loss > 0 else float("inf"),
            }
        return output
