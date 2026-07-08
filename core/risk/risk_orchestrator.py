import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

from core.risk.position_sizer import KellyPositionSizer, KellyResult
from core.risk.drawdown_controller import DrawdownController, DrawdownInfo
from core.risk.exposure_manager import ExposureManager, ExposureInfo

logger = logging.getLogger(__name__)


@dataclass
class RiskCheck:
    can_trade: bool
    reason: str = ""
    stake_pct: float = 0.0
    max_leverage: float = 1.0
    kelly_result: Optional[KellyResult] = None
    drawdown_info: Optional[DrawdownInfo] = None
    exposure_info: Optional[ExposureInfo] = None
    circuit_breaker_active: bool = False
    details: Dict[str, float] = field(default_factory=dict)


class RiskOrchestrator:
    def __init__(self, initial_capital: float = 1000.0, max_drawdown_pct: float = 0.10,
                 max_total_exposure: float = 0.8, max_positions: int = 5):
        self.kelly = KellyPositionSizer()
        self.drawdown = DrawdownController(initial_capital=initial_capital, max_drawdown_pct=max_drawdown_pct)
        self.exposure = ExposureManager(max_total_exposure=max_total_exposure, max_positions=max_positions)

    def pre_entry_check(
        self,
        pair: str,
        side: str,
        wallet_balance: float,
        positions: List[Dict],
        regime_mode: str = "NORMAL",
        regime_confidence: float = 0.5,
        volatility_regime: float = 1.0,
        win_rate: Optional[float] = None,
        avg_win: Optional[float] = None,
        avg_loss: Optional[float] = None,
        consecutive_losses: int = 0,
        max_consecutive_losses: int = 5,
    ) -> RiskCheck:
        result = RiskCheck(can_trade=True, reason="ok")
        if not self.drawdown.can_trade():
            dd_info = self.drawdown.get_info()
            result.can_trade = False
            result.reason = "drawdown_blocked"
            result.drawdown_info = dd_info
            result.circuit_breaker_active = dd_info.is_circuit_breaker_active
            return result
        kelly_result = self.kelly.compute(
            wallet_balance=wallet_balance,
            win_rate=win_rate,
            avg_win=avg_win,
            avg_loss=avg_loss,
            regime_mode=regime_mode,
            regime_confidence=regime_confidence,
            volatility_regime=volatility_regime,
            consecutive_losses=consecutive_losses,
            max_consecutive_losses=max_consecutive_losses,
        )
        result.kelly_result = kelly_result
        result.stake_pct = kelly_result.recommended_pct if kelly_result.recommended_pct > 0 else 0.1
        self.exposure.update_positions(positions)
        exposure_info = self.exposure.get_info(wallet_balance)
        result.exposure_info = exposure_info
        can_enter, enter_reason = self.exposure.can_enter(pair, side, kelly_result.recommended_pct,
                                                          wallet_balance, regime_mode)
        if not can_enter:
            result.can_trade = False
            result.reason = enter_reason
            return result
        if kelly_result.recommended_pct <= 0:
            result.can_trade = False
            result.reason = "kelly_zero"
            return result
        dd_info = self.drawdown.get_info()
        result.drawdown_info = dd_info
        result.circuit_breaker_active = dd_info.is_circuit_breaker_active
        return result

    def post_trade_update(self, trade_pnl_pct: float, is_loss: bool, current_capital: float):
        self.drawdown.update(current_capital, trade_pnl_pct, is_loss)

    def on_trade_closed(self, pair: str, pnl_pct: float, current_capital: float):
        is_loss = pnl_pct < 0
        self.post_trade_update(pnl_pct, is_loss, current_capital)
        if is_loss:
            self.exposure.add_cooldown(pair)

    def compute_leverage(self, wallet_balance: float, regime_mode: str = "NORMAL",
                         consecutive_losses: int = 0) -> float:
        base = 50.0
        if consecutive_losses >= 3:
            base = 33.5
        if consecutive_losses >= 5:
            base = 16.5
        if consecutive_losses >= 8:
            base = 5.0
        mode_mult = {
            "AGGRESSIVE": 1.0,
            "NORMAL": 1.0,
            "CAUTIOUS": 0.67,
            "DEFENSIVE": 0.33,
            "CAPITAL_PRESERVATION": 0.1,
        }.get(regime_mode, 0.5)
        return max(1.0, base * mode_mult)

    def get_risk_summary(self) -> dict:
        dd = self.drawdown.get_info()
        return {
            "drawdown_pct": dd.drawdown_pct,
            "peak_capital": dd.peak_value,
            "current_capital": dd.current_value,
            "circuit_breaker": dd.is_circuit_breaker_active,
            "consecutive_losses": dd.consecutive_losses,
            "can_trade": self.drawdown.can_trade(),
        }
