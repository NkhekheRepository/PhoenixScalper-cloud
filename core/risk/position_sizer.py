import logging
from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class KellyResult:
    kelly_fraction: float
    half_kelly: float
    quarter_kelly: float
    recommended_pct: float
    reason: str = ""


class KellyPositionSizer:
    def __init__(self, base_kelly_pct: float = 0.10, max_position_pct: float = 0.25,
                 min_position_pct: float = 0.01):
        self.base_kelly_pct = base_kelly_pct
        self.max_position_pct = max_position_pct
        self.min_position_pct = min_position_pct

    def compute(
        self,
        wallet_balance: float,
        win_rate: Optional[float] = None,
        avg_win: Optional[float] = None,
        avg_loss: Optional[float] = None,
        regime_mode: str = "NORMAL",
        regime_confidence: float = 0.5,
        volatility_regime: float = 1.0,
        consecutive_losses: int = 0,
        max_consecutive_losses: int = 5,
    ) -> KellyResult:
        if win_rate and avg_win and avg_loss and avg_loss > 0:
            b = avg_win / avg_loss
            p = win_rate
            q = 1.0 - p
            kelly_fraction = (b * p - q) / b
            kelly_fraction = max(0.0, min(kelly_fraction, 0.5))
        else:
            kelly_fraction = self.base_kelly_pct
        half_kelly = kelly_fraction * 0.5
        quarter_kelly = kelly_fraction * 0.25
        recommended = half_kelly
        reasons = []
        mode_multiplier = self._regime_mode_multiplier(regime_mode)
        recommended *= mode_multiplier
        if mode_multiplier < 1.0:
            reasons.append(f"regime_mode={regime_mode}")
        if volatility_regime > 1.5:
            recommended *= 0.6
            reasons.append(f"high_vol={volatility_regime:.2f}")
        elif volatility_regime < 0.5:
            recommended *= 1.2
            reasons.append(f"low_vol={volatility_regime:.2f}")
        if consecutive_losses >= max_consecutive_losses:
            recommended = 0.0
            reasons.append("consecutive_loss_cap")
        elif consecutive_losses > 0:
            loss_decay = 1.0 - (consecutive_losses / (max_consecutive_losses * 2))
            recommended *= max(loss_decay, 0.2)
            reasons.append(f"loss_streak={consecutive_losses}")
        recommended = max(self.min_position_pct, min(recommended, self.max_position_pct))
        return KellyResult(
            kelly_fraction=kelly_fraction,
            half_kelly=half_kelly,
            quarter_kelly=quarter_kelly,
            recommended_pct=recommended,
            reason=", ".join(reasons) if reasons else "nominal",
        )

    def compute_stake_amount(
        self,
        wallet_balance: float,
        kelly_result: KellyResult,
        min_stake: float,
        max_stake: float,
    ) -> float:
        stake = wallet_balance * kelly_result.recommended_pct
        return max(min_stake, min(stake, max_stake))

    def _regime_mode_multiplier(self, mode: str) -> float:
        return {
            "AGGRESSIVE": 1.3,
            "NORMAL": 1.0,
            "CAUTIOUS": 0.65,
            "DEFENSIVE": 0.35,
            "CAPITAL_PRESERVATION": 0.05,
        }.get(mode, 0.5)
