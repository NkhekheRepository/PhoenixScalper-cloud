from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Optional
import numpy as np


@dataclass
class SignalResult:
    action: str = "neutral"
    confidence: float = 0.0
    size_pct: float = 0.0
    stop_loss_pct: float = 0.0
    take_profit_pct: float = 0.0
    reason: str = ""
    metadata: Dict[str, float] = field(default_factory=dict)

    def is_entry(self) -> bool:
        return self.action in ("long", "short")

    def is_exit(self) -> bool:
        return self.action in ("exit_long", "exit_short", "close_all")


class BaseStrategyModule(ABC):
    def __init__(self, name: str, weight: float = 1.0):
        self.name = name
        self.weight = weight
        self.signals: list = []
        self.wins: int = 0
        self.losses: int = 0
        self.total_pnl: float = 0.0
        self.consecutive_losses: int = 0

    @abstractmethod
    def evaluate(
        self,
        close: np.ndarray,
        high: np.ndarray,
        low: np.ndarray,
        volume: np.ndarray,
        idx: int,
        regime_signal: Optional[dict] = None,
        position: Optional[dict] = None,
    ) -> SignalResult:
        pass

    def record_trade_result(self, pnl: float):
        self.total_pnl += pnl
        if pnl > 0:
            self.wins += 1
            self.consecutive_losses = 0
        else:
            self.losses += 1
            self.consecutive_losses += 1

    def is_throttled(self, max_consecutive: int = 5) -> bool:
        return self.consecutive_losses >= max_consecutive

    def win_rate(self) -> float:
        total = self.wins + self.losses
        return self.wins / total if total > 0 else 0.0

    def reset_stats(self):
        self.signals.clear()
        self.wins = 0
        self.losses = 0
        self.total_pnl = 0.0
        self.consecutive_losses = 0
