import logging
import numpy as np
from typing import List, Dict, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    strategy_return_pct: float = 0.0
    benchmark_return_pct: float = 0.0
    alpha_pct: float = 0.0
    beta: float = 0.0
    correlation: float = 0.0
    tracking_error: float = 0.0
    information_ratio: float = 0.0
    outperformance_pct: float = 0.0
    strategy_max_dd: float = 0.0
    benchmark_max_dd: float = 0.0
    strategy_sharpe: float = 0.0
    benchmark_sharpe: float = 0.0

    def to_dict(self) -> dict:
        return {
            "strategy_return_pct": round(self.strategy_return_pct, 2),
            "benchmark_return_pct": round(self.benchmark_return_pct, 2),
            "alpha_pct": round(self.alpha_pct, 2),
            "beta": round(self.beta, 4),
            "correlation": round(self.correlation, 4),
            "tracking_error": round(self.tracking_error, 4),
            "information_ratio": round(self.information_ratio, 2),
            "outperformance_pct": round(self.outperformance_pct, 2),
            "strategy_max_dd": round(self.strategy_max_dd, 4),
            "benchmark_max_dd": round(self.benchmark_max_dd, 4),
            "strategy_sharpe": round(self.strategy_sharpe, 2),
            "benchmark_sharpe": round(self.benchmark_sharpe, 2),
        }


class BenchmarkComparison:
    def __init__(self, benchmark_col: str = "close"):
        self.benchmark_col = benchmark_col

    def compare(
        self,
        strategy_equity: List[float],
        benchmark_prices: List[float],
        strategy_label: str = "Strategy",
        benchmark_label: str = "Buy & Hold",
    ) -> BenchmarkResult:
        result = BenchmarkResult()
        if len(strategy_equity) < 2 or len(benchmark_prices) < 2:
            return result
        n = min(len(strategy_equity), len(benchmark_prices))
        strat = np.array(strategy_equity[:n], dtype=float)
        bench = np.array(benchmark_prices[:n], dtype=float)
        strat_returns = np.diff(strat) / strat[:-1]
        bench_returns = np.diff(bench) / bench[:-1]
        result.strategy_return_pct = float((strat[-1] / strat[0] - 1) * 100)
        result.benchmark_return_pct = float((bench[-1] / bench[0] - 1) * 100)
        result.alpha_pct = result.strategy_return_pct - result.benchmark_return_pct
        result.outperformance_pct = result.alpha_pct
        if np.std(bench_returns) > 0 and np.std(strat_returns) > 0:
            corr_matrix = np.corrcoef(strat_returns, bench_returns)
            result.correlation = float(corr_matrix[0, 1])
            result.beta = float(np.cov(strat_returns, bench_returns)[0, 1] / np.var(bench_returns))
            residual = strat_returns - result.beta * bench_returns
            result.tracking_error = float(np.std(residual))
            if result.tracking_error > 0:
                result.information_ratio = float((np.mean(residual) / result.tracking_error) * np.sqrt(365 * 24 * 12))
        strat_peak = np.maximum.accumulate(strat)
        bench_peak = np.maximum.accumulate(bench)
        result.strategy_max_dd = float(np.max((strat_peak - strat) / strat_peak))
        result.benchmark_max_dd = float(np.max((bench_peak - bench) / bench_peak))
        if np.std(strat_returns) > 0:
            result.strategy_sharpe = float(np.mean(strat_returns) / np.std(strat_returns)) * np.sqrt(365 * 24 * 12)
        if np.std(bench_returns) > 0:
            result.benchmark_sharpe = float(np.mean(bench_returns) / np.std(bench_returns)) * np.sqrt(365 * 24 * 12)
        return result
