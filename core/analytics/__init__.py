import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "TradeJournal":
        from core.analytics.trade_journal import TradeJournal as _m
        return _m
    if name == "JournalEntry":
        from core.analytics.trade_journal import JournalEntry as _m
        return _m
    if name == "PerformanceAttribution":
        from core.analytics.attribution import PerformanceAttribution as _m
        return _m
    if name == "BenchmarkComparison":
        from core.analytics.benchmark import BenchmarkComparison as _m
        return _m
    if name == "ReportGenerator":
        from core.analytics.reports import ReportGenerator as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["TradeJournal", "JournalEntry", "PerformanceAttribution", "BenchmarkComparison", "ReportGenerator"]
