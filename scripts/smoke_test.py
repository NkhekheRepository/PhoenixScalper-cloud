#!/usr/bin/env python3
"""
Comprehensive smoke test for PhoenixScalper core modules.
Runs inside Docker where all dependencies are available.

Usage:
    docker exec phoenix-scalper python scripts/smoke_test.py
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

passed = 0
failed = 0


def test(name, fn):
    global passed, failed
    try:
        fn()
        print(f"  PASS  {name}")
        passed += 1
    except Exception as e:
        print(f"  FAIL  {name}: {e}")
        failed += 1


def main():
    print("=== PhoenixScalper Smoke Test ===\n")

    # 1. Core imports
    print("--- Core Module Imports ---")
    test("core.regime", lambda: __import__("core.regime"))
    test("core.strategies", lambda: __import__("core.strategies"))
    test("core.risk", lambda: __import__("core.risk"))
    test("core.monitoring", lambda: __import__("core.monitoring"))
    test("core.backtest", lambda: __import__("core.backtest"))
    test("core.analytics", lambda: __import__("core.analytics"))
    test("core.recovery", lambda: __import__("core.recovery"))
    test("core.deployment", lambda: __import__("core.deployment"))

    # 2. Specific class instantiations
    print("\n--- Regime Module ---")
    from core.regime import HMMDetector, VolatilityDetector, TrendDetector, RegimeConsensus
    test("HMMDetector()", lambda: HMMDetector())
    test("VolatilityDetector()", lambda: VolatilityDetector())
    test("TrendDetector()", lambda: TrendDetector())
    test("RegimeConsensus()", lambda: RegimeConsensus())

    print("\n--- Strategies Module ---")
    from core.strategies import TrendFollowingStrategy, ScalpingStrategy, MeanReversionStrategy, BreakoutStrategy, DefensiveStrategy
    test("TrendFollowingStrategy()", lambda: TrendFollowingStrategy())
    test("ScalpingStrategy()", lambda: ScalpingStrategy())
    test("MeanReversionStrategy()", lambda: MeanReversionStrategy())
    test("BreakoutStrategy()", lambda: BreakoutStrategy())
    test("DefensiveStrategy()", lambda: DefensiveStrategy())

    print("\n--- Risk Module ---")
    from core.risk import KellyPositionSizer, DrawdownController, ExposureManager, RiskOrchestrator
    test("KellyPositionSizer()", lambda: KellyPositionSizer())
    test("DrawdownController()", lambda: DrawdownController())
    test("ExposureManager()", lambda: ExposureManager())
    test("RiskOrchestrator()", lambda: RiskOrchestrator())

    print("\n--- Monitoring Module ---")
    from core.monitoring import MetricsCollector, AlertManager, HealthChecker, DashboardDataProvider
    test("MetricsCollector()", lambda: MetricsCollector())
    test("AlertManager()", lambda: AlertManager())
    test("HealthChecker()", lambda: HealthChecker())
    test("DashboardDataProvider()", lambda: DashboardDataProvider())

    print("\n--- Backtest Module ---")
    from core.backtest import BacktestEngine, ParameterSweep, ResultsAnalyzer
    test("BacktestEngine()", lambda: BacktestEngine())
    test("ResultsAnalyzer()", lambda: ResultsAnalyzer())

    print("\n--- Analytics Module ---")
    from core.analytics import TradeJournal, JournalEntry, ReportGenerator, PerformanceAttribution, BenchmarkComparison
    test("TradeJournal()", lambda: TradeJournal())
    j = TradeJournal()
    j.record(JournalEntry(pair="BTC/USDT", side="LONG", entry_time="2025-01-01", pnl_pct=1.0))
    test("JournalEntry recording", lambda: j.stats())
    test("PerformanceAttribution.analyze()", lambda: PerformanceAttribution.analyze(j.get_all()))
    test("BenchmarkComparison()", lambda: BenchmarkComparison())
    test("ReportGenerator()", lambda: ReportGenerator())

    print("\n--- Recovery Module ---")
    from core.recovery import SelfHealer, StatePersistence, CircuitBreaker, EmergencyActions
    test("SelfHealer()", lambda: SelfHealer())
    test("StatePersistence()", lambda: StatePersistence())
    cb = CircuitBreaker(name="test")
    test("CircuitBreaker()", lambda: cb)
    test("EmergencyActions()", lambda: EmergencyActions())

    print("\n--- Deployment Module ---")
    from core.deployment import ConfigValidator, DockerHelper
    test("ConfigValidator()", lambda: ConfigValidator())
    test("DockerHelper.is_installed()", lambda: DockerHelper.is_installed())

    # 3. Compute tests
    print("\n--- Indicator Computation ---")
    import numpy as np
    close = np.array([100, 101, 102, 103, 104, 105, 106, 107, 108, 109,
                      110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120])
    high = close * 1.01
    low = close * 0.99
    volume = np.ones_like(close) * 100

    vol_detector = VolatilityDetector()
    vol_out = vol_detector.compute(high, low, close)
    test("VolatilityDetector.compute()", lambda: vol_out and "vol_regime" in vol_out)

    trend_detector = TrendDetector()
    trend_out = trend_detector.compute(close, high, low)
    test("TrendDetector.compute()", lambda: trend_out and "trend_direction" in trend_out)
    consolidated = trend_detector.consolidate(trend_out)
    test("TrendDetector.consolidate()", lambda: consolidated and "consolidated_direction" in consolidated)

    hmm = HMMDetector(n_iter=5)
    returns = np.diff(np.log(close + 1e-10))
    returns = np.concatenate([[0], returns])
    vol = np.full_like(returns, 0.01)
    vol_change = np.full_like(returns, 0.0)
    features = hmm.compute_features(returns, vol, vol_change)
    test("HMMDetector.compute_features()", lambda: features and "hmm_regime" in features)

    engine = RegimeConsensus()
    signal = engine.compute(
        hmm_features=features,
        trend_features={k: v for k, v in {**trend_out, **consolidated}.items()},
        vol_features=vol_out,
        idx=-1,
    )
    test("RegimeConsensus.compute()", lambda: signal and signal.consolidated_regime != "")

    # 4. Risk computation
    print("\n--- Risk Computation ---")
    kelly = KellyPositionSizer()
    kr = kelly.compute(wallet_balance=1000)
    test("KellyPositionSizer.compute()", lambda: kr.recommended_pct > 0)

    dd = DrawdownController(initial_capital=1000)
    dd.update(950, -0.05, is_loss=True)
    test("DrawdownController.update()", lambda: dd.drawdown_pct > 0)
    test("DrawdownController.can_trade()", lambda: isinstance(dd.can_trade(), bool))

    em = ExposureManager()
    can, reason = em.can_enter("BTC/USDT", "long", 0.1, 1000)
    test("ExposureManager.can_enter()", lambda: can == True)

    orchestrator = RiskOrchestrator(initial_capital=1000)
    check = orchestrator.pre_entry_check("BTC/USDT", "long", 1000, [])
    test("RiskOrchestrator.pre_entry_check()", lambda: check.can_trade == True)

    # 5. Monitoring
    print("\n--- Monitoring ---")
    mc = MetricsCollector()
    from core.monitoring.metrics_collector import TradeRecord
    mc.record_trade(TradeRecord(
        pair="BTC/USDT", side="LONG", entry_price=100, exit_price=105,
        pnl_pct=5.0, leverage=5, duration_min=60, exit_reason="tp",
        entry_time="2025-01-01", exit_time="2025-01-01",
    ))
    snap = mc.snapshot()
    test("MetricsCollector.snapshot()", lambda: snap.total_trades == 1)

    hc = HealthChecker()
    hc.record_data_fresh()
    hc.record_trade()
    status = hc.get_status()
    test("HealthChecker.get_status()", lambda: isinstance(status.is_healthy, bool))

    # 6. Backtest
    print("\n--- Backtest ---")
    import pandas as pd
    n = 500
    idx = pd.date_range(end=pd.Timestamp.now(), periods=n, freq="5min")
    df = pd.DataFrame({
        "open": np.random.randn(n) * 10 + 100,
        "high": np.random.randn(n) * 10 + 102,
        "low": np.random.randn(n) * 10 + 98,
        "close": np.random.randn(n) * 10 + 100,
        "volume": np.random.rand(n) * 1000 + 100,
    }, index=idx)
    bt = BacktestEngine(initial_capital=1000, leverage=5)
    test("BacktestEngine.run() synthetic", lambda: bt.run(df, lambda **kw: type('S',(),{'is_entry':lambda:False,'is_exit':lambda:False,'action':'neutral','confidence':0,'size_pct':0,'stop_loss_pct':0,'take_profit_pct':0,'reason':''})()))

    # 7. Analytics reporting
    print("\n--- Reporting ---")
    rpt = ReportGenerator()
    report = rpt.generate_json_report(j)
    test("ReportGenerator.generate_json_report()", lambda: "summary" in report)
    html = rpt.generate_html_report(report)
    test("ReportGenerator.generate_html_report()", lambda: len(html) > 500)

    # Summary
    print(f"\n{'='*40}")
    print(f"Results: {passed} passed, {failed} failed out of {passed + failed} tests")
    if failed:
        print("SOME TESTS FAILED")
        sys.exit(1)
    else:
        print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
