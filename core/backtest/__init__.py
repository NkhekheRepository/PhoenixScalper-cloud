import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "BacktestEngine":
        from core.backtest.engine import BacktestEngine as _m
        return _m
    if name == "BacktestResult":
        from core.backtest.engine import BacktestResult as _m
        return _m
    if name == "BacktestTrade":
        from core.backtest.engine import BacktestTrade as _m
        return _m
    if name == "ParameterSweep":
        from core.backtest.parameter_sweep import ParameterSweep as _m
        return _m
    if name == "ResultsAnalyzer":
        from core.backtest.results_analyzer import ResultsAnalyzer as _m
        return _m
    if name == "MarketScenario":
        from core.backtest.scenarios import MarketScenario as _m
        return _m
    if name == "SCENARIOS":
        from core.backtest.scenarios import SCENARIOS as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["BacktestEngine", "BacktestResult", "BacktestTrade", "ParameterSweep", "ResultsAnalyzer", "MarketScenario", "SCENARIOS"]
