import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass, field

from core.recovery.circuit_breaker import CircuitBreaker, BreakerState
from core.recovery.emergency_actions import EmergencyActions
from core.recovery.state_persistence import StatePersistence, StateSnapshot

logger = logging.getLogger(__name__)


@dataclass
class RecoveryAction:
    action_type: str
    reason: str
    severity: str
    timestamp: datetime = field(default_factory=datetime.now)
    details: Dict = field(default_factory=dict)
    executed: bool = False
    success: bool = False


class SelfHealer:
    def __init__(self, state_dir: str = "/tmp/phoenix_state",
                 max_data_stale_seconds: float = 600.0,
                 max_consecutive_errors: int = 5,
                 recovery_interval_min: int = 15):
        self._state = StatePersistence(state_dir)
        self._emergency = EmergencyActions()
        self._breakers: Dict[str, CircuitBreaker] = {}
        self._recovery_history: List[RecoveryAction] = []
        self._max_data_stale_seconds = max_data_stale_seconds
        self._max_consecutive_errors = max_consecutive_errors
        self._recovery_interval = timedelta(minutes=recovery_interval_min)
        self._last_recovery_check: Optional[datetime] = None
        self._error_count = 0
        self._last_error_time: Optional[datetime] = None
        self._circuit_breaker = CircuitBreaker(
            name="self_healer",
            failure_threshold=3,
            cooldown_seconds=600,
            on_state_change=self._on_breaker_state_change,
        )

    def set_close_trade_fn(self, fn: Callable):
        self._emergency.set_close_trade_fn(fn)

    def set_send_alert_fn(self, fn: Callable):
        self._emergency.set_send_alert_fn(fn)

    def register_breaker(self, name: str, failure_threshold: int = 3,
                         cooldown_seconds: int = 300) -> CircuitBreaker:
        cb = CircuitBreaker(
            name=name, failure_threshold=failure_threshold,
            cooldown_seconds=cooldown_seconds,
            on_state_change=self._on_breaker_state_change,
        )
        self._breakers[name] = cb
        return cb

    def get_breaker(self, name: str) -> Optional[CircuitBreaker]:
        return self._breakers.get(name)

    def record_error(self, error_type: str = "general"):
        self._error_count += 1
        self._last_error_time = datetime.now()

    def record_success(self):
        self._error_count = max(0, self._error_count - 1)

    def check_and_recover(
        self,
        current_capital: float = 0.0,
        peak_capital: float = 0.0,
        consecutive_losses: int = 0,
        active_trades: List[Dict] = None,
        regime_mode: str = "NORMAL",
        data_freshness_seconds: float = 0.0,
    ) -> List[RecoveryAction]:
        actions: List[RecoveryAction] = []
        now = datetime.now()
        if self._last_recovery_check and (now - self._last_recovery_check) < self._recovery_interval:
            return actions
        self._last_recovery_check = now
        try:
            self._circuit_breaker.call(self._run_checks, current_capital, peak_capital,
                                       consecutive_losses, active_trades, regime_mode,
                                       data_freshness_seconds, actions)
        except Exception as e:
            logger.warning(f"Self-healer circuit breaker open, skipping check: {e}")
            actions.append(RecoveryAction(
                action_type="skip", reason=f"circuit_breaker_open: {e}",
                severity="warning",
            ))
        for a in actions:
            self._recovery_history.append(a)
        if len(self._recovery_history) > 500:
            self._recovery_history = self._recovery_history[-250:]
        self._state.save_snapshot(StateSnapshot(
            capital=current_capital, peak_capital=peak_capital,
            consecutive_losses=consecutive_losses,
            active_trades_count=len(active_trades or []),
            regime_mode=regime_mode,
        ))
        return actions

    def _run_checks(self, current_capital, peak_capital, consecutive_losses,
                    active_trades, regime_mode, data_freshness_seconds, actions):
        if peak_capital > 0 and current_capital < peak_capital * (1 - 0.20):
            actions.append(RecoveryAction(
                action_type="close_all",
                reason=f"drawdown_exceeds_20pct: {(peak_capital - current_capital)/peak_capital:.2%}",
                severity="critical",
            ))
            trades = [{"pair": t.get("pair", ""), "side": t.get("side", "")} for t in (active_trades or [])]
            self._emergency.close_all_positions(trades, reason="max_drawdown_20pct")
            self._emergency.halt_trading(duration_min=120, reason="max_drawdown_20pct")

        if consecutive_losses >= 8:
            actions.append(RecoveryAction(
                action_type="reduce_leverage",
                reason=f"consecutive_losses_{consecutive_losses}",
                severity="warning",
            ))
            self._emergency.reduce_leverage(
                [t.get("pair", "") for t in (active_trades or [])], target_leverage=1.0
            )

        if regime_mode in ("CAPITAL_PRESERVATION", "STRESS"):
            actions.append(RecoveryAction(
                action_type="capital_preservation",
                reason=f"regime_{regime_mode}",
                severity="warning",
            ))
            if active_trades and len(active_trades) > 2:
                self._emergency.reduce_leverage(
                    [t.get("pair", "") for t in active_trades], target_leverage=1.0
                )

        if data_freshness_seconds > self._max_data_stale_seconds:
            actions.append(RecoveryAction(
                action_type="stale_data",
                reason=f"data_stale_{data_freshness_seconds:.0f}s",
                severity="critical",
            ))
            self._emergency.halt_trading(duration_min=30, reason="stale_data")

        if self._error_count >= self._max_consecutive_errors:
            actions.append(RecoveryAction(
                action_type="error_burst",
                reason=f"errors_{self._error_count}_in_last_hour",
                severity="critical",
            ))

        if consecutive_losses == 0 and current_capital > peak_capital * 0.98:
            for cb in self._breakers.values():
                if cb.state == BreakerState.OPEN:
                    cb.reset()
                    actions.append(RecoveryAction(
                        action_type="breaker_reset",
                        reason=f"breaker_{cb.name}_auto_reset",
                        severity="info",
                    ))

    def _on_breaker_state_change(self, name: str, old: str, new: str):
        action = RecoveryAction(
            action_type="breaker_transition",
            reason=f"{name}: {old} -> {new}",
            severity="warning" if new == BreakerState.OPEN else "info",
        )
        self._recovery_history.append(action)

    def get_recovery_history(self, count: int = 50) -> List[RecoveryAction]:
        return self._recovery_history[-count:]

    def get_status(self) -> dict:
        return {
            "error_count": self._error_count,
            "last_error_time": self._last_error_time.isoformat() if self._last_error_time else None,
            "last_check_time": self._last_recovery_check.isoformat() if self._last_recovery_check else None,
            "circuit_breaker": self._circuit_breaker.get_status().state,
            "breakers": {name: cb.get_status().state for name, cb in self._breakers.items()},
            "recent_actions": [
                {"type": a.action_type, "reason": a.reason, "severity": a.severity,
                 "time": a.timestamp.isoformat()}
                for a in self._recovery_history[-10:]
            ],
        }
