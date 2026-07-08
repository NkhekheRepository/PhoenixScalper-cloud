import logging
from typing import Dict, List, Optional
from dataclasses import dataclass, field

from core.strategies.base import BaseStrategyModule, SignalResult
from core.regime.consensus_engine import RegimeSignal

logger = logging.getLogger(__name__)


@dataclass
class AllocationResult:
    strategy: str
    action: str
    size_pct: float
    confidence: float
    stop_loss_pct: float
    take_profit_pct: float
    reason: str
    allocation_pct: float
    metadata: Dict[str, float] = field(default_factory=dict)


class DynamicCapitalAllocator:
    def __init__(self, total_capital: float = 1000.0, max_drawdown_pct: float = 0.10):
        self.total_capital = total_capital
        self.max_drawdown_pct = max_drawdown_pct
        self._peak_capital = total_capital
        self._allocations: Dict[str, AllocationResult] = {}
        self.max_positions: int = 3

    @property
    def peak_capital(self) -> float:
        return self._peak_capital

    @peak_capital.setter
    def peak_capital(self, value: float):
        self._peak_capital = max(self._peak_capital, value)

    def allocate(
        self,
        strategies: Dict[str, BaseStrategyModule],
        regime: RegimeSignal,
        positions: Optional[List[Dict]] = None,
        current_capital: Optional[float] = None,
    ) -> Dict[str, AllocationResult]:
        if current_capital is not None:
            self.total_capital = current_capital
            self.peak_capital = current_capital
        regime_mode = regime.recommended_mode
        regime_code = regime.consolidated_code
        regime_confidence = regime.confidence
        base_allocation = self._base_allocation_by_mode(regime_mode, regime_confidence)
        max_pos = self._max_positions_by_mode(regime_mode)
        self.max_positions = max_pos
        results: Dict[str, AllocationResult] = {}
        active_count = sum(1 for p in (positions or []) if p and p.get("side"))
        available_slots = max_pos - active_count
        throttled_count = 0
        for name, strategy in strategies.items():
            signal = self._get_signal_for_strategy(strategy, regime)
            if signal is None or not signal.is_entry():
                continue
            if strategy.is_throttled():
                throttled_count += 1
                logger.debug(f"Skipping throttled strategy {name}")
                continue
            alloc_multiplier = base_allocation
            if signal.reason and "breakout" in signal.reason:
                alloc_multiplier *= 0.8
            if regime_code in (0, 1, 2):
                alloc_multiplier *= 1.2 if signal.confidence > 0.7 else 0.9
            elif regime_code in (4, 5):
                alloc_multiplier *= 0.5
            elif regime_code >= 6:
                alloc_multiplier *= 0.0
            alloc_multiplier *= signal.confidence
            if signal.is_entry() and available_slots <= 0 and signal.action not in results:
                logger.debug(f"No available slot for {name}")
                continue
            slot_size = 1.0 / max(max_pos, 1)
            final_size = signal.size_pct * alloc_multiplier * slot_size
            final_size = min(final_size, slot_size)
            results[name] = AllocationResult(
                strategy=name,
                action=signal.action,
                size_pct=final_size,
                confidence=signal.confidence,
                stop_loss_pct=signal.stop_loss_pct,
                take_profit_pct=signal.take_profit_pct,
                reason=signal.reason,
                allocation_pct=alloc_multiplier,
            )
            if signal.is_entry():
                available_slots -= 1
        self._allocations = results
        return results

    def get_exit_signals(
        self,
        strategies: Dict[str, BaseStrategyModule],
        regime: RegimeSignal,
        positions: Optional[List[Dict]] = None,
    ) -> Dict[str, AllocationResult]:
        results: Dict[str, AllocationResult] = {}
        for name, strategy in strategies.items():
            signal = self._get_signal_for_strategy(strategy, regime)
            if signal is None or not signal.is_exit():
                continue
            results[name] = AllocationResult(
                strategy=name,
                action=signal.action,
                size_pct=signal.size_pct,
                confidence=signal.confidence,
                stop_loss_pct=signal.stop_loss_pct,
                take_profit_pct=signal.take_profit_pct,
                reason=signal.reason,
                allocation_pct=1.0,
            )
        return results

    def _get_signal_for_strategy(
        self, strategy: BaseStrategyModule, regime: RegimeSignal
    ) -> Optional[SignalResult]:
        try:
            signal = getattr(strategy, "_last_signal", None)
            return signal
        except Exception:
            return None

    def store_signal(self, strategy: BaseStrategyModule, signal: SignalResult):
        strategy._last_signal = signal

    def _base_allocation_by_mode(self, regime_mode: str, confidence: float) -> float:
        base_map = {
            "AGGRESSIVE": 1.0,
            "NORMAL": 0.7,
            "CAUTIOUS": 0.4,
            "DEFENSIVE": 0.2,
            "CAPITAL_PRESERVATION": 0.05,
        }
        return base_map.get(regime_mode, 0.5) * (0.5 + 0.5 * confidence)

    def _max_positions_by_mode(self, regime_mode: str) -> int:
        pos_map = {
            "AGGRESSIVE": 5,
            "NORMAL": 3,
            "CAUTIOUS": 2,
            "DEFENSIVE": 1,
            "CAPITAL_PRESERVATION": 0,
        }
        return pos_map.get(regime_mode, 3)
