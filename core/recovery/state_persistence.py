import logging
import json
import os
import pickle
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class StateSnapshot:
    timestamp: datetime = field(default_factory=datetime.now)
    capital: float = 0.0
    peak_capital: float = 0.0
    consecutive_losses: int = 0
    active_trades_count: int = 0
    regime_mode: str = "NORMAL"
    circuit_breaker_active: bool = False
    metrics: Dict[str, Any] = field(default_factory=dict)
    extra: Dict[str, Any] = field(default_factory=dict)


class StatePersistence:
    def __init__(self, state_dir: str = "/tmp/phoenix_state"):
        self.state_dir = state_dir
        self._ensure_dir()

    def _ensure_dir(self):
        os.makedirs(self.state_dir, exist_ok=True)

    def _path(self, key: str) -> str:
        safe = key.replace("/", "_").replace(":", "_").replace(" ", "_")
        return os.path.join(self.state_dir, f"{safe}.pkl")

    def save(self, key: str, obj: Any):
        path = self._path(key)
        try:
            with open(path, "wb") as f:
                pickle.dump(obj, f)
            logger.debug(f"State saved: {key} -> {path}")
        except Exception as e:
            logger.warning(f"State save failed for {key}: {e}")

    def load(self, key: str, default: Any = None) -> Any:
        path = self._path(key)
        if not os.path.exists(path):
            return default
        try:
            with open(path, "rb") as f:
                return pickle.load(f)
        except Exception as e:
            logger.warning(f"State load failed for {key}: {e}")
            return default

    def save_snapshot(self, snapshot: StateSnapshot, label: str = "latest"):
        self.save(f"snapshot_{label}", snapshot)

    def load_snapshot(self, label: str = "latest") -> Optional[StateSnapshot]:
        return self.load(f"snapshot_{label}")

    def save_metrics(self, metrics_dict: dict):
        path = os.path.join(self.state_dir, "metrics.json")
        try:
            with open(path, "w") as f:
                json.dump(metrics_dict, f, indent=2, default=str)
        except Exception as e:
            logger.warning(f"Metrics save failed: {e}")

    def load_metrics(self) -> dict:
        path = os.path.join(self.state_dir, "metrics.json")
        if not os.path.exists(path):
            return {}
        try:
            with open(path) as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Metrics load failed: {e}")
            return {}

    def clear(self, key: Optional[str] = None):
        if key:
            path = self._path(key)
            if os.path.exists(path):
                os.remove(path)
        else:
            for f in os.listdir(self.state_dir):
                fp = os.path.join(self.state_dir, f)
                if os.path.isfile(fp):
                    os.remove(fp)
            logger.info(f"Cleared all state in {self.state_dir}")
