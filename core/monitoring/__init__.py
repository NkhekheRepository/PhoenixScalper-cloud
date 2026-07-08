import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "MetricsCollector":
        from core.monitoring.metrics_collector import MetricsCollector as _m
        return _m
    if name == "AlertManager":
        from core.monitoring.alert_manager import AlertManager as _m
        return _m
    if name == "HealthChecker":
        from core.monitoring.health_checker import HealthChecker as _m
        return _m
    if name == "DashboardDataProvider":
        from core.monitoring.dashboard_data import DashboardDataProvider as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["MetricsCollector", "AlertManager", "HealthChecker", "DashboardDataProvider"]
