import logging
from typing import List, Dict, Optional, Callable

logger = logging.getLogger(__name__)


class EmergencyActions:
    def __init__(self, close_trade_fn: Optional[Callable] = None,
                 send_alert_fn: Optional[Callable] = None):
        self._close_trade = close_trade_fn
        self._send_alert = send_alert_fn

    def set_close_trade_fn(self, fn: Callable):
        self._close_trade = fn

    def set_send_alert_fn(self, fn: Callable):
        self._send_alert = fn

    def close_all_positions(self, trades: List[Dict], reason: str = "emergency") -> int:
        logger.info(f"Emergency close disabled: would close {len(trades)} positions ({reason})")
        return 0

    def reduce_leverage(self, pairs: List[str], target_leverage: float = 1.0) -> int:
        logger.info(f"Leverage reduction disabled: would reduce {len(pairs)} pairs to {target_leverage}x")
        return 0

    def halt_trading(self, duration_min: int = 60, reason: str = "emergency"):
        logger.info(f"Trading halt disabled: would halt for {duration_min}min ({reason})")

    def notify_admin(self, severity: str, title: str, message: str):
        if self._send_alert:
            try:
                self._send_alert(severity, title, message)
            except Exception as e:
                logger.error(f"Admin notification failed: {e}")
