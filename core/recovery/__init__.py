import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "SelfHealer":
        from core.recovery.self_healer import SelfHealer as _m
        return _m
    if name == "RecoveryAction":
        from core.recovery.self_healer import RecoveryAction as _m
        return _m
    if name == "StatePersistence":
        from core.recovery.state_persistence import StatePersistence as _m
        return _m
    if name == "CircuitBreaker":
        from core.recovery.circuit_breaker import CircuitBreaker as _m
        return _m
    if name == "BreakerState":
        from core.recovery.circuit_breaker import BreakerState as _m
        return _m
    if name == "EmergencyActions":
        from core.recovery.emergency_actions import EmergencyActions as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["SelfHealer", "RecoveryAction", "StatePersistence", "CircuitBreaker", "BreakerState", "EmergencyActions"]
