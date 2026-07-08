import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class DashboardDataProvider:
    def __init__(self):
        pass

    def build_dashboard(
        self,
        metrics_dict: Optional[dict] = None,
        health_dict: Optional[dict] = None,
        risk_summary: Optional[dict] = None,
        regime_signal: Optional[dict] = None,
        positions_info: Optional[list] = None,
        recent_trades: Optional[list] = None,
    ) -> dict:
        dashboard = {
            "timestamp": datetime.now().isoformat(),
            "status": "unknown",
            "metrics": metrics_dict or {},
            "health": health_dict or {},
            "risk": risk_summary or {},
            "regime": regime_signal or {},
            "positions": positions_info or [],
            "recent_trades": recent_trades or [],
        }
        is_healthy = (health_dict or {}).get("is_healthy", True)
        drawdown = (risk_summary or {}).get("drawdown_pct", 0.0)
        if not is_healthy:
            dashboard["status"] = "degraded"
        elif drawdown > 0.10:
            dashboard["status"] = "warning"
        else:
            dashboard["status"] = "healthy"
        return dashboard

    def build_trade_event(self, pair: str, side: str, pnl_pct: float, exit_reason: str,
                          leverage: float, duration_min: float, version: str = "V3") -> dict:
        return {
            "event": "trade_closed",
            "timestamp": datetime.now().isoformat(),
            "pair": pair,
            "side": side.upper(),
            "pnl_pct": round(pnl_pct, 2),
            "leverage": leverage,
            "duration_min": round(duration_min, 1),
            "exit_reason": exit_reason,
            "version": version,
        }

    def build_heartbeat(self, version: str = "V3", active_trades: int = 0,
                        drawdown_pct: float = 0.0, regime_mode: str = "NORMAL",
                        consecutive_losses: int = 0) -> dict:
        return {
            "event": "heartbeat",
            "timestamp": datetime.now().isoformat(),
            "version": version,
            "active_trades": active_trades,
            "drawdown_pct": round(drawdown_pct, 4),
            "regime_mode": regime_mode,
            "consecutive_losses": consecutive_losses,
        }
