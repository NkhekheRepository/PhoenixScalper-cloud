import numpy as np
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class RegimeSignal:
    timestamp: str = ""
    hmm_regime: int = 1
    hmm_p_bull: float = 0.33
    hmm_p_range: float = 0.34
    hmm_p_bear: float = 0.33
    hmm_stability: float = 0.5
    hmm_transition_risk: float = 0.3
    trend_direction: int = 0
    trend_strength: float = 0.0
    trend_label: str = "NEUTRAL"
    vol_regime: float = 1.0
    vol_label: str = "NORMAL"
    vol_ratio: float = 1.0
    consolidated_regime: str = "NEUTRAL"
    consolidated_code: int = 0
    confidence: float = 0.5
    recommended_mode: str = "NORMAL"
    components: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "regime": self.consolidated_regime,
            "code": self.consolidated_code,
            "confidence": self.confidence,
            "mode": self.recommended_mode,
            "hmm": {"regime": self.hmm_regime, "p_bull": self.hmm_p_bull,
                    "p_range": self.hmm_p_range, "p_bear": self.hmm_p_bear,
                    "stability": self.hmm_stability},
            "trend": {"direction": self.trend_direction, "strength": self.trend_strength,
                      "label": self.trend_label},
            "volatility": {"regime": self.vol_regime, "label": self.vol_label,
                           "ratio": self.vol_ratio},
            "components": self.components,
        }


class RegimeConsensus:
    def __init__(self):
        self.regime_colors = {
            "HIGH_VOL_BULL": 0,
            "BULL": 1,
            "MILD_BULL": 2,
            "NEUTRAL": 3,
            "MILD_BEAR": 4,
            "BEAR": 5,
            "HIGH_VOL_BEAR": 6,
            "STRESS": 7,
        }

    def compute(
        self,
        hmm_features: Optional[Dict[str, np.ndarray]] = None,
        trend_features: Optional[Dict[str, np.ndarray]] = None,
        vol_features: Optional[Dict[str, np.ndarray]] = None,
        idx: int = -1,
    ) -> RegimeSignal:
        signal = RegimeSignal()
        if hmm_features is not None:
            signal.hmm_regime = int(hmm_features["hmm_regime"][idx]) if len(hmm_features["hmm_regime"]) > abs(idx) else 1
            signal.hmm_p_bull = float(hmm_features["hmm_p_bull"][idx]) if len(hmm_features["hmm_p_bull"]) > abs(idx) else 0.33
            signal.hmm_p_range = float(hmm_features["hmm_p_range"][idx]) if len(hmm_features["hmm_p_range"]) > abs(idx) else 0.34
            signal.hmm_p_bear = float(hmm_features["hmm_p_bear"][idx]) if len(hmm_features["hmm_p_bear"]) > abs(idx) else 0.33
            signal.hmm_stability = float(hmm_features["hmm_regime_stability"][idx]) if len(hmm_features["hmm_regime_stability"]) > abs(idx) else 0.5
            signal.hmm_transition_risk = float(hmm_features["hmm_transition_risk"][idx]) if len(hmm_features["hmm_transition_risk"]) > abs(idx) else 0.3
        if trend_features is not None:
            signal.trend_direction = int(trend_features["consolidated_direction"][idx]) if len(trend_features["consolidated_direction"]) > abs(idx) else 0
            signal.trend_label = str(trend_features["consolidated_label"][idx]) if len(trend_features["consolidated_label"]) > abs(idx) else "NEUTRAL"
            signal.trend_strength = float(trend_features.get("trend_strength", np.zeros(1))[idx]) if trend_features.get("trend_strength") is not None and len(trend_features["trend_strength"]) > abs(idx) else 0.0
        if vol_features is not None:
            signal.vol_regime = float(vol_features["vol_regime"][idx]) if len(vol_features["vol_regime"]) > abs(idx) else 1.0
            signal.vol_label = str(vol_features["vol_label"][idx]) if len(vol_features["vol_label"]) > abs(idx) else "NORMAL"
            signal.vol_ratio = float(vol_features["vol_ratio"][idx]) if len(vol_features["vol_ratio"]) > abs(idx) else 1.0
        score = self._compute_consensus_score(signal)
        signal.consolidated_regime = score["label"]
        signal.consolidated_code = score["code"]
        signal.confidence = score["confidence"]
        signal.recommended_mode = score["mode"]
        signal.components = score.get("components", {})
        return signal

    def _compute_consensus_score(self, signal: RegimeSignal) -> dict:
        components = {}
        hmm_score = 0.0
        if signal.hmm_p_bull > signal.hmm_p_bear and signal.hmm_p_bull > signal.hmm_p_range:
            hmm_score = 1.0 * (1.0 - signal.hmm_stability)
            components["hmm"] = hmm_score
        elif signal.hmm_p_bear > signal.hmm_p_bull and signal.hmm_p_bear > signal.hmm_p_range:
            hmm_score = -1.0 * (1.0 - signal.hmm_stability)
            components["hmm"] = hmm_score
        else:
            hmm_score = 0.0
            components["hmm"] = 0.0
        trend_score = float(signal.trend_direction) * min(signal.trend_strength + 0.5, 1.0)
        components["trend"] = trend_score
        vol_modifier = 0.0
        if signal.vol_label == "HIGH":
            vol_modifier = -0.3
        elif signal.vol_label == "LOW":
            vol_modifier = 0.1
        components["volatility"] = vol_modifier
        total_score = hmm_score * 0.5 + trend_score * 0.3 + vol_modifier * 0.2
        abs_score = abs(total_score)
        if abs_score < 0.15:
            label = "NEUTRAL"
            code = 3
            mode = "NORMAL"
        elif total_score > 0:
            if signal.vol_label == "HIGH" and total_score > 0.3:
                label = "HIGH_VOL_BULL"
                code = 0
                mode = "CAUTIOUS"
            elif total_score > 0.6:
                label = "BULL"
                code = 1
                mode = "AGGRESSIVE"
            else:
                label = "MILD_BULL"
                code = 2
                mode = "NORMAL"
        else:
            if signal.vol_label == "HIGH" and total_score < -0.3:
                label = "HIGH_VOL_BEAR"
                code = 6
                mode = "CAPITAL_PRESERVATION"
            elif total_score < -0.6:
                label = "BEAR"
                code = 5
                mode = "DEFENSIVE"
            else:
                label = "MILD_BEAR"
                code = 4
                mode = "CAUTIOUS"
        if signal.hmm_transition_risk > 0.6 and signal.vol_label == "HIGH":
            label = "STRESS"
            code = 7
            mode = "CAPITAL_PRESERVATION"
        confidence = min(abs_score * 1.5, 1.0)
        return {"label": label, "code": code, "confidence": confidence, "mode": mode, "components": components}
