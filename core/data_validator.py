import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class DataValidationResult:
    def __init__(self):
        self.is_valid: bool = True
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.missing_candles: int = 0
        self.duplicate_candles: int = 0
        self.nan_values: Dict[str, int] = {}
        self.stale_candles: int = 0
        self.price_anomalies: int = 0
        self.volume_anomalies: int = 0

    def add_error(self, msg: str):
        self.is_valid = False
        self.errors.append(msg)

    def add_warning(self, msg: str):
        self.warnings.append(msg)

    def summary(self) -> str:
        lines = []
        lines.append(f"Valid: {self.is_valid}")
        if self.errors:
            lines.append(f"Errors ({len(self.errors)}):")
            for e in self.errors[:5]:
                lines.append(f"  - {e}")
        if self.warnings:
            lines.append(f"Warnings ({len(self.warnings)}):")
            for w in self.warnings[:5]:
                lines.append(f"  - {w}")
        lines.append(f"Missing candles: {self.missing_candles}")
        lines.append(f"Duplicate candles: {self.duplicate_candles}")
        lines.append(f"NaN columns: {len(self.nan_values)}")
        lines.append(f"Price anomalies: {self.price_anomalies}")
        lines.append(f"Volume anomalies: {self.volume_anomalies}")
        return "\n".join(lines)


def validate_ohlcv(
    df: pd.DataFrame,
    pair: str = "unknown",
    expected_timeframe_min: int = 5,
    max_price_pct_change: float = 0.20,
    max_volume_spike: float = 50.0,
) -> DataValidationResult:
    result = DataValidationResult()

    if df is None or len(df) == 0:
        result.add_error(f"{pair}: Empty dataframe")
        return result

    required_cols = {"date", "open", "high", "low", "close", "volume"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        result.add_error(f"{pair}: Missing columns: {missing_cols}")
        return result

    date_col = "date" if "date" in df.columns else "timestamp"
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])

    dups = df.duplicated(subset=[date_col]).sum()
    if dups > 0:
        result.duplicate_candles = int(dups)
        result.add_warning(f"{pair}: {dups} duplicate timestamps")

    if len(df) > 1:
        deltas = df[date_col].diff().dt.total_seconds().dropna()
        expected_gap = expected_timeframe_min * 60
        tolerance = expected_gap * 1.5
        gaps = deltas[deltas > tolerance]
        if len(gaps) > 0:
            result.missing_candles = int((deltas[deltas > expected_gap * 2] // expected_gap - 1).sum())
            result.add_warning(f"{pair}: ~{result.missing_candles} missing candles detected")

    for col in ["open", "high", "low", "close", "volume"]:
        nan_count = int(df[col].isna().sum())
        if nan_count > 0:
            result.nan_values[col] = nan_count
            result.add_warning(f"{pair}: {nan_count} NaN values in {col}")

    if len(df) > 1:
        price_changes = df["close"].pct_change().abs()
        anomalies = (price_changes > max_price_pct_change).sum()
        if anomalies > 0:
            result.price_anomalies = int(anomalies)
            result.add_warning(f"{pair}: {anomalies} extreme price movements (> {max_price_pct_change:.0%})")

    if len(df) > 1:
        vol_median = df["volume"].median()
        if vol_median > 0:
            vol_ratio = df["volume"] / (vol_median + 1e-10)
            vol_anomalies = (vol_ratio > max_volume_spike).sum()
            if vol_anomalies > 0:
                result.volume_anomalies = int(vol_anomalies)
                result.add_warning(f"{pair}: {vol_anomalies} extreme volume spikes (> {max_volume_spike}x median)")

    return result


def validate_indicator_warmup(df: pd.DataFrame, required_warmup: int = 100) -> DataValidationResult:
    result = DataValidationResult()
    if len(df) < required_warmup:
        result.add_error(f"Insufficient data: {len(df)} rows, need {required_warmup} for indicator warmup")
    return result


def detect_stale_data(df: pd.DataFrame, max_age_minutes: int = 30) -> DataValidationResult:
    result = DataValidationResult()
    if "date" not in df.columns and "timestamp" not in df.columns:
        result.add_warning("Cannot detect stale data: no date column")
        return result
    date_col = "date" if "date" in df.columns else "timestamp"
    last_ts = pd.to_datetime(df[date_col]).max()
    now = pd.Timestamp.now(tz=last_ts.tz if last_ts.tz else None)
    age_min = (now - last_ts).total_seconds() / 60
    if age_min > max_age_minutes:
        result.add_warning(f"Data is {age_min:.0f} min stale (last: {last_ts})")
    return result
