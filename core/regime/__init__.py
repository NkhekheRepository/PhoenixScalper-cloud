import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "HMMDetector":
        from core.regime.hmm_detector import HMMDetector as _m
        return _m
    if name == "VolatilityDetector":
        from core.regime.volatility_detector import VolatilityDetector as _m
        return _m
    if name == "TrendDetector":
        from core.regime.trend_detector import TrendDetector as _m
        return _m
    if name == "RegimeConsensus":
        from core.regime.consensus_engine import RegimeConsensus as _m
        return _m
    if name == "RegimeSignal":
        from core.regime.consensus_engine import RegimeSignal as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["HMMDetector", "VolatilityDetector", "TrendDetector", "RegimeConsensus", "RegimeSignal"]
