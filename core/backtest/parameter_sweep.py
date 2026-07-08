import logging
import numpy as np
from itertools import product
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, field

from core.backtest.engine import BacktestEngine, BacktestResult

logger = logging.getLogger(__name__)


@dataclass
class SweepResult:
    params: Dict[str, Any]
    result: BacktestResult
    score: float = 0.0


class ParameterSweep:
    def __init__(self, engine: BacktestEngine):
        self._engine = engine

    def run(
        self,
        dataframe,
        evaluate_fn: Callable,
        param_grid: Dict[str, List[Any]],
        scoring_fn: Optional[Callable[[BacktestResult], float]] = None,
        warmup_rows: int = 100,
    ) -> List[SweepResult]:
        keys = list(param_grid.keys())
        values = list(param_grid.values())
        results: List[SweepResult] = []
        total = 1
        for v in values:
            total *= len(v)
        logger.info(f"Parameter sweep: {total} combinations over {len(keys)} parameters")
        for idx, combo in enumerate(product(*values)):
            params = dict(zip(keys, combo))
            engine = BacktestEngine(
                initial_capital=self._engine.initial_capital,
                maker_fee=self._engine.maker_fee,
                taker_fee=self._engine.taker_fee,
                leverage=self._engine.leverage,
            )
            patched_fn = self._patch_evaluate_fn(evaluate_fn, params)
            result = engine.run(dataframe, patched_fn, warmup_rows=warmup_rows)
            score = scoring_fn(result) if scoring_fn else result.total_pnl_pct
            results.append(SweepResult(params=params, result=result, score=score))
            if (idx + 1) % 10 == 0 or idx == 0:
                logger.info(f"Sweep {idx+1}/{total}: {params} -> score={score:.2f}")
        results.sort(key=lambda r: r.score, reverse=True)
        return results

    def _patch_evaluate_fn(self, evaluate_fn: Callable, params: Dict[str, Any]) -> Callable:
        import functools
        def patched(close, high, low, volume, idx, regime_signal=None, position=None):
            return evaluate_fn(
                close=close, high=high, low=low, volume=volume,
                idx=idx, regime_signal=regime_signal, position=position,
                **params,
            )
        return patched

    def best(self, results: List[SweepResult], top_n: int = 5) -> List[SweepResult]:
        return results[:top_n]
