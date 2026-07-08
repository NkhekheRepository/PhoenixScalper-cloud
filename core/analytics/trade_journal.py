import logging
import numpy as np
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class JournalEntry:
    trade_id: str
    pair: str
    side: str
    entry_time: datetime
    exit_time: Optional[datetime] = None
    entry_price: float = 0.0
    exit_price: float = 0.0
    size: float = 0.0
    leverage: float = 1.0
    pnl_pct: float = 0.0
    pnl_absolute: float = 0.0
    fee_paid: float = 0.0
    exit_reason: str = ""
    entry_tag: str = ""
    regime_at_entry: str = ""
    regime_at_exit: str = ""
    volatility_at_entry: float = 0.0
    duration_min: float = 0.0
    notes: str = ""

    def roe(self) -> float:
        return self.pnl_pct

    def is_winner(self) -> bool:
        return self.pnl_pct > 0


@dataclass
class JournalStats:
    total_trades: int = 0
    winners: int = 0
    losers: int = 0
    win_rate: float = 0.0
    total_pnl_pct: float = 0.0
    total_fees: float = 0.0
    gross_profit: float = 0.0
    gross_loss: float = 0.0
    profit_factor: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    avg_duration_min: float = 0.0
    med_duration_min: float = 0.0
    avg_leverage: float = 0.0
    by_pair: Dict[str, dict] = field(default_factory=dict)
    by_tag: Dict[str, dict] = field(default_factory=dict)
    by_hour: Dict[int, dict] = field(default_factory=dict)
    by_day: Dict[str, dict] = field(default_factory=dict)
    by_regime: Dict[str, dict] = field(default_factory=dict)
    monthly_pnl: Dict[str, float] = field(default_factory=dict)


class TradeJournal:
    def __init__(self):
        self._entries: List[JournalEntry] = []
        self._next_id: int = 1

    def record(self, entry: JournalEntry) -> JournalEntry:
        if not entry.trade_id:
            entry.trade_id = f"T{self._next_id:06d}"
            self._next_id += 1
        if entry.exit_time and entry.entry_time:
            entry.duration_min = (entry.exit_time - entry.entry_time).total_seconds() / 60.0
        self._entries.append(entry)
        return entry

    def get_recent(self, n: int = 50) -> List[JournalEntry]:
        return self._entries[-n:]

    def get_all(self) -> List[JournalEntry]:
        return list(self._entries)

    def stats(self) -> JournalStats:
        s = JournalStats()
        s.total_trades = len(self._entries)
        if not self._entries:
            return s
        pnls = np.array([e.pnl_pct for e in self._entries])
        fees = np.array([e.fee_paid for e in self._entries])
        durations = np.array([e.duration_min for e in self._entries])
        leverages = np.array([e.leverage for e in self._entries])
        winners = pnls[pnls > 0]
        losers = pnls[pnls < 0]
        s.winners = len(winners)
        s.losers = len(losers)
        s.win_rate = s.winners / s.total_trades if s.total_trades > 0 else 0.0
        s.total_pnl_pct = float(np.sum(pnls))
        s.total_fees = float(np.sum(fees))
        s.gross_profit = float(np.sum(winners)) if len(winners) > 0 else 0.0
        s.gross_loss = abs(float(np.sum(losers))) if len(losers) > 0 else 0.0
        s.profit_factor = s.gross_profit / s.gross_loss if s.gross_loss > 0 else float("inf")
        s.avg_win = float(np.mean(winners)) if len(winners) > 0 else 0.0
        s.avg_loss = float(np.mean(losers)) if len(losers) > 0 else 0.0
        s.largest_win = float(np.max(winners)) if len(winners) > 0 else 0.0
        s.largest_loss = float(np.min(losers)) if len(losers) > 0 else 0.0
        s.avg_duration_min = float(np.mean(durations)) if len(durations) > 0 else 0.0
        s.med_duration_min = float(np.median(durations)) if len(durations) > 0 else 0.0
        s.avg_leverage = float(np.mean(leverages)) if len(leverages) > 0 else 0.0
        pair_map: Dict[str, list] = {}
        tag_map: Dict[str, list] = {}
        hour_map: Dict[int, list] = {}
        day_map: Dict[str, list] = {}
        regime_map: Dict[str, list] = {}
        month_map: Dict[str, list] = {}
        for e in self._entries:
            pair_map.setdefault(e.pair, []).append(e.pnl_pct)
            tag_map.setdefault(e.entry_tag or "unknown", []).append(e.pnl_pct)
            if e.entry_time:
                hour_map.setdefault(e.entry_time.hour, []).append(e.pnl_pct)
                day_map.setdefault(e.entry_time.strftime("%A"), []).append(e.pnl_pct)
                month_map.setdefault(e.entry_time.strftime("%Y-%m"), []).append(e.pnl_pct)
            regime_map.setdefault(e.regime_at_entry or "unknown", []).append(e.pnl_pct)
        for k, v in pair_map.items():
            arr = np.array(v)
            wins = arr[arr > 0]
            s.by_pair[k] = {"trades": len(v), "pnl": round(float(np.sum(v)), 2), "win_rate": round(len(wins) / len(v), 4) if v else 0.0}
        for k, v in tag_map.items():
            arr = np.array(v)
            wins = arr[arr > 0]
            s.by_tag[k] = {"trades": len(v), "pnl": round(float(np.sum(v)), 2), "win_rate": round(len(wins) / len(v), 4) if v else 0.0}
        for k, v in hour_map.items():
            arr = np.array(v)
            s.by_hour[k] = {"trades": len(v), "pnl": round(float(np.sum(v)), 2)}
        for k, v in day_map.items():
            arr = np.array(v)
            s.by_day[k] = {"trades": len(v), "pnl": round(float(np.sum(v)), 2)}
        for k, v in regime_map.items():
            arr = np.array(v)
            wins = arr[arr > 0]
            s.by_regime[k] = {"trades": len(v), "pnl": round(float(np.sum(v)), 2), "win_rate": round(len(wins) / len(v), 4) if v else 0.0}
        for k, v in month_map.items():
            s.monthly_pnl[k] = round(float(np.sum(np.array(v))), 2)
        return s

    def to_dict(self) -> dict:
        s = self.stats()
        base = {
            "total_trades": s.total_trades,
            "winners": s.winners,
            "losers": s.losers,
            "win_rate": round(s.win_rate, 4),
            "total_pnl_pct": round(s.total_pnl_pct, 2),
            "total_fees": round(s.total_fees, 2),
            "gross_profit": round(s.gross_profit, 2),
            "gross_loss": round(s.gross_loss, 2),
            "profit_factor": round(s.profit_factor, 2),
            "avg_win": round(s.avg_win, 2),
            "avg_loss": round(s.avg_loss, 2),
            "largest_win": round(s.largest_win, 2),
            "largest_loss": round(s.largest_loss, 2),
            "avg_duration_min": round(s.avg_duration_min, 1),
            "avg_leverage": round(s.avg_leverage, 1),
            "by_pair": s.by_pair,
            "by_tag": s.by_tag,
            "by_hour": {str(k): v for k, v in s.by_hour.items()},
            "by_day": s.by_day,
            "by_regime": s.by_regime,
            "monthly_pnl": s.monthly_pnl,
            "recent_trades": [
                {"trade_id": e.trade_id, "pair": e.pair, "side": e.side,
                 "pnl_pct": round(e.pnl_pct, 2), "exit_reason": e.exit_reason,
                 "duration_min": round(e.duration_min, 1)}
                for e in self._entries[-20:]
            ],
        }
        return base
