import logging
import numpy as np
from typing import List, Dict, Optional
from dataclasses import dataclass, field

from core.analytics.trade_journal import JournalEntry

logger = logging.getLogger(__name__)


@dataclass
class AttributionResult:
    by_regime: Dict[str, dict] = field(default_factory=dict)
    by_tag: Dict[str, dict] = field(default_factory=dict)
    by_pair_contribution: Dict[str, float] = field(default_factory=dict)
    best_regime: str = ""
    worst_regime: str = ""
    best_tag: str = ""
    worst_tag: str = ""


class PerformanceAttribution:
    @staticmethod
    def analyze(entries: List[JournalEntry]) -> AttributionResult:
        result = AttributionResult()
        if not entries:
            return result
        regime_map: Dict[str, list] = {}
        tag_map: Dict[str, list] = {}
        pair_map: Dict[str, list] = {}
        for e in entries:
            regime = e.regime_at_entry or "unknown"
            regime_map.setdefault(regime, []).append(e.pnl_pct)
            tag = e.entry_tag or "unknown"
            tag_map.setdefault(tag, []).append(e.pnl_pct)
            pair_map.setdefault(e.pair, []).append(e.pnl_pct)
        for regime, pnls in regime_map.items():
            arr = np.array(pnls)
            wins = arr[arr > 0]
            result.by_regime[regime] = {
                "trades": len(pnls),
                "pnl": round(float(np.sum(arr)), 2),
                "avg": round(float(np.mean(arr)), 2),
                "win_rate": round(len(wins) / len(pnls), 4) if pnls else 0.0,
                "contribution_pct": 0.0,
            }
        total_pnl = sum(e.pnl_pct for e in entries)
        for regime in result.by_regime:
            r = result.by_regime[regime]
            r["contribution_pct"] = round(r["pnl"] / total_pnl * 100, 1) if total_pnl != 0 else 0.0
        for tag, pnls in tag_map.items():
            arr = np.array(pnls)
            wins = arr[arr > 0]
            result.by_tag[tag] = {
                "trades": len(pnls),
                "pnl": round(float(np.sum(arr)), 2),
                "avg": round(float(np.mean(arr)), 2),
                "win_rate": round(len(wins) / len(pnls), 4) if pnls else 0.0,
            }
        for pair, pnls in pair_map.items():
            result.by_pair_contribution[pair] = round(float(np.sum(np.array(pnls))), 2)
        if result.by_regime:
            sorted_regimes = sorted(result.by_regime.items(), key=lambda x: x[1]["pnl"], reverse=True)
            result.best_regime = sorted_regimes[0][0]
            result.worst_regime = sorted_regimes[-1][0]
        if result.by_tag:
            sorted_tags = sorted(result.by_tag.items(), key=lambda x: x[1]["pnl"], reverse=True)
            result.best_tag = sorted_tags[0][0]
            result.worst_tag = sorted_tags[-1][0]
        return result

    @staticmethod
    def regime_transition_analysis(entries: List[JournalEntry]) -> Dict[str, dict]:
        transitions: Dict[str, Dict[str, list]] = {}
        for e in entries:
            key = f"{e.regime_at_entry}->{e.regime_at_exit}"
            transitions.setdefault(key, {"entries": [], "pnls": []})
            transitions[key]["entries"].append(e)
            transitions[key]["pnls"].append(e.pnl_pct)
        result = {}
        for key, data in transitions.items():
            arr = np.array(data["pnls"])
            wins = arr[arr > 0]
            result[key] = {
                "trades": len(data["entries"]),
                "total_pnl": round(float(np.sum(arr)), 2),
                "avg_pnl": round(float(np.mean(arr)), 2),
                "win_rate": round(len(wins) / len(data["entries"]), 4) if data["entries"] else 0.0,
            }
        return result
