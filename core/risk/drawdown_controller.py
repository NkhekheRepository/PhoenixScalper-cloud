import logging
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class DrawdownInfo:
    peak_value: float
    current_value: float
    drawdown_pct: float
    max_drawdown_pct: float
    in_drawdown: bool
    consecutive_losses: int
    is_circuit_breaker_active: bool
    circuit_breaker_until: Optional[datetime] = None
    recovery_pct: float = 0.0


class DrawdownController:
    def __init__(self, initial_capital: float = 1000.0, max_drawdown_pct: float = 0.10,
                 circuit_breaker_drawdown: float = 0.15, circuit_breaker_cooldown_min: int = 30,
                 recovery_target_pct: float = 0.02):
        self._peak_capital = initial_capital
        self._initial_capital = initial_capital
        self._current_capital = initial_capital
        self.max_drawdown_pct = max_drawdown_pct
        self.circuit_breaker_drawdown = circuit_breaker_drawdown
        self.circuit_breaker_cooldown = timedelta(minutes=circuit_breaker_cooldown_min)
        self.recovery_target_pct = recovery_target_pct
        self._circuit_breaker_active = False
        self._circuit_breaker_until: Optional[datetime] = None
        self._consecutive_losses = 0
        self._daily_pnl: list = []
        self._daily_loss_limit_pct = 0.50
        self._last_reset_day: Optional[int] = None

    @property
    def current_capital(self) -> float:
        return self._current_capital

    @property
    def peak_capital(self) -> float:
        return self._peak_capital

    @property
    def drawdown_pct(self) -> float:
        if self._peak_capital <= 0:
            return 0.0
        return (self._peak_capital - self._current_capital) / self._peak_capital

    def update(self, current_capital: float, trade_pnl_pct: float = 0.0, is_loss: bool = False):
        self._current_capital = current_capital
        if current_capital > self._peak_capital:
            self._peak_capital = current_capital
        if is_loss:
            self._consecutive_losses += 1
            self._daily_pnl.append(trade_pnl_pct)
        else:
            self._consecutive_losses = 0
        self._check_daily_reset()
        if self.drawdown_pct >= self.circuit_breaker_drawdown:
            self._circuit_breaker_active = True
            self._circuit_breaker_until = datetime.now() + self.circuit_breaker_cooldown
            logger.warning(f"Circuit breaker activated at {self.drawdown_pct:.2%} drawdown")
        if self._circuit_breaker_active and self._circuit_breaker_until:
            if datetime.now() > self._circuit_breaker_until:
                recovery = (self._current_capital - self._peak_capital * (1 - self.circuit_breaker_drawdown)) / (self._peak_capital * self.circuit_breaker_drawdown)
                if recovery >= self.recovery_target_pct:
                    self._circuit_breaker_active = False
                    self._circuit_breaker_until = None
                    logger.info("Circuit breaker deactivated after recovery")
                else:
                    self._circuit_breaker_until = datetime.now() + self.circuit_breaker_cooldown

    def get_info(self) -> DrawdownInfo:
        return DrawdownInfo(
            peak_value=self._peak_capital,
            current_value=self._current_capital,
            drawdown_pct=self.drawdown_pct,
            max_drawdown_pct=self.circuit_breaker_drawdown,
            in_drawdown=self.drawdown_pct > 0.02,
            consecutive_losses=self._consecutive_losses,
            is_circuit_breaker_active=self._circuit_breaker_active,
            circuit_breaker_until=self._circuit_breaker_until,
        )

    def can_trade(self) -> bool:
        info = self.get_info()
        if info.is_circuit_breaker_active:
            logger.debug("Circuit breaker blocking trades")
            return False
        if info.drawdown_pct > self.max_drawdown_pct:
            logger.warning(f"Max drawdown {self.max_drawdown_pct:.2%} exceeded, blocking trades")
            return False
        daily_loss = sum(p for p in self._daily_pnl[-10:] if p < 0)
        if abs(daily_loss) > self._daily_loss_limit_pct:
            logger.warning(f"Daily loss limit {self._daily_loss_limit_pct:.2%} exceeded, blocking trades")
            return False
        return True

    def _check_daily_reset(self):
        today = datetime.now().day
        if self._last_reset_day is not None and today != self._last_reset_day:
            self.reset_daily()
        self._last_reset_day = today

    def reset_daily(self):
        self._daily_pnl.clear()

    def reset(self):
        self._peak_capital = self._initial_capital
        self._current_capital = self._initial_capital
        self._circuit_breaker_active = False
        self._circuit_breaker_until = None
        self._consecutive_losses = 0
        self._daily_pnl.clear()
