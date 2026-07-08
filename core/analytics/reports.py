import logging
import json
from datetime import datetime
from typing import Optional, Dict, Any

from core.analytics.trade_journal import TradeJournal
from core.analytics.attribution import PerformanceAttribution
from core.analytics.benchmark import BenchmarkComparison

logger = logging.getLogger(__name__)


class ReportGenerator:
    def __init__(self):
        pass

    def generate_json_report(
        self,
        journal: TradeJournal,
        benchmark: Optional[BenchmarkComparison] = None,
        benchmark_result: Optional[dict] = None,
        extra: Optional[dict] = None,
    ) -> dict:
        stats = journal.to_dict()
        entries = journal.get_all()
        attribution = PerformanceAttribution.analyze(entries)
        report = {
            "report_metadata": {
                "generated_at": datetime.now().isoformat(),
                "version": "1.0",
                "type": "performance_report",
            },
            "summary": {
                "total_trades": stats["total_trades"],
                "win_rate": stats["win_rate"],
                "total_pnl_pct": stats["total_pnl_pct"],
                "profit_factor": stats["profit_factor"],
                "avg_win": stats["avg_win"],
                "avg_loss": stats["avg_loss"],
                "largest_win": stats["largest_win"],
                "largest_loss": stats["largest_loss"],
                "avg_duration_min": stats["avg_duration_min"],
                "avg_leverage": stats["avg_leverage"],
            },
            "attribution": {
                "by_regime": attribution.by_regime,
                "by_tag": attribution.by_tag,
                "by_pair_contribution": attribution.by_pair_contribution,
                "best_regime": attribution.best_regime,
                "worst_regime": attribution.worst_regime,
                "best_tag": attribution.best_tag,
                "worst_tag": attribution.worst_tag,
            },
            "breakdown": {
                "by_pair": stats["by_pair"],
                "by_tag": stats["by_tag"],
                "by_hour": stats["by_hour"],
                "by_day": stats["by_day"],
                "by_regime": stats["by_regime"],
                "monthly_pnl": stats["monthly_pnl"],
            },
            "benchmark": benchmark_result or {},
            "recent_trades": stats["recent_trades"],
        }
        if extra:
            report["extra"] = extra
        return report

    def save_json(self, report: dict, path: str):
        with open(path, "w") as f:
            json.dump(report, f, indent=2, default=str)
        logger.info(f"Report saved to {path}")

    def generate_html_report(self, report: dict) -> str:
        s = report["summary"]
        attr = report["attribution"]
        bd = report["breakdown"]
        rows = "".join(
            f"<tr><td>{t['trade_id']}</td><td>{t['pair']}</td><td>{t['side']}</td>"
            f"<td>{t['pnl_pct']}%</td><td>{t['exit_reason']}</td><td>{t['duration_min']}m</td></tr>"
            for t in report.get("recent_trades", [])
        )
        regime_rows = "".join(
            f"<tr><td>{r}</td><td>{d['trades']}</td><td>{d['pnl']}%</td>"
            f"<td>{d['win_rate']*100:.1f}%</td><td>{d.get('contribution_pct', 0)}%</td></tr>"
            for r, d in attr.get("by_regime", {}).items()
        )
        tag_rows = "".join(
            f"<tr><td>{t}</td><td>{d['trades']}</td><td>{d['pnl']}%</td><td>{d['win_rate']*100:.1f}%</td></tr>"
            for t, d in attr.get("by_tag", {}).items()
        )
        month_rows = "".join(
            f"<tr><td>{m}</td><td>{pnl}%</td></tr>"
            for m, pnl in sorted(bd.get("monthly_pnl", {}).items())
        )
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>PhoenixScalper Performance Report</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; background: #0d1117; color: #c9d1d9; }}
h1, h2, h3 {{ color: #58a6ff; }}
table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid #30363d; }}
th {{ background: #161b22; color: #8b949e; text-transform: uppercase; font-size: 12px; }}
tr:hover {{ background: #1c2128; }}
.card {{ background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 16px; margin: 16px 0; }}
.metric {{ display: inline-block; margin: 8px 16px 8px 0; }}
.metric .value {{ font-size: 24px; font-weight: bold; }}
.metric .label {{ font-size: 12px; color: #8b949e; }}
.positive {{ color: #3fb950; }}
.negative {{ color: #f85149; }}
</style>
</head>
<body>
<h1>PhoenixScalper Performance Report</h1>
<p>Generated: {report['report_metadata']['generated_at']}</p>

<div class="card">
<h2>Summary</h2>
<div class="metric"><div class="value">{s['total_trades']}</div><div class="label">Total Trades</div></div>
<div class="metric"><div class="value">{s['win_rate']*100:.1f}%</div><div class="label">Win Rate</div></div>
<div class="metric"><div class="value" class="{'positive' if s['total_pnl_pct']>=0 else 'negative'}">{s['total_pnl_pct']:+.2f}%</div><div class="label">Total PnL</div></div>
<div class="metric"><div class="value">{s['profit_factor']:.2f}</div><div class="label">Profit Factor</div></div>
<div class="metric"><div class="value">{s['avg_duration_min']:.0f}m</div><div class="label">Avg Duration</div></div>
<div class="metric"><div class="value">{s['avg_leverage']:.1f}x</div><div class="label">Avg Leverage</div></div>
</div>

<div class="card">
<h2>Attribution by Regime</h2>
<table><tr><th>Regime</th><th>Trades</th><th>PnL</th><th>Win Rate</th><th>Contribution</th></tr>{regime_rows}</table>
</div>

<div class="card">
<h2>Attribution by Signal Type</h2>
<table><tr><th>Tag</th><th>Trades</th><th>PnL</th><th>Win Rate</th></tr>{tag_rows}</table>
</div>

<div class="card">
<h2>Monthly PnL</h2>
<table><tr><th>Month</th><th>PnL</th></tr>{month_rows}</table>
</div>

<div class="card">
<h2>Recent Trades</h2>
<table><tr><th>ID</th><th>Pair</th><th>Side</th><th>PnL</th><th>Reason</th><th>Duration</th></tr>{rows}</table>
</div>
</body>
</html>"""
        return html

    def save_html(self, report: dict, path: str):
        html = self.generate_html_report(report)
        with open(path, "w") as f:
            f.write(html)
        logger.info(f"HTML report saved to {path}")
