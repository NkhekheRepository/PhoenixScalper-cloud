import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "BaseStrategyModule":
        from core.strategies.base import BaseStrategyModule as _m
        return _m
    if name == "SignalResult":
        from core.strategies.base import SignalResult as _m
        return _m
    if name == "TrendFollowingStrategy":
        from core.strategies.trend_following import TrendFollowingStrategy as _m
        return _m
    if name == "ScalpingStrategy":
        from core.strategies.scalping import ScalpingStrategy as _m
        return _m
    if name == "MeanReversionStrategy":
        from core.strategies.mean_reversion import MeanReversionStrategy as _m
        return _m
    if name == "BreakoutStrategy":
        from core.strategies.breakout import BreakoutStrategy as _m
        return _m
    if name == "DefensiveStrategy":
        from core.strategies.defensive import DefensiveStrategy as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["BaseStrategyModule", "SignalResult", "TrendFollowingStrategy", "ScalpingStrategy",
           "MeanReversionStrategy", "BreakoutStrategy", "DefensiveStrategy"]
