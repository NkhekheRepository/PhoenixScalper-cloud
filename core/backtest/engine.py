import logging
import numpy as np
import pandas as pd
from datetime import datetime
from typing import List, Optional, Dict, Callable
from dataclasses import dataclass, field

from core.regime.volatility_detector import VolatilityDetector
from core.regime.trend_detector import TrendDetector
from core.regime.consensus_engine import RegimeConsensus, RegimeSignal
from core.risk.risk_orchestrator import RiskOrchestrator

logger = logging.getLogger(__name__)


@dataclass
class BacktestTrade:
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
    exit_reason: str = ""
    tag: str = ""


@dataclass
class BacktestResult:
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    win_rate: float = 0.0
    total_pnl_pct: float = 0.0
    total_pnl_absolute: float = 0.0
    max_drawdown_pct: float = 0.0
    sharpe_ratio: float = 0.0
    profit_factor: float = 0.0
    avg_win_pct: float = 0.0
    avg_loss_pct: float = 0.0
    avg_duration_min: float = 0.0
    trades: List[BacktestTrade] = field(default_factory=list)
    equity_curve: List[float] = field(default_factory=list)
    regime_log: List[dict] = field(default_factory=list)
    start_capital: float = 1000.0
    end_capital: float = 1000.0

    def summary(self) -> dict:
        return {
            "total_trades": self.total_trades,
            "wins": self.wins,
            "losses": self.losses,
            "win_rate": round(self.win_rate, 4),
            "total_pnl_pct": round(self.total_pnl_pct, 2),
            "total_pnl_absolute": round(self.total_pnl_absolute, 2),
            "max_drawdown_pct": round(self.max_drawdown_pct, 4),
            "sharpe_ratio": round(self.sharpe_ratio, 2),
            "profit_factor": round(self.profit_factor, 2),
            "avg_win_pct": round(self.avg_win_pct, 2),
            "avg_loss_pct": round(self.avg_loss_pct, 2),
            "avg_duration_min": round(self.avg_duration_min, 1),
            "start_capital": round(self.start_capital, 2),
            "end_capital": round(self.end_capital, 2),
            "return_pct": round((self.end_capital - self.start_capital) / self.start_capital * 100, 2),
        }


