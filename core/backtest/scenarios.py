from dataclasses import dataclass, field
from typing import Dict, Any


@dataclass
class MarketScenario:
    name: str
    description: str
    params: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "params": self.params,
        }


TRENDING_BULL = MarketScenario(
    name="trending_bull",
    description="Strong uptrend with low volatility, ideal for trend-following",
    params={"trend_strength": 0.8, "volatility": 0.3, "regime": "BULL"},
)

TRENDING_BEAR = MarketScenario(
    name="trending_bear",
    description="Strong downtrend, defensive & short strategies favored",
    params={"trend_strength": -0.7, "volatility": 0.4, "regime": "BEAR"},
)

RANGING = MarketScenario(
    name="ranging",
    description="Sideways market, mean reversion & scalping preferred",
    params={"trend_strength": 0.1, "volatility": 0.3, "regime": "NEUTRAL"},
)

HIGH_VOLATILITY_BREAKOUT = MarketScenario(
    name="high_vol_breakout",
    description="Volatile expansion with directional moves, breakout strategies shine",
    params={"trend_strength": 0.6, "volatility": 0.8, "regime": "HIGH_VOL_BULL"},
)

HIGH_VOLATILITY_CRASH = MarketScenario(
    name="high_vol_crash",
    description="Volatile selloff, capital preservation critical",
    params={"trend_strength": -0.8, "volatility": 0.9, "regime": "HIGH_VOL_BEAR"},
)

LOW_VOLATILITY_GRIND = MarketScenario(
    name="low_vol_grind",
    description="Low volatility slow move, scalping with tight stops",
    params={"trend_strength": 0.3, "volatility": 0.15, "regime": "MILD_BULL"},
)

RECOVERY_BOUNCE = MarketScenario(
    name="recovery_bounce",
    description="Sharp reversal after selloff, contrarian entries",
    params={"trend_strength": 0.5, "volatility": 0.6, "regime": "MILD_BULL"},
)

FLASH_CRASH = MarketScenario(
    name="flash_crash",
    description="Sudden extreme drop, stress regime triggers",
    params={"trend_strength": -0.9, "volatility": 1.5, "regime": "STRESS"},
)

SCENARIOS = {
    s.name: s for s in [
        TRENDING_BULL, TRENDING_BEAR, RANGING,
        HIGH_VOLATILITY_BREAKOUT, HIGH_VOLATILITY_CRASH,
        LOW_VOLATILITY_GRIND, RECOVERY_BOUNCE, FLASH_CRASH,
    ]
}
