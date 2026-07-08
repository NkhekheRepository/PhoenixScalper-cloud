import logging
import time
from datetime import datetime, timedelta
from typing import Optional, Dict
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class HealthStatus:
    is_healthy: bool
    uptime_seconds: float
    last_trade_time: Optional[datetime]
    last_data_fresh_time: Optional[datetime]
    drawdown_pct: float
    consecutive_losses: int
    active_trades: int
    errors_last_hour: int
    stale_data_seconds: float
    circuit_breaker_active: bool
    checks: Dict[str, bool] = field(default_factory=dict)
    details: Dict[str, str] = field(default_factory=dict)


class HealthChecker:
    def __init__(self, max_stale_data_seconds: float = 300.0,
                 max_errors_per_hour: int = 10, max_consecutive_losses: int = 5):
        self._start_time = time.time()
        self._last_trade_time: Optional[datetime] = None
        self._last_data_fresh_time: Optional[datetime] = None
        self._error_timestamps: list = []
        self._max_stale_data_seconds = max_stale_data_seconds
        self._max_errors_per_hour = max_errors_per_hour
        self._max_consecutive_losses = max_consecutive_losses

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self._start_time

    def record_trade(self):
        self._last_trade_time = datetime.now()

    def record_data_fresh(self):
        self._last_data_fresh_time = datetime.now()

    def record_error(self, error: str):
        self._error_timestamps.append(time.time())
        if len(self._error_timestamps) > 1000:
            self._error_timestamps = self._error_timestamps[-500:]
        logger.warning(f"Health error recorded: {error}")

    def check_data_staleness(self) -> bool:
        if self._last_data_fresh_time is None:
            return True
        elapsed = (datetime.now() - self._last_data_fresh_time).total_seconds()
        return elapsed > self._max_stale_data_seconds

    def check_error_rate(self) -> int:
        cutoff = time.time() - 3600
        recent = [t for t in self._error_timestamps if t > cutoff]
        return len(recent)

    def get_status(self, drawdown_pct: float = 0.0, consecutive_losses: int = 0,
                   active_trades: int = 0, circuit_breaker_active: bool = False) -> HealthStatus:
        stale = self.check_data_staleness()
        error_count = self.check_error_rate()
        stale_data_seconds = 0.0
        if self._last_data_fresh_time:
            stale_data_seconds = (datetime.now() - self._last_data_fresh_time).total_seconds()
        checks = {
            "data_fresh": not stale,
            "error_rate_ok": error_count < self._max_errors_per_hour,
            "drawdown_ok": drawdown_pct < 0.15,
            "consecutive_losses_ok": consecutive_losses < self._max_consecutive_losses,
            "circuit_breaker_ok": not circuit_breaker_active,
        }
        details = {}
        if stale:
            details["data_fresh"] = f"Data stale for {stale_data_seconds:.0f}s"
        if error_count >= self._max_errors_per_hour:
            details["error_rate_ok"] = f"{error_count} errors in last hour"
        if drawdown_pct >= 0.15:
            details["drawdown_ok"] = f"Drawdown at {drawdown_pct:.2%}"
        if consecutive_losses >= self._max_consecutive_losses:
            details["consecutive_losses_ok"] = f"{consecutive_losses} consecutive losses"
        if circuit_breaker_active:
            details["circuit_breaker_ok"] = "Circuit breaker active"
        is_healthy = all(checks.values())
        return HealthStatus(
            is_healthy=is_healthy,
            uptime_seconds=self.uptime_seconds,
            last_trade_time=self._last_trade_time,
            last_data_fresh_time=self._last_data_fresh_time,
            drawdown_pct=drawdown_pct,
            consecutive_losses=consecutive_losses,
            active_trades=active_trades,
            errors_last_hour=error_count,
            stale_data_seconds=stale_data_seconds,
            circuit_breaker_active=circuit_breaker_active,
            checks=checks,
            details=details,
        )

    def to_dict(self, drawdown_pct: float = 0.0, consecutive_losses: int = 0,
                active_trades: int = 0, circuit_breaker_active: bool = False) -> dict:
        status = self.get_status(drawdown_pct, consecutive_losses, active_trades, circuit_breaker_active)
        return {
            "is_healthy": status.is_healthy,
            "uptime_seconds": round(status.uptime_seconds),
            "uptime_str": str(timedelta(seconds=int(status.uptime_seconds))),
            "last_trade_time": status.last_trade_time.isoformat() if status.last_trade_time else None,
            "last_data_fresh_time": status.last_data_fresh_time.isoformat() if status.last_data_fresh_time else None,
            "drawdown_pct": round(status.drawdown_pct, 4),
            "consecutive_losses": status.consecutive_losses,
            "active_trades": status.active_trades,
            "errors_last_hour": status.errors_last_hour,
            "stale_data_seconds": round(status.stale_data_seconds, 1),
            "circuit_breaker_active": status.circuit_breaker_active,
            "checks": status.checks,
            "details": status.details,
        }