class BacktestEngine:
    def __init__(self, initial_capital: float = 1000.0, maker_fee: float = 0.0002,
                 taker_fee: float = 0.0004, leverage: float = 5.0):
        self.initial_capital = initial_capital
        self.maker_fee = maker_fee
        self.taker_fee = taker_fee
        self.leverage = leverage
        self._risk = RiskOrchestrator(initial_capital=initial_capital)
        self._regime_consensus = RegimeConsensus()
        self._vol_detector = VolatilityDetector()
        self._trend_detector = TrendDetector()

    def run(
        self,
        dataframe: pd.DataFrame,
        evaluate_fn: Callable,
        pair: str = "BTC/USDT",
        warmup_rows: int = 100,
    ) -> BacktestResult:
        result = BacktestResult(start_capital=self.initial_capital)
        df = dataframe.copy()
        n = len(df)
        equity = self.initial_capital
        peak_equity = equity
        trades: List[BacktestTrade] = []
        for i in range(warmup_rows, n):
            row = df.iloc[i]
            regime = self._get_regime_at(df, i)
            close_arr = df['close'].values[:i+1]
            high_arr = df['high'].values[:i+1]
            low_arr = df['low'].values[:i+1]
            vol_arr = df['volume'].values[:i+1] if 'volume' in df else np.ones(i+1)
            equity = self._check_sl_tp(row, trades, equity, result)
            open_trades = [t for t in trades if t.exit_time is None]

            if len(open_trades) < 5:
                position_info = {"side": open_trades[0].side, "pnl_pct": 0.0} if open_trades else None
                signal = evaluate_fn(
                    close=close_arr, high=high_arr, low=low_arr, volume=vol_arr,
                    idx=-1, regime_signal=regime.to_dict(), position=position_info,
                )
                if signal.is_entry():
                    check = self._risk.pre_entry_check(
                        pair=pair, side=signal.action,
                        wallet_balance=equity, positions=[],
                        regime_mode=regime.recommended_mode,
                    )
                    if check.can_trade:
                        entry_price = row['close']
                        sl_price = entry_price * (1 - signal.stop_loss_pct) if signal.action == "long" else entry_price * (1 + signal.stop_loss_pct)
                        tp_price = entry_price * (1 + signal.take_profit_pct) if signal.action == "long" else entry_price * (1 - signal.take_profit_pct)
                        trade = BacktestTrade(
                            pair=pair,
                            side="LONG" if signal.action == "long" else "SHORT",
                            entry_time=df.index[i],
                            entry_price=entry_price,
                            size=signal.size_pct,
                            leverage=self.leverage,
                            tag=signal.reason,
                        )
                        trade._sl = sl_price
                        trade._tp = tp_price
                        trades.append(trade)
                if signal.is_exit():
                    for t in trades:
                        if t.exit_time is None:
                            equity = self._close_trade(t, row['close'], df.index[i], signal.reason, equity, result)
            peak_equity = max(peak_equity, equity)
            dd = (peak_equity - equity) / peak_equity
            result.max_drawdown_pct = max(result.max_drawdown_pct, dd)
            result.equity_curve.append(equity)
            if i % 100 == 0:
                result.regime_log.append({"idx": i, "regime": regime.consolidated_regime, "equity": equity})
        result.trades = trades
        result.end_capital = equity
        self._compute_result_stats(result)
        return result

    def _check_sl_tp(self, row, trades, equity, result) -> float:
        for t in trades:
            if t.exit_time is not None:
                continue
            sl = getattr(t, '_sl', 0.0)
            tp = getattr(t, '_tp', 0.0)
            if t.side == "LONG":
                if sl > 0 and row['low'] <= sl:
                    equity = self._close_trade(t, sl, row.name, "stop_loss", equity, result)
                elif tp > 0 and row['high'] >= tp:
                    equity = self._close_trade(t, tp, row.name, "take_profit", equity, result)
            else:
                if sl > 0 and row['high'] >= sl:
                    equity = self._close_trade(t, sl, row.name, "stop_loss", equity, result)
                elif tp > 0 and row['low'] <= tp:
                    equity = self._close_trade(t, tp, row.name, "take_profit", equity, result)
        return equity

    def _close_trade(self, trade, exit_price, exit_time, reason, equity, result) -> float:
        trade.exit_price = exit_price
        trade.exit_time = exit_time
        trade.exit_reason = reason
        price_change = (exit_price - trade.entry_price) / trade.entry_price
        if trade.side == "SHORT":
            price_change = -price_change
        trade.pnl_pct = price_change * trade.leverage * 100
        trade.pnl_absolute = equity * trade.size * trade.pnl_pct / 100
        fee = abs(trade.pnl_absolute) * self.taker_fee
        trade.pnl_absolute -= fee
        return equity + trade.pnl_absolute

    def _get_regime_at(self, df: pd.DataFrame, idx: int) -> RegimeSignal:
        close = df['close'].values[:idx+1]
        high = df['high'].values[:idx+1]
        low = df['low'].values[:idx+1]
        vol_features = self._vol_detector.compute(high, low, close)
        trend_features = self._trend_detector.compute(close, high, low)
        consolidated = self._trend_detector.consolidate(trend_features)
        n = len(close)
        hmm_features = {}
        if 'hmm_regime' in df.columns:
            hmm_features = {
                'hmm_regime': df['hmm_regime'].values[:idx+1],
                'hmm_p_bull': df['hmm_p_bull'].values[:idx+1],
                'hmm_p_range': df['hmm_p_range'].values[:idx+1],
                'hmm_p_bear': df['hmm_p_bear'].values[:idx+1],
                'hmm_regime_stability': df['hmm_regime_stability'].values[:idx+1],
                'hmm_transition_risk': df['hmm_transition_risk'].values[:idx+1],
            }
        else:
            hmm_features = {
                'hmm_regime': np.full(n, 1), 'hmm_p_bull': np.full(n, 0.33),
                'hmm_p_range': np.full(n, 0.34), 'hmm_p_bear': np.full(n, 0.33),
                'hmm_regime_stability': np.full(n, 0.5), 'hmm_transition_risk': np.full(n, 0.3),
            }
        return self._regime_consensus.compute(
            hmm_features=hmm_features,
            trend_features={k: v[:n] for k, v in {**trend_features, **consolidated}.items()},
            vol_features={k: v[:n] for k, v in vol_features.items()},
            idx=-1,
        )

    def _compute_result_stats(self, result: BacktestResult):
        closed = [t for t in result.trades if t.exit_time is not None]
        result.total_trades = len(closed)
        pnls = [t.pnl_pct for t in closed]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]
        result.wins = len(wins)
        result.losses = len(losses)
        result.win_rate = result.wins / result.total_trades if result.total_trades > 0 else 0.0
        result.total_pnl_pct = sum(pnls)
        result.avg_win_pct = float(np.mean(wins)) if wins else 0.0
        result.avg_loss_pct = float(np.mean(losses)) if losses else 0.0
        total_gain = sum(wins) if wins else 0.0
        total_loss = abs(sum(losses)) if losses else 1.0
        result.profit_factor = total_gain / total_loss if total_loss > 0 else float("inf")
        if len(pnls) > 1 and np.std(pnls) > 0:
            result.sharpe_ratio = float(np.mean(pnls) / np.std(pnls)) * np.sqrt(365 * 24 * 12)
        durations = [(t.exit_time - t.entry_time).total_seconds() / 60 for t in closed if t.exit_time and t.entry_time]
        result.avg_duration_min = float(np.mean(durations)) if durations else 0.0
