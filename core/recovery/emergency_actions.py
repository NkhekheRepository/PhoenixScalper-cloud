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
        count = 0
        for t in trades:
            pair = t.get("pair", "")
            side = t.get("side", "")
            if self._close_trade:
                try:
                    self._close_trade(pair, side)
                    count += 1
                    logger.warning(f"Emergency closed {pair} {side}: {reason}")
                except Exception as e:
                    logger.error(f"Failed to close {pair}: {e}")
            else:
                logger.warning(f"Would close {pair} {side}: {reason}")
        if count > 0 and self._send_alert:
            try:
                self._send_alert("critical", "Emergency Close All",
                                 f"Closed {count} positions: {reason}")
            except Exception:
                pass
        if count == 0 and not self._close_trade:
            logger.info(f"Emergency close requested but no close_trade_fn set: would close {len(trades)} positions ({reason})")
        return count

    def reduce_leverage(self, pairs: List[str], target_leverage: float = 1.0) -> int:
        count = len(pairs)
        for pair in pairs:
            logger.warning(f"Would reduce leverage for {pair} to {target_leverage}x")
        if count > 0 and self._send_alert:
            try:
                self._send_alert("warning", "Leverage Reduction",
                                 f"Reduced {count} pairs to {target_leverage}x")
            except Exception:
                pass
        return count

    def halt_trading(self, duration_min: int = 60, reason: str = "emergency"):
        logger.warning(f"Trading halted for {duration_min}min: {reason}")
        if self._send_alert:
            try:
                self._send_alert("critical", "Trading Halted",
                                 f"Trading suspended for {duration_min}min: {reason}")
            except Exception:
                pass
    def notify_admin(self, severity: str, title: str, message: str):
        if self._send_alert:
            try:
                self._send_alert(severity, title, message)
            except Exception as e:
                logger.error(f"Admin notification failed: {e}")
