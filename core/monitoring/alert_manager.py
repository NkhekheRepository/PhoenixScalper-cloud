import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class Alert:
    severity: str
    title: str
    message: str
    timestamp: datetime
    category: str
    data: Dict = field(default_factory=dict)

    def format_telegram(self) -> str:
        icon = {"info": "ℹ", "warning": "⚠", "critical": "🚨", "success": "✅"}.get(self.severity, "ℹ")
        return (
            f"{icon} *{self.title}*\n"
            f"{self.message}\n"
            f"_{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}_"
        )


class AlertManager:
    def __init__(self, telegram_sender: Optional[Callable] = None):
        self._telegram_sender = telegram_sender
        self._alerts: list = []
        self._last_alert_time: Dict[str, datetime] = {}
        self._min_interval_sec = {
            "info": 300,
            "warning": 120,
            "critical": 30,
            "success": 600,
        }

    def set_telegram_sender(self, sender: Callable):
        self._telegram_sender = sender

    def send_alert(self, severity: str, title: str, message: str,
                   category: str = "general", data: Optional[dict] = None,
                   force: bool = False) -> Alert:
        alert = Alert(
            severity=severity,
            title=title,
            message=message,
            timestamp=datetime.now(),
            category=category,
            data=data or {},
        )
        self._alerts.append(alert)
        if len(self._alerts) > 1000:
            self._alerts = self._alerts[-500:]
        log_method = {
            "info": logger.info,
            "warning": logger.warning,
            "critical": logger.error,
            "success": logger.info,
        }.get(severity, logger.info)
        log_method(f"[{severity.upper()}] {title}: {message}")
        if self._telegram_sender:
            key = f"{category}:{severity}"
            last = self._last_alert_time.get(key)
            interval = self._min_interval_sec.get(severity, 120)
            if force or not last or (datetime.now() - last).total_seconds() > interval:
                try:
                    self._telegram_sender(alert.format_telegram())
                    self._last_alert_time[key] = datetime.now()
                except Exception as e:
                    logger.warning(f"Telegram send failed: {e}")
        return alert

    def info(self, title: str, message: str, category: str = "general", **kwargs):
        return self.send_alert("info", title, message, category, **kwargs)

    def warning(self, title: str, message: str, category: str = "general", **kwargs):
        return self.send_alert("warning", title, message, category, **kwargs)

    def critical(self, title: str, message: str, category: str = "general", **kwargs):
        return self.send_alert("critical", title, message, category, **kwargs)

    def success(self, title: str, message: str, category: str = "general", **kwargs):
        return self.send_alert("success", title, message, category, **kwargs)

    def get_recent_alerts(self, count: int = 50, severity: Optional[str] = None) -> list:
        filtered = self._alerts
        if severity:
            filtered = [a for a in filtered if a.severity == severity]
        return filtered[-count:]
