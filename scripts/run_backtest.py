#!/usr/bin/env python3
"""
Backtest runner for PhoenixScalper strategies using the core/backtest engine.

Usage:
    python scripts/run_backtest.py --strategy V3 --pair BTC/USDT --days 30
    python scripts/run_backtest.py --sweep --param atr_multiplier 1.5,2.0,2.5
"""
import argparse
import json
import sys
import os
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("run_backtest")


def load_data(pair: str, days: int = 30, source: str = "csv") -> "pd.DataFrame":
    import pandas as pd
    data_path = os.path.join(os.path.dirname(__file__), "..", "user_data", "data")
    pair_clean = pair.replace("/", "_").replace(":", "_")
    csv_path = os.path.join(data_path, f"{pair_clean}-5m-{days}d.csv")
    if os.path.exists(csv_path):
        logger.info(f"Loading data from {csv_path}")
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        required = ["open", "high", "low", "close", "volume"]
        for col in required:
            if col not in df.columns:
                df[col] = 0.0
        return df
    logger.warning(f"Data file not found: {csv_path}")
    logger.info("Generating synthetic data for demo backtest")
    return _generate_synthetic_data(days)


def _generate_synthetic_data(days: int) -> "pd.DataFrame":
    import pandas as pd
    import numpy as np
    periods = days * 288
    idx = pd.date_range(end=pd.Timestamp.now(), periods=periods, freq="5min")
    close = 60000 + np.cumsum(np.random.randn(periods) * 50)
    close = np.maximum(close, 1000)
    high = close * (1 + np.abs(np.random.randn(periods) * 0.002))
    low = close * (1 - np.abs(np.random.randn(periods) * 0.002))
    open_p = low + (high - low) * np.random.random(periods)
    volume = np.random.rand(periods) * 1000 + 100
    df = pd.DataFrame({
        "open": open_p, "high": high, "low": low,
        "close": close, "volume": volume,
    }, index=idx)
    return df


def make_evaluate_fn(strategy_name: str):
    if strategy_name.upper() == "V3":
        from core.strategies import TrendFollowingStrategy, ScalpingStrategy, MeanReversionStrategy, BreakoutStrategy
        strategies = [
            TrendFollowingStrategy(weight=1.0),
            ScalpingStrategy(weight=0.8),
            MeanReversionStrategy(weight=0.6),
            BreakoutStrategy(weight=0.7),
        ]
        def evaluate(close, high, low, volume, idx, regime_signal=None, position=None, **kwargs):
            for s in strategies:
                sig = s.evaluate(close, high, low, volume, idx, regime_signal, position)
                if sig.is_entry():
                    return sig
            return type("Empty", (), {"is_entry": lambda: False, "is_exit": lambda: False, "action": "neutral",
                                       "confidence": 0.0, "size_pct": 0.0, "stop_loss_pct": 0.0, "take_profit_pct": 0.0,
                                       "reason": ""})()
        return evaluate
    else:
        from core.strategies import TrendFollowingStrategy
        s = TrendFollowingStrategy()
        def evaluate(close, high, low, volume, idx, regime_signal=None, position=None, **kwargs):
            return s.evaluate(close, high, low, volume, idx, regime_signal, position)
        return evaluate


def main():
    parser = argparse.ArgumentParser(description="PhoenixScalper Backtest Runner")
    parser.add_argument("--strategy", choices=["V2", "V3"], default="V3")
    parser.add_argument("--pair", default="BTC/USDT")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--capital", type=float, default=1000.0)
    parser.add_argument("--leverage", type=float, default=5.0)
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--param", action="append", nargs=2, metavar=("KEY", "VALUES"))
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    df = load_data(args.pair, args.days)
    logger.info(f"Loaded {len(df)} rows of data")

    if args.sweep:
        from core.backtest import BacktestEngine, ParameterSweep
        engine = BacktestEngine(initial_capital=args.capital, leverage=args.leverage)
        sweeper = ParameterSweep(engine)
        param_grid = {}
        if args.param:
            for key, vals in args.param:
                param_grid[key] = [float(v) if "." in v else int(v) for v in vals.split(",")]
        if not param_grid:
            param_grid = {"weight": [0.5, 1.0, 1.5]}
        evaluate_fn = make_evaluate_fn(args.strategy)
        results = sweeper.run(df, evaluate_fn, param_grid=param_grid)
        best = sweeper.best(results, top_n=3)
        logger.info("=== TOP 3 RESULTS ===")
        for r in best:
            logger.info(f"  {r.params}: score={r.score:.2f}, trades={r.result.total_trades}, "
                       f"pnl={r.result.total_pnl_pct:.2f}%, sharpe={r.result.sharpe_ratio:.2f}")
        return
    else:
        from core.backtest import BacktestEngine
        engine = BacktestEngine(initial_capital=args.capital, leverage=args.leverage)
        evaluate_fn = make_evaluate_fn(args.strategy)
        result = engine.run(df, evaluate_fn, pair=args.pair)
        summary = result.summary()
        logger.info("=== BACKTEST RESULT ===")
        for k, v in summary.items():
            logger.info(f"  {k}: {v}")
        if args.output:
            os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
            with open(args.output, "w") as f:
                json.dump(summary, f, indent=2)
            logger.info(f"Results saved to {args.output}")
        return result


if __name__ == "__main__":
    main()
