#!/usr/bin/env python3
"""
Generate performance report from trade journal data.

Usage:
    python scripts/generate_report.py --input trades.json --output report.html
    python scripts/generate_report.py --journal --output report.json
"""
import argparse
import json
import sys
import os
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("generate_report")


def load_trades(path: str) -> list:
    with open(path) as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("trades", data.get("recent_trades", []))
    return []


def main():
    parser = argparse.ArgumentParser(description="PhoenixScalper Report Generator")
    parser.add_argument("--input", default=None, help="JSON trade file")
    parser.add_argument("--output", default="report.html", help="Output path")
    parser.add_argument("--format", choices=["json", "html"], default="html")
    parser.add_argument("--journal", action="store_true", help="Generate from TradeJournal in memory")
    args = parser.parse_args()

    from core.analytics import TradeJournal, ReportGenerator

    journal = TradeJournal()

    if args.input:
        trades = load_trades(args.input)
        from core.analytics.trade_journal import JournalEntry
        for t in trades:
            try:
                entry = JournalEntry(
                    trade_id=t.get("trade_id", ""),
                    pair=t.get("pair", "UNKNOWN"),
                    side=t.get("side", "LONG"),
                    entry_time=t.get("entry_time", "2025-01-01"),
                    exit_time=t.get("exit_time"),
                    entry_price=float(t.get("entry_price", 0)),
                    exit_price=float(t.get("exit_price", 0)),
                    size=float(t.get("size", 0)),
                    leverage=float(t.get("leverage", 1)),
                    pnl_pct=float(t.get("pnl_pct", 0)),
                    exit_reason=t.get("exit_reason", ""),
                    entry_tag=t.get("entry_tag", ""),
                    regime_at_entry=t.get("regime_at_entry", ""),
                    regime_at_exit=t.get("regime_at_exit", ""),
                )
                journal.record(entry)
            except (ValueError, KeyError) as e:
                logger.warning(f"Skipping trade: {e}")
        logger.info(f"Loaded {len(trades)} trades from {args.input}")

    if args.journal and not args.input:
        logger.info("Creating demo journal data")
        import random
        from datetime import datetime, timedelta
        from core.analytics.trade_journal import JournalEntry
        base = datetime.now() - timedelta(days=30)
        for i in range(100):
            side = random.choice(["LONG", "SHORT"])
            pnl = random.gauss(0.5, 2.0) if side == "LONG" else random.gauss(-0.3, 2.0)
            entry = JournalEntry(
                trade_id=f"DEMO{i:04d}",
                pair=random.choice(["BTC/USDT", "ETH/USDT", "SOL/USDT", "DOGE/USDT"]),
                side=side,
                entry_time=base + timedelta(hours=i * 6),
                exit_time=base + timedelta(hours=i * 6 + random.randint(1, 12)),
                entry_price=random.uniform(100, 60000),
                exit_price=random.uniform(100, 60000),
                size=random.uniform(0.01, 0.05),
                leverage=random.choice([3, 5, 10]),
                pnl_pct=pnl,
                exit_reason=random.choice(["take_profit", "stop_loss", "trend_exit", "regime_exit"]),
                entry_tag=random.choice(["hmm_pullback", "rsi_momentum", "momentum_breakout", "kalman_cont", "short_breakdown"]),
                regime_at_entry=random.choice(["BULL", "NEUTRAL", "BEAR", "MILD_BULL"]),
            )
            journal.record(entry)

    if not journal.get_all():
        logger.error("No trades to report. Use --input or --journal")
        return

    gen = ReportGenerator()
    report = gen.generate_json_report(journal)
    if args.format == "json":
        ext = ".json" if not args.output.endswith(".json") else ""
        gen.save_json(report, args.output + ext)
    else:
        ext = ".html" if not args.output.endswith(".html") else ""
        gen.save_html(report, args.output + ext)

    s = report["summary"]
    logger.info(f"Report: {s['total_trades']} trades, {s['win_rate']*100:.1f}% WR, {s['total_pnl_pct']:+.2f}% PnL")


if __name__ == "__main__":
    main()
