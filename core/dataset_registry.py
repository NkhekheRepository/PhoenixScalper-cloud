import json
import os
import hashlib
import logging
from datetime import datetime
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class DatasetRegistry:
    def __init__(self, registry_path: str = "dataset_registry.json"):
        self.registry_path = registry_path
        self._registry: Dict[str, dict] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.registry_path):
            try:
                with open(self.registry_path) as f:
                    self._registry = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load dataset registry: {e}")
                self._registry = {}

    def save(self):
        with open(self.registry_path, "w") as f:
            json.dump(self._registry, f, indent=2, default=str)

    def register(
        self,
        dataset_id: str,
        exchange: str,
        pair: str,
        timeframe: str,
        start_date: str,
        end_date: str,
        candle_count: int,
        feature_version: str,
        data_hash: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> str:
        entry = {
            "dataset_id": dataset_id,
            "exchange": exchange,
            "pair": pair,
            "timeframe": timeframe,
            "start_date": start_date,
            "end_date": end_date,
            "candle_count": candle_count,
            "feature_version": feature_version,
            "data_hash": data_hash,
            "metadata": metadata or {},
            "registered_at": datetime.utcnow().isoformat(),
        }
        self._registry[dataset_id] = entry
        self.save()
        logger.info(f"Registered dataset {dataset_id}: {pair} {timeframe} ({candle_count} candles)")
        return dataset_id

    def get(self, dataset_id: str) -> Optional[dict]:
        return self._registry.get(dataset_id)

    def exists(self, dataset_id: str) -> bool:
        return dataset_id in self._registry

    def compute_hash(self, df) -> str:
        data_str = df.to_json(orient="records", date_format="iso")
        return hashlib.sha256(data_str.encode()).hexdigest()[:16]

    def list_datasets(self) -> list:
        return list(self._registry.values())

    def get_latest(self, pair: str, timeframe: str) -> Optional[dict]:
        candidates = [
            e for e in self._registry.values()
            if e["pair"] == pair and e["timeframe"] == timeframe
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda e: e["registered_at"])
