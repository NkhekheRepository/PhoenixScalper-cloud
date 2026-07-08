import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "KellyPositionSizer":
        from core.risk.position_sizer import KellyPositionSizer as _m
        return _m
    if name == "DrawdownController":
        from core.risk.drawdown_controller import DrawdownController as _m
        return _m
    if name == "ExposureManager":
        from core.risk.exposure_manager import ExposureManager as _m
        return _m
    if name == "RiskOrchestrator":
        from core.risk.risk_orchestrator import RiskOrchestrator as _m
        return _m
    if name == "RiskCheck":
        from core.risk.risk_orchestrator import RiskCheck as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["KellyPositionSizer", "DrawdownController", "ExposureManager", "RiskOrchestrator", "RiskCheck"]
