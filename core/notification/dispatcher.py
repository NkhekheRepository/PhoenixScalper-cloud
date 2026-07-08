import logging
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict

logger = logging.getLogger(__name__)


class NotificationDispatcher:
    def __init__(
        self,
        telegram_sender: Callable[[str], None],
        alerts,
        metrics,
        health,
        risk,
        version: str = "V3",
    ):
        self._send = telegram_sender
        self._alerts = alerts
        self._metrics = metrics
        self._health = health
        self._risk = risk
        self._version = version
        self._start_time = datetime.now()
        self._startup_sent = False
        self._last_regime_label: Optional[str] = None
        self._last_heartbeat_hour: int = -1
        self._last_heartbeat_day: Optional[int] = None
        self._last_daily_summary_day: Optional[str] = None

    def check_runtime(
        self,
        current_time: datetime,
        wallet: float,
        regime_dict: Optional[Dict] = None,
    ):
        if not self._startup_sent:
            self._send_startup(current_time, wallet)
            self._startup_sent = True

        regime_label = None
        regime_mode = None
        regime_confidence = None
        if regime_dict:
            regime_label = regime_dict.get("label")
            regime_mode = regime_dict.get("mode")
            regime_confidence = regime_dict.get("confidence")

        if regime_label and self._last_regime_label is not None and regime_label != self._last_regime_label:
            if regime_confidence is None or regime_confidence >= 0.5:
                self._send_regime_change(self._last_regime_label, regime_label, regime_confidence, regime_mode)
        if regime_label:
            self._last_regime_label = regime_label

        hour_key = current_time.hour
        day_key = current_time.day
        if hour_key != self._last_heartbeat_hour or day_key != self._last_heartbeat_day:
            self._send_heartbeat(current_time, wallet, regime_label, regime_confidence, regime_mode)
            self._last_heartbeat_hour = hour_key
            self._last_heartbeat_day = day_key

        today_str = current_time.strftime("%Y-%m-%d")
        if current_time.hour == 20 and self._last_daily_summary_day != today_str:
            self._send_daily_summary(today_str)
            self._last_daily_summary_day = today_str

    def send_trade_close(
        self,
        pair: str,
        direction: str,
        leverage: float,
        profit_pct: float,
        duration_str: str,
        exit_reason: str,
        regime_label: Optional[str] = None,
        regime_confidence: Optional[float] = None,
        drawdown_pct: float = 0.0,
        win_rate: Optional[float] = None,
        streak_info: str = "",
    ):
        result_line = f"+{profit_pct:.2f}%" if profit_pct > 0 else f"{profit_pct:.2f}%"

        regime_str = f"{regime_label or 'N/A'}"
        if regime_confidence is not None:
            regime_str += f" ({regime_confidence*100:.0f}%)"

        parts = [f"*Regime:* {regime_str} | *DD:* {drawdown_pct:.1f}%"]
        if win_rate is not None:
            parts.append(f"*Win Rate:* {win_rate*100:.0f}%")
        if streak_info:
            parts.append(streak_info)

        msg = (
            f"*PHOENIX SCALPER {self._version} - CLOSED*\n"
            f"{'='*25}\n"
            f"*{pair}* | {direction} | {leverage}x\n"
            f"*Result:* *{result_line}*\n"
            f"*Duration:* {duration_str}\n"
            f"*Reason:* {exit_reason}\n"
            f"---\n"
            f"{' | '.join(parts)}\n"
            f"{'='*25}\n"
            f"_Scalper AI {self._version}_"
        )
        self._send(msg)

    def _send_startup(self, current_time: datetime, wallet: float):
        msg = (
            f"*PhoenixScalper {self._version} Started*\n"
            f"Capital: ${wallet:.2f} | Run: DRY\n"
            f"Max Trades: 5 | Leverage: 50x\n"
            f"_Scalper AI {self._version}_"
        )
        self._alerts.success("System Started", msg, category="system")

    def _send_regime_change(self, old: str, new: str, confidence: Optional[float], mode: Optional[str]):
        conf_str = f"{confidence*100:.0f}" if confidence else "N/A"
        mode_str = mode or "NORMAL"
        if mode_str in ("CAPITAL_PRESERVATION", "STRESS"):
            prefix = "WARNING"
            sev = "warning"
        elif mode_str == "AGGRESSIVE":
            prefix = "REGIME SHIFT"
            sev = "info"
        else:
            prefix = "Regime Change"
            sev = "info"
        msg = (
            f"*{prefix}: {old} -> {new}*\n"
            f"Confidence: {conf_str}% | Mode: {mode_str}\n"
            f"_Strategy allocation adjusted_"
        )
        self._alerts.send_alert(sev, f"{prefix}: {old} -> {new}", msg, category="regime")

    def _send_heartbeat(
        self,
        current_time: datetime,
        wallet: float,
        regime_label: Optional[str],
        regime_confidence: Optional[float],
        regime_mode: Optional[str],
    ):
        time_str = current_time.strftime("%H:%M UTC")
        regime_str = f"{regime_label or 'N/A'}"
        if regime_confidence:
            regime_str += f" ({regime_confidence*100:.0f}%)"

        risk_summary = {}
        try:
            risk_summary = self._risk.get_risk_summary()
        except Exception:
            pass
        dd_pct = risk_summary.get("drawdown_pct", 0.0)

        metrics_snapshot = None
        try:
            metrics_snapshot = self._metrics.snapshot()
        except Exception:
            pass

        today_pnl = 0.0
        today_trades = 0
        total_pnl = 0.0
        total_trades = 0
        win_rate = 0.0
        if metrics_snapshot:
            today_str = current_time.strftime("%Y-%m-%d")
            today_trades = metrics_snapshot.last_24h_trades
            today_pnl = metrics_snapshot.last_24h_pnl_pct
            total_trades = metrics_snapshot.total_trades
            total_pnl = metrics_snapshot.total_pnl_pct
            win_rate = metrics_snapshot.win_rate

        msg = (
            f"*Heartbeat - {time_str}*\n"
            f"Capital: ${wallet:.2f} | DD: {dd_pct:.1f}%\n"
            f"Regime: {regime_str}\n"
            f"24h PnL: {today_pnl:+.2f}% ({today_trades} trades)\n"
            f"Since Start: {total_trades} trades | {total_pnl:+.2f}% | WR: {win_rate*100:.0f}%\n"
            f"_Scalper AI {self._version}_"
        )
        self._alerts.info("Heartbeat", msg, category="heartbeat")

    def _send_daily_summary(self, day_str: str):
        metrics_snapshot = None
        try:
            metrics_snapshot = self._metrics.snapshot()
        except Exception:
            pass

        if not metrics_snapshot or metrics_snapshot.total_trades == 0:
            return

        pnl = metrics_snapshot.total_pnl_pct
        wins = metrics_snapshot.wins
        losses = metrics_snapshot.losses
        wr = metrics_snapshot.win_rate * 100
        pf = metrics_snapshot.profit_factor
        sharpe = metrics_snapshot.sharpe_ratio

        tag_str = ""
        if metrics_snapshot.pnl_by_tag:
            best_tag = max(metrics_snapshot.pnl_by_tag, key=metrics_snapshot.pnl_by_tag.get)
            tag_str = f"\nBest Tag: {best_tag} ({metrics_snapshot.pnl_by_tag[best_tag]:+.2f}%)"

        msg = (
            f"*Daily Summary - {day_str}*\n"
            f"Trades: {metrics_snapshot.total_trades} | W: {wins} | L: {losses}\n"
            f"Win Rate: {wr:.0f}% | PnL: {pnl:+.2f}%\n"
            f"Profit Factor: {pf:.2f} | Sharpe: {sharpe:.2f}"
            f"{tag_str}\n"
            f"_Scalper AI {self._version}_"
        )
        self._alerts.success("Daily Summary", msg, category="performance")
