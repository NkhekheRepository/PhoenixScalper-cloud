import logging
from typing import Dict, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


@dataclass
class ExposureInfo:
    total_exposure_pct: float
    long_exposure_pct: float
    short_exposure_pct: float
    pair_exposures: Dict[str, float] = field(default_factory=dict)
    max_total_exposure: float = 0.8
    max_pair_exposure: float = 0.25
    max_side_exposure: float = 0.5


class ExposureManager:
    def __init__(self, max_total_exposure: float = 0.8, max_pair_exposure: float = 0.25,
                 max_side_exposure: float = 0.5, max_positions: int = 5):
        self.max_total_exposure = max_total_exposure
        self.max_pair_exposure = max_pair_exposure
        self.max_side_exposure = max_side_exposure
        self.max_positions = max_positions
        self._positions: Dict[str, dict] = {}
        self._cooldowns: Dict[str, datetime] = {}
        self._cooldown_duration = timedelta(hours=1)
        self._recently_closed: Dict[str, datetime] = {}

    def update_positions(self, positions: list):
        self._positions.clear()
        for p in positions:
            pair = p.get("pair", "")
            side = p.get("side", "")
            size = p.get("size", 0.0)
            self._positions[pair] = {"side": side, "size": size}

    def get_info(self, total_capital: float) -> ExposureInfo:
        total_exposure = sum(p["size"] for p in self._positions.values())
        long_exposure = sum(p["size"] for p in self._positions.values() if p["side"] == "long")
        short_exposure = sum(p["size"] for p in self._positions.values() if p["side"] == "short")
        total_pct = total_exposure / total_capital if total_capital > 0 else 0.0
        long_pct = long_exposure / total_capital if total_capital > 0 else 0.0
        short_pct = short_exposure / total_capital if total_capital > 0 else 0.0
        return ExposureInfo(
            total_exposure_pct=total_pct,
            long_exposure_pct=long_pct,
            short_exposure_pct=short_pct,
            pair_exposures={p: s["size"] / total_capital for p, s in self._positions.items()} if total_capital > 0 else {},
            max_total_exposure=self.max_total_exposure,
            max_pair_exposure=self.max_pair_exposure,
            max_side_exposure=self.max_side_exposure,
        )

    def can_enter(self, pair: str, side: str, size_pct: float, total_capital: float,
                  regime_mode: str = "NORMAL") -> tuple:
        info = self.get_info(total_capital)
        if len(self._positions) >= self.max_positions:
            return False, "max_positions_reached"
        if pair in self._cooldowns:
            remaining = (self._cooldowns[pair] - datetime.now()).total_seconds()
            if remaining > 0:
                return False, f"cooldown_{int(remaining)}s"
        new_total_pct = info.total_exposure_pct + size_pct
        if regime_mode in ("DEFENSIVE", "CAPITAL_PRESERVATION"):
            effective_max = self.max_total_exposure * 0.3
        elif regime_mode == "CAUTIOUS":
            effective_max = self.max_total_exposure * 0.6
        elif regime_mode == "AGGRESSIVE":
            effective_max = self.max_total_exposure * 1.2
        else:
            effective_max = self.max_total_exposure
        if new_total_pct > effective_max:
            return False, f"total_exposure_{new_total_pct:.2f}>{effective_max:.2f}"
        new_side_pct = info.long_exposure_pct + size_pct if side == "long" else info.short_exposure_pct + size_pct
        if new_side_pct > self.max_side_exposure:
            return False, f"side_exposure_{new_side_pct:.2f}>{self.max_side_exposure:.2f}"
        new_pair_pct = info.pair_exposures.get(pair, 0.0) + size_pct
        if new_pair_pct > self.max_pair_exposure:
            return False, f"pair_exposure_{new_pair_pct:.2f}>{self.max_pair_exposure:.2f}"
        return True, "ok"

    def add_cooldown(self, pair: str, duration_min: int = 60):
        self._cooldowns[pair] = datetime.now() + timedelta(minutes=duration_min)

    def remove_cooldown(self, pair: str):
        self._cooldowns.pop(pair, None)

    def set_cooldown_duration(self, duration_min: int):
        self._cooldown_duration = timedelta(minutes=duration_min)
