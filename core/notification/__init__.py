import logging

logger = logging.getLogger(__name__)


def __getattr__(name):
    if name == "NotificationDispatcher":
        from core.notification.dispatcher import NotificationDispatcher as _m
        return _m
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["NotificationDispatcher"]
