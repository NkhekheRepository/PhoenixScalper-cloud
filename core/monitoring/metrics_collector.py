import logging
import numpy as np
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class TradeRecord:
    pair: str
    side: str
    entry_price: float
    exit_price: float
    pnl_pct: float
    leverage: float
    duration_min: float
    exit_reason: str
    entry_time: datetime
    exit_time: datetime
    tag: str = ""


@dataclass
class MetricsSnapshot:
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    win_rate: float = 0.0
    total_pnl_pct: float = 0.0
    avg_win_pct: float = 0.0
    avg_loss_pct: float = 0.0
    profit_factor: float = 0.0
    sharpe_ratio: float = 0.0
    max_consecutive_wins: int = 0
    max_consecutive_losses: int = 0
    current_streak: int = 0
    current_streak_type: str = "neutral"
    avg_duration_min: float = 0.0
    best_trade_pct: float = 0.0
    worst_trade_pct: float = 0.0
    last_24h_trades: int = 0
    last_24h_pnl_pct: float = 0.0
    trades_by_tag: Dict[str, int] = field(default_factory=dict)
    pnl_by_tag: Dict[str, float] = field(default_factory=dict)


class MetricsCollector:
    def __init__(self):
        self._trades: List[TradeRecord] = []
        self._daily_pnl: Dict[str, float] = {}
        self._hourly_pnl: Dict[str, float] = {}

    def record_trade(self, trade: TradeRecord):
        self._trades.append(trade)
        day_key = trade.exit_time.strftime("%Y-%m-%d")
        self._daily_pnl[day_key] = self._daily_pnl.get(day_key, 0.0) + trade.pnl_pct
        hour_key = trade.exit_time.strftime("%Y-%m-%d-%H")
        self._hourly_pnl[hour_key] = self._hourly_pnl.get(hour_key, 0.0) + trade.pnl_pct
        logger.info(f"Trade recorded: {trade.pair} {trade.side} {trade.pnl_pct:+.2f}% ({trade.exit_reason})")

    def snapshot(self, hours_back: int = 24) -> MetricsSnapshot:
        s = MetricsSnapshot()
        if not self._trades:
            return s
        s.total_trades = len(self._trades)
        pnls = np.array([t.pnl_pct for t in self._trades])
        wins = pnls[pnls > 0]
        losses = pnls[pnls < 0]
        s.wins = len(wins)
        s.losses = len(losses)
        s.win_rate = s.wins / s.total_trades if s.total_trades > 0 else 0.0
        s.total_pnl_pct = float(np.sum(pnls))
        s.avg_win_pct = float(np.mean(wins)) if len(wins) > 0 else 0.0
        s.avg_loss_pct = float(np.mean(losses)) if len(losses) > 0 else 0.0
        total_gain = float(np.sum(wins)) if len(wins) > 0 else 0.0
        total_loss = abs(float(np.sum(losses))) if len(losses) > 0 else 1.0
        s.profit_factor = total_gain / total_loss if total_loss > 0 else float("inf")
        if len(pnls) > 1 and float(np.std(pnls)) > 0:
            s.sharpe_ratio = float(np.mean(pnls) / np.std(pnls)) * np.sqrt(365 * 24 * 12)
        streak = 0
        streak_type = "neutral"
        max_win_streak = 0
        max_loss_streak = 0
        for t in reversed(self._trades):
            if streak == 0:
                streak_type = "win" if t.pnl_pct > 0 else "loss"
                streak = 1
            elif (t.pnl_pct > 0 and streak_type == "win") or (t.pnl_pct < 0 and streak_type == "loss"):
                streak += 1
            else:
                break
        s.current_streak = streak
        s.current_streak_type = streak_type
        temp_streak = 0
        temp_type = "neutral"
        for t in self._trades:
            if temp_streak == 0:
                temp_type = "win" if t.pnl_pct > 0 else "loss"
                temp_streak = 1
            elif (t.pnl_pct > 0 and temp_type == "win") or (t.pnl_pct < 0 and temp_type == "loss"):
                temp_streak += 1
            else:
                if temp_type == "win":
                    max_win_streak = max(max_win_streak, temp_streak)
                else:
                    max_loss_streak = max(max_loss_streak, temp_streak)
                temp_type = "win" if t.pnl_pct > 0 else "loss"
                temp_streak = 1
        if temp_type == "win":
            max_win_streak = max(max_win_streak, temp_streak)
        else:
            max_loss_streak = max(max_loss_streak, temp_streak)
        s.max_consecutive_wins = max_win_streak
        s.max_consecutive_losses = max_loss_streak
        durations = [t.duration_min for t in self._trades]
        s.avg_duration_min = float(np.mean(durations)) if durations else 0.0
        s.best_trade_pct = float(np.max(pnls)) if len(pnls) > 0 else 0.0
        s.worst_trade_pct = float(np.min(pnls)) if len(pnls) > 0 else 0.0
        cutoff = datetime.now() - timedelta(hours=hours_back)
        recent = [t for t in self._trades if t.exit_time >= cutoff]
        s.last_24h_trades = len(recent)
        s.last_24h_pnl_pct = float(np.sum([t.pnl_pct for t in recent])) if recent else 0.0
        tag_counts: Dict[str, int] = {}
        tag_pnl: Dict[str, float] = {}
        for t in self._trades:
            tag = t.tag or "unknown"
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
            tag_pnl[tag] = tag_pnl.get(tag, 0.0) + t.pnl_pct
        s.trades_by_tag = tag_counts
        s.pnl_by_tag = tag_pnl
        return s

    def to_dict(self, hours_back: int = 24) -> dict:
        s = self.snapshot(hours_back)
        return {
            "total_trades": s.total_trades,
            "wins": s.wins,
            "losses": s.losses,
            "win_rate": round(s.win_rate, 4),
            "total_pnl_pct": round(s.total_pnl_pct, 2),
            "avg_win_pct": round(s.avg_win_pct, 2),
            "avg_loss_pct": round(s.avg_loss_pct, 2),
            "profit_factor": round(s.profit_factor, 2),
            "sharpe_ratio": round(s.sharpe_ratio, 2),
            "max_consecutive_wins": s.max_consecutive_wins,
            "max_consecutive_losses": s.max_consecutive_losses,
            "current_streak": s.current_streak,
            "current_streak_type": s.current_streak_type,
            "avg_duration_min": round(s.avg_duration_min, 1),
            "best_trade_pct": round(s.best_trade_pct, 2),
            "worst_trade_pct": round(s.worst_trade_pct, 2),
            "last_24h_trades": s.last_24h_trades,
            "last_24h_pnl_pct": round(s.last_24h_pnl_pct, 2),
            "trades_by_tag": s.trades_by_tag,
            "pnl_by_tag": {k: round(v, 2) for k, v in s.pnl_by_tag.items()},
        }
