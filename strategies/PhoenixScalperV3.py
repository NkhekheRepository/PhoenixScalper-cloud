import talib.abstract as ta
from datetime import datetime
from freqtrade.strategy import IStrategy, IntParameter, DecimalParameter
from pandas import DataFrame
from functools import reduce
import numpy as np
import logging
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

logger = logging.getLogger(__name__)


class PhoenixScalperV3(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "5m"
    startup_candle_count = 100
    process_only_new_candles = True
    can_short = True
    position_adjustment_enable = False

    minimal_roi = {}

    stoploss = -0.12
    use_custom_stoploss = True

    trailing_stop = False

    max_open_trades = 5

    max_consecutive_losses = 5

    buy_params = {
        "ema_fast": 7,
        "ema_slow": 21,
        "rsi_period": 5,
        "rsi_oversold": 38,
        "adx_threshold": 15,
        "volume_factor": 1.0,
        "short_lookback": 14,
        "short_volume_mult": 1.0,
        "short_adx_mult": 1.0,
        "short_rsi_threshold": 47,
        "sl_min": 0.002,
        "sl_max": 0.004,
        "grace_period": 10,
    }

    sell_params = {
        "rsi_overbought": 74,
        "hmm_default_target": 0.421,
        "hmm_range_target": 0.415,
        "hmm_bull_target": 0.732,
    }

    ema_fast = IntParameter(5, 10, default=7, space="buy")
    ema_slow = IntParameter(12, 22, default=15, space="buy")
    rsi_period = IntParameter(5, 10, default=7, space="buy")
    rsi_oversold = IntParameter(25, 40, default=30, space="buy")
    rsi_overbought = IntParameter(68, 78, default=72, space="sell")
    adx_threshold = IntParameter(15, 25, default=20, space="buy")
    volume_factor = DecimalParameter(1.0, 2.0, default=1.2, space="buy")

    atr_sl_mult = DecimalParameter(0.5, 1.2, default=0.7, space="buy")
    short_lookback = IntParameter(7, 15, default=10, space="buy")
    short_volume_mult = DecimalParameter(1.5, 3.0, default=2.0, space="buy")
    short_adx_mult = DecimalParameter(1.0, 1.5, default=1.3, space="buy")
    short_rsi_threshold = IntParameter(35, 55, default=45, space="buy")
    sl_min = DecimalParameter(0.0015, 0.0035, default=0.0020, space="buy")
    sl_max = DecimalParameter(0.0030, 0.0050, default=0.0040, space="buy")
    grace_period = IntParameter(3, 10, default=5, space="buy")
    hmm_default_target = DecimalParameter(0.35, 0.80, default=0.55, space="sell")
    hmm_range_target = DecimalParameter(0.25, 0.55, default=0.35, space="sell")
    hmm_bull_target = DecimalParameter(0.50, 1.20, default=0.80, space="sell")

    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self._consecutive_losses = 0
        self._current_trading_day = None
        self._hmm_last_train = {}
        self._kalman_last_train = {}
        self._risk = None
        self._metrics = None
        self._alerts = None
        self._health = None
        self._dashboard = None
        self._healer = None
        self._notify = None
        self._last_regime = {}
        self._last_entry_time = None
        self._entries_this_cycle = 0

    @property
    def risk(self):
        if self._risk is None:
            from core.risk.risk_orchestrator import RiskOrchestrator
            cap = self.wallets.get_total_stake_amount() if hasattr(self, 'wallets') else 1000.0
            self._risk = RiskOrchestrator(initial_capital=cap)
        return self._risk

    @property
    def metrics(self):
        if self._metrics is None:
            from core.monitoring.metrics_collector import MetricsCollector
            self._metrics = MetricsCollector()
        return self._metrics

    @property
    def alerts(self):
        if self._alerts is None:
            from core.monitoring.alert_manager import AlertManager
            self._alerts = AlertManager(telegram_sender=lambda msg: self.dp.send_msg(msg) if hasattr(self, 'dp') else None)
        return self._alerts

    @property
    def health(self):
        if self._health is None:
            from core.monitoring.health_checker import HealthChecker
            self._health = HealthChecker()
        return self._health

    @property
    def dashboard(self):
        if self._dashboard is None:
            from core.monitoring.dashboard_data import DashboardDataProvider
            self._dashboard = DashboardDataProvider()
        return self._dashboard

    @property
    def healer(self):
        if self._healer is None:
            from core.recovery.self_healer import SelfHealer
            self._healer = SelfHealer()
            self._healer.set_send_alert_fn(
                lambda sev, title, msg: self.alerts.send_alert(sev, title, msg, category="recovery")
            )
            self._healer.set_close_trade_fn(
                lambda pair, side: self.wallets.close_trade(pair, side) if hasattr(self.wallets, 'close_trade') else None
            )
        return self._healer

    @property
    def notify(self):
        if self._notify is None:
            from core.notification.dispatcher import NotificationDispatcher
            self._notify = NotificationDispatcher(
                telegram_sender=lambda msg: self.dp.send_msg(msg, always_send=True),
                alerts=self.alerts,
                metrics=self.metrics,
                health=self.health,
                risk=self.risk,
                version="V3",
            )
        return self._notify

    _hmm_cache = {}
    _kalman_cache = {}

    protections = []

    def informative_pairs(self):
        pairs = self.dp.current_whitelist()
        result = [(p, '15m') for p in pairs]
        result.append(("BTC/USDT:USDT", "1d"))
        return result

    def _align_array(self, values: np.ndarray, target_len: int) -> np.ndarray:
        if len(values) == target_len:
            return values
        if len(values) < target_len:
            padded = np.full(target_len, np.nan)
            padded[:len(values)] = values
            if len(values) > 0:
                padded[len(values):] = values[-1]
            return padded
        return values[-target_len:]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        for period in range(5, 11):
            dataframe[f"rsi_{period}"] = ta.RSI(dataframe, timeperiod=period)
        dataframe["rsi_14"] = ta.RSI(dataframe, timeperiod=14)

        for period in list(range(5, 23)) + [50, 200]:
            dataframe[f"ema_{period}"] = ta.EMA(dataframe, timeperiod=period)

        dataframe["adx"] = ta.ADX(dataframe, timeperiod=14)
        dataframe["plus_di"] = ta.PLUS_DI(dataframe, timeperiod=14)
        dataframe["minus_di"] = ta.MINUS_DI(dataframe, timeperiod=14)

        macd = ta.MACD(dataframe, fastperiod=8, slowperiod=17, signalperiod=5)
        dataframe["macd"] = macd["macd"]
        dataframe["macdsignal"] = macd["macdsignal"]
        dataframe["macdhist"] = macd["macdhist"]

        bb = ta.BBANDS(dataframe, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        dataframe["bb_upper"] = bb["upperband"]
        dataframe["bb_middle"] = bb["middleband"]
        dataframe["bb_lower"] = bb["lowerband"]
        dataframe["bb_width"] = (dataframe["bb_upper"] - dataframe["bb_lower"]) / (dataframe["bb_middle"] + 1e-10)
        dataframe["bb_width_sma"] = ta.SMA(dataframe["bb_width"], timeperiod=20)

        dataframe["volume_ema"] = ta.EMA(dataframe["volume"], timeperiod=10)
        dataframe["volume_ratio"] = dataframe["volume"] / (dataframe["volume_ema"] + 1e-10)
        dataframe["vwap"] = (dataframe["close"] * dataframe["volume"]).rolling(20).sum() / dataframe["volume"].rolling(20).sum()

        dataframe["obv"] = ta.OBV(dataframe)
        dataframe["obv_ema"] = ta.EMA(dataframe["obv"], timeperiod=10)

        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
        dataframe["atr_pct"] = dataframe["atr"] / (dataframe["close"] + 1e-10)

        pair_key = metadata.get('pair', 'default')
        current_time = datetime.now()

        try:
            last_kalman = self._kalman_last_train.get(pair_key, datetime.min)
            kalman_stale = (current_time - last_kalman).total_seconds() > 86400

            if kalman_stale or pair_key not in self._kalman_cache:
                from ml.kalman_filter import compute_kalman_features
                kf_features = compute_kalman_features(
                    dataframe['close'].values,
                    dataframe['atr_pct'].values,
                    dataframe['volume_ratio'].values
                )
                self._kalman_cache[pair_key] = kf_features
                self._kalman_last_train[pair_key] = current_time
            else:
                kf_features = self._kalman_cache[pair_key]
            idx_len = len(dataframe)
            for col, values in kf_features.items():
                aligned = self._align_array(values, idx_len)
                dataframe[col] = aligned
        except Exception as e:
            logger.warning(f"Kalman: {e}")
            if pair_key in self._kalman_cache:
                kf_features = self._kalman_cache[pair_key]
                idx_len = len(dataframe)
                for col, values in kf_features.items():
                    aligned = self._align_array(values, idx_len)
                    dataframe[col] = aligned
            else:
                for col in ['kf_price','kf_trend','kf_prediction','kf_confidence',
                           'kf_direction','kf_innovation','kf_S','kf_price_momentum',
                           'kf_trend_acceleration','kf_prediction_error','kf_regime_score',
                           'kf_vol_of_trend','kf_atr_ratio']:
                    if col not in dataframe.columns:
                        dataframe[col] = 0.0

        try:
            last_hmm = self._hmm_last_train.get(pair_key, datetime.min)
            hmm_stale = (current_time - last_hmm).total_seconds() > 86400

            if hmm_stale or pair_key not in self._hmm_cache:
                from ml.hmm_regime_v3 import compute_hmm_features
                returns = np.log(dataframe['close'] / dataframe['close'].shift(1))
                vol = returns.rolling(10).std()
                volume_change = dataframe['volume_ratio'].pct_change()
                hmm_features = compute_hmm_features(returns.fillna(0), vol.fillna(0), volume_change.fillna(0))
                self._hmm_cache[pair_key] = hmm_features
                self._hmm_last_train[pair_key] = current_time
            else:
                hmm_features = self._hmm_cache[pair_key]
            idx_len = len(dataframe)
            for col, values in hmm_features.items():
                aligned = self._align_array(values, idx_len)
                dataframe[col] = aligned
        except Exception as e:
            logger.warning(f"HMM: {e}")
            if pair_key in self._hmm_cache:
                hmm_features = self._hmm_cache[pair_key]
                idx_len = len(dataframe)
                for col, values in hmm_features.items():
                    aligned = self._align_array(values, idx_len)
                    dataframe[col] = aligned
            else:
                for col, val in {
                    'hmm_regime': 1, 'hmm_p_bull': 0.5, 'hmm_p_range': 0.3,
                    'hmm_p_bear': 0.2, 'hmm_regime_stability': 0.5,
                    'hmm_transition_risk': 0.3, 'hmm_vol_regime': 1.0,
                    'hmm_trend_strength': 1.0,
                }.items():
                    if col not in dataframe.columns:
                        dataframe[col] = val

        dataframe['hmm_target'] = self._compute_hmm_target(dataframe)
        dataframe['hmm_sl_pct'] = self._compute_hmm_sl(dataframe)
        self.health.record_data_fresh()

        try:
            from core.regime.volatility_detector import VolatilityDetector
            from core.regime.trend_detector import TrendDetector
            from core.regime.consensus_engine import RegimeConsensus

            vol_detector = VolatilityDetector()
            vol_features = vol_detector.compute(
                dataframe['high'].values,
                dataframe['low'].values,
                dataframe['close'].values
            )
            for col, values in vol_features.items():
                dataframe[f'vol_{col}'] = self._align_array(values, len(dataframe))

            trend_detector = TrendDetector()
            trend_features = trend_detector.compute(
                dataframe['close'].values,
                dataframe['high'].values,
                dataframe['low'].values
            )
            for col, values in trend_features.items():
                dataframe[col] = self._align_array(values, len(dataframe))

            consolidated_trend = trend_detector.consolidate({
                k: dataframe[k].values for k in
                ['trend_direction', 'price_vs_ema50', 'price_vs_ema200', 'histogram']
            })
            for col, values in consolidated_trend.items():
                dataframe[col] = self._align_array(values, len(dataframe))

            engine = RegimeConsensus()
            n = len(dataframe)
            regime_signal = engine.compute(
                hmm_features={'hmm_regime': dataframe['hmm_regime'].values if 'hmm_regime' in dataframe else np.zeros(n),
                              'hmm_p_bull': dataframe['hmm_p_bull'].values if 'hmm_p_bull' in dataframe else np.full(n, 0.33),
                              'hmm_p_range': dataframe['hmm_p_range'].values if 'hmm_p_range' in dataframe else np.full(n, 0.34),
                              'hmm_p_bear': dataframe['hmm_p_bear'].values if 'hmm_p_bear' in dataframe else np.full(n, 0.33),
                              'hmm_regime_stability': dataframe['hmm_regime_stability'].values if 'hmm_regime_stability' in dataframe else np.full(n, 0.5),
                              'hmm_transition_risk': dataframe['hmm_transition_risk'].values if 'hmm_transition_risk' in dataframe else np.full(n, 0.3)},
                trend_features=consolidated_trend if 'consolidated_direction' in consolidated_trend else None,
                vol_features=vol_features if 'vol_regime' in vol_features else None,
                idx=-1
            )
            regime_dict = regime_signal.to_dict()
            dataframe['regime_code'] = regime_dict['code']
            dataframe['regime_label'] = regime_dict['regime']
            dataframe['regime_mode'] = regime_dict['mode']
            dataframe['regime_confidence'] = regime_dict['confidence']
        except Exception as e:
            logger.warning(f"Regime engine: {e}")
            for col in ['regime_code', 'regime_label', 'regime_mode', 'regime_confidence']:
                if col not in dataframe.columns:
                    dataframe[col] = 3 if col == 'regime_code' else ('NEUTRAL' if col == 'regime_label' else ('NORMAL' if col == 'regime_mode' else 0.5))

        if dataframe is not None and len(dataframe) > 0:
            row = dataframe.iloc[-1]
            self._last_regime = {
                "label": str(row.get('regime_label', 'NEUTRAL')),
                "code": int(row.get('regime_code', 3)),
                "mode": str(row.get('regime_mode', 'NORMAL')),
                "confidence": float(row.get('regime_confidence', 0.5)),
            }
        return dataframe

    def bot_loop_start(self, current_time: datetime, **kwargs) -> None:
        self._entries_this_cycle = 0
        try:
            wallet = self.wallets.get_total_stake_amount() if hasattr(self, 'wallets') else 0.0
            self.notify.check_runtime(current_time, wallet, self._last_regime)
        except Exception as e:
            logger.debug(f"Notification check skipped: {e}")
        try:
            trades = self.wallets.get_all_trades() if hasattr(self.wallets, 'get_all_trades') else []
            open_trades_list = [{"pair": t.get("pair", ""), "side": t.get("side", "")}
                               for t in trades if not t.get("close_date")]
            dd_info = self.risk.get_risk_summary() if self._risk else {}
            actions = self.healer.check_and_recover(
                current_capital=wallet, peak_capital=dd_info.get("peak_capital", wallet),
                consecutive_losses=self._consecutive_losses,
                active_trades=open_trades_list,
                regime_mode=self._last_regime.get("mode", "NORMAL"),
            )
            for a in actions:
                logger.info(f"Recovery: {a.action_type} - {a.reason}")
                self.alerts.send_alert(a.severity, f"Recovery: {a.action_type}", a.reason)
        except Exception as e:
            logger.debug(f"Healer check skipped: {e}")

    def _compute_hmm_target(self, dataframe: DataFrame) -> np.ndarray:
        n = len(dataframe)
        targets = np.full(n, self.hmm_default_target.value)
        bull_mask = (dataframe['hmm_p_bull'] > 0.7) & (dataframe['hmm_trend_strength'] > 1.2)
        range_mask = (dataframe['hmm_p_range'] > 0.5) | (
            (dataframe['hmm_p_bull'] < 0.3) & (dataframe['hmm_p_bear'] < 0.3)
        )
        stable_mask = dataframe['hmm_regime_stability'] < 0.3
        targets = np.where(bull_mask & stable_mask, self.hmm_bull_target.value, targets)
        targets = np.where(range_mask & stable_mask, self.hmm_range_target.value, targets)
        return targets

    def _compute_hmm_sl(self, dataframe: DataFrame) -> np.ndarray:
        atr_pct = dataframe['atr_pct'].values
        vol_regime = dataframe['hmm_vol_regime'].values
        sl_mult = self.atr_sl_mult.value * (0.8 + 0.4 * (vol_regime - 1.0))
        sl_pct = atr_pct * sl_mult
        sl_pct = np.clip(sl_pct, self.sl_min.value, self.sl_max.value)
        return sl_pct

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        rsi = f"rsi_{self.rsi_period.value}"

        conditions_pullback = [
            dataframe["low"] <= dataframe[f"ema_{self.ema_slow.value}"] * 1.005,
            dataframe["close"] > dataframe[f"ema_{self.ema_slow.value}"],
            dataframe["close"] > dataframe["open"],
            dataframe[rsi] > 35,
            dataframe[rsi] < 55,
            dataframe["volume_ratio"] > self.volume_factor.value,
            dataframe["adx"] > self.adx_threshold.value,
            dataframe["plus_di"] > dataframe["minus_di"],
            dataframe["volume"] > 0,
            dataframe["hmm_p_bull"] > dataframe["hmm_p_bear"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_pullback),
            ["enter_long", "enter_tag"]
        ] = (1, "hmm_pullback")

        conditions_rsi = [
            dataframe[rsi] > 50,
            dataframe["close"] > dataframe["open"],
            dataframe["close"] > dataframe[f"ema_{self.ema_fast.value}"],
            dataframe["volume_ratio"] > self.volume_factor.value,
            dataframe["adx"] > self.adx_threshold.value,
            dataframe["volume"] > 0,
            dataframe["hmm_p_bull"] > dataframe["hmm_p_bear"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_rsi),
            ["enter_long", "enter_tag"]
        ] = (1, "rsi_momentum")

        conditions_breakout = [
            dataframe["close"] > dataframe["high"].rolling(5).max().shift(1),
            dataframe["volume_ratio"] > self.volume_factor.value * 1.5,
            dataframe["adx"] > self.adx_threshold.value * 1.2,
            dataframe["close"] > dataframe[f"ema_{self.ema_slow.value}"],
            dataframe["volume"] > 0,
            dataframe["hmm_p_bull"] > dataframe["hmm_p_bear"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_breakout),
            ["enter_long", "enter_tag"]
        ] = (1, "momentum_breakout")

        conditions_kalman = [
            dataframe["kf_trend"] > 0,
            dataframe["kf_confidence"] > 0.6,
            dataframe["close"] > dataframe["kf_prediction"],
            dataframe["kf_trend_acceleration"] > 0,
            dataframe["close"] > dataframe[f"ema_{self.ema_fast.value}"],
            dataframe["volume_ratio"] > self.volume_factor.value,
            dataframe["volume"] > 0,
            dataframe["hmm_p_bull"] > dataframe["hmm_p_bear"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_kalman),
            ["enter_long", "enter_tag"]
        ] = (1, "kalman_cont")

        conditions_short_breakdown = [
            dataframe["close"] < dataframe["low"].rolling(self.short_lookback.value).min().shift(1),
            dataframe["volume_ratio"] > self.volume_factor.value * self.short_volume_mult.value,
            dataframe["adx"] > self.adx_threshold.value * self.short_adx_mult.value,
            dataframe["close"] < dataframe[f"ema_{self.ema_slow.value}"],
            dataframe["close"] < dataframe["open"],
            dataframe["plus_di"] < dataframe["minus_di"],
            dataframe[f"rsi_{self.rsi_period.value}"] < self.short_rsi_threshold.value,
            dataframe["volume"] > 0,
            dataframe["hmm_p_bear"] > dataframe["hmm_p_bull"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_short_breakdown),
            ["enter_short", "enter_tag"]
        ] = (1, "short_breakdown")

        conditions_short_rally = [
            dataframe["high"] >= dataframe[f"ema_{self.ema_slow.value}"] * 0.995,
            dataframe["close"] < dataframe[f"ema_{self.ema_slow.value}"],
            dataframe["close"] < dataframe["open"],
            dataframe[rsi] > 55,
            dataframe[rsi] < 75,
            dataframe["volume_ratio"] > self.volume_factor.value,
            dataframe["adx"] > self.adx_threshold.value,
            dataframe["plus_di"] < dataframe["minus_di"],
            dataframe["volume"] > 0,
            dataframe["hmm_p_bear"] > dataframe["hmm_p_bull"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_short_rally),
            ["enter_short", "enter_tag"]
        ] = (1, "short_rally_fail")

        conditions_short_bear = [
            dataframe["close"] < dataframe["open"],
            dataframe["volume_ratio"] > self.volume_factor.value * 1.3,
            dataframe["adx"] > self.adx_threshold.value * 1.1,
            dataframe["plus_di"] < dataframe["minus_di"],
            dataframe["hmm_p_bear"] > dataframe["hmm_p_bull"],
        ]
        dataframe.loc[
            reduce(lambda x, y: x & y, conditions_short_bear),
            ["enter_short", "enter_tag"]
        ] = (1, "short_bear_momentum")

        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def custom_exit(self, pair: str, trade, current_time: datetime,
                    current_rate: float, current_profit: float, **kwargs):
        if current_profit >= 0.10:
            return "mc1_tp_10pct"
        elapsed = (current_time - trade.open_date_utc).total_seconds() / 3600
        if elapsed > 3:
            return "max_hold_3h"
        return None

    def custom_stoploss(self, pair: str, trade, current_time: datetime,
                        current_rate: float, current_profit: float,
                        after_fill: bool, **kwargs) -> float:
        if after_fill:
            return -0.99
        try:
            dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
            if dataframe is not None and len(dataframe) > 0:
                base_sl = float(dataframe.iloc[-1].get('hmm_sl_pct', 0.005))
            else:
                base_sl = 0.005
        except Exception:
            base_sl = 0.005
        elapsed = (current_time - trade.open_date_utc).total_seconds() / 60
        if elapsed < 5:
            time_stop = -base_sl
        elif elapsed < 30:
            time_stop = -min(base_sl * 2, 0.01)
        else:
            time_stop = -min(base_sl * 3, 0.015)
        if current_profit > 0.02:
            trail_offset = 0.03
            if current_profit > 0.05:
                trail_offset = 0.02
            if current_profit > 0.10:
                trail_offset = 0.01
            trail_stop = -(current_profit - trail_offset)
            trail_stop = max(trail_stop, -0.005)
            return max(trail_stop, time_stop)
        return time_stop

    def leverage(self, pair: str, current_time: datetime, current_rate: float,
                 proposed_leverage: float, max_leverage: float, entry_tag: str | None,
                 side: str, **kwargs) -> float:
        wallet = self.wallets.get_total_stake_amount()
        try:
            dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
            regime = str(dataframe.iloc[-1].get('regime_mode', 'NORMAL')) if dataframe is not None and len(dataframe) > 0 else "NORMAL"
            return self.risk.compute_leverage(wallet, regime, consecutive_losses=self._consecutive_losses)
        except Exception:
            return 50.0

    def custom_stake_amount(self, pair: str, current_time: datetime, current_rate: float,
                            proposed_stake: float, min_stake: float, max_stake: float,
                            entry_tag: str | None, side: str, **kwargs) -> float:
        wallet = self.wallets.get_total_stake_amount()
        try:
            kelly_result = self.risk.kelly.compute(wallet_balance=wallet)
            return self.risk.kelly.compute_stake_amount(wallet, kelly_result, min_stake, max_stake)
        except Exception:
            return max(min_stake, min(wallet * 0.10, max_stake))

    def confirm_trade_entry(self, pair: str, order_type: str, amount: float, rate: float,
                           time_in_force: str, current_time: datetime, entry_tag: str | None,
                           side: str, **kwargs) -> bool:
        today = current_time.date()
        if self._current_trading_day != today:
            self._current_trading_day = today
            self._consecutive_losses = 0

        if self._consecutive_losses >= self.max_consecutive_losses:
            logger.info(f"Loss breaker active ({self._consecutive_losses} consecutive), rejecting {pair} {side}")
            return False

        if self._entries_this_cycle >= 3:
            logger.info(f"Entry cycle limit ({self._entries_this_cycle}) reached, rejecting {pair} {side}")
            return False

        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe is not None and len(dataframe) > 0:
            last = dataframe.iloc[-1]
            regime_code = last.get('regime_code', 3)
            regime_mode = last.get('regime_mode', 'NORMAL')

            if regime_mode == 'CAPITAL_PRESERVATION':
                logger.info(f"Regime CAPITAL_PRESERVATION, rejecting {pair} {side}")
                return False

            if regime_code in (5, 6) and side == 'long':
                logger.info(f"Regime {regime_code} rejected long {pair}")
                return False
            if regime_code in (0, 1) and side == 'short':
                logger.info(f"Regime {regime_code} rejected short {pair}")
                return False

            hmm_p_bull = last.get('hmm_p_bull', 0.5)
            hmm_p_bear = last.get('hmm_p_bear', 0.2)
            if side == 'long' and hmm_p_bear > hmm_p_bull:
                logger.info(f"HMM filter rejected long {pair}: bear={hmm_p_bear:.2f} > bull={hmm_p_bull:.2f}")
                return False
            if side == 'short' and hmm_p_bull > hmm_p_bear:
                logger.info(f"HMM filter rejected short {pair}: bull={hmm_p_bull:.2f} > bear={hmm_p_bear:.2f}")
                return False

        try:
            wallet = self.wallets.get_total_stake_amount()
            positions = []
            if hasattr(self, 'dp') and self.dp:
                all_trades = self.wallets.get_all_trades() if hasattr(self.wallets, 'get_all_trades') else []
                for t in all_trades:
                    if t.get('pair') == pair and not t.get('close_date'):
                        positions.append({'pair': t['pair'], 'side': t.get('side', side), 'size': abs(t.get('amount', 0))})
            check = self.risk.pre_entry_check(
                pair=pair, side=side, wallet_balance=wallet,
                positions=positions,
                regime_mode=str(dataframe.iloc[-1].get('regime_mode', 'NORMAL')) if dataframe is not None else "NORMAL",
                consecutive_losses=self._consecutive_losses,
                max_consecutive_losses=self.max_consecutive_losses,
            )
            if not check.can_trade:
                logger.info(f"Risk check rejected {pair} {side}: {check.reason}")
                return False
        except Exception as e:
            logger.debug(f"Risk check skipped: {e}")

        self._entries_this_cycle += 1
        self._last_entry_time = current_time
        return True

    def confirm_trade_exit(self, pair: str, trade, order_type: str, amount: float,
                           rate: float, time_in_force: str, exit_reason: str,
                           current_time: datetime, **kwargs) -> bool:
        profit_pct = ((rate - trade.open_rate) / trade.open_rate) * 100 * trade.leverage

        today = current_time.date()
        if self._current_trading_day != today:
            self._current_trading_day = today
            self._consecutive_losses = 0

        if profit_pct < 0:
            self._consecutive_losses += 1
        else:
            self._consecutive_losses = 0

        try:
            wallet = self.wallets.get_total_stake_amount()
            self.risk.on_trade_closed(pair, profit_pct / 100.0, wallet)
        except Exception as e:
            logger.debug(f"Risk update skipped: {e}")

        duration_min = (current_time - trade.open_date_utc).total_seconds() / 60
        direction = "SHORT" if trade.is_short else "LONG"

        try:
            from core.monitoring.metrics_collector import TradeRecord
            self.metrics.record_trade(TradeRecord(
                pair=pair, side=direction,
                entry_price=trade.open_rate, exit_price=rate,
                pnl_pct=profit_pct, leverage=trade.leverage,
                duration_min=duration_min, exit_reason=exit_reason,
                entry_time=trade.open_date_utc, exit_time=current_time,
                tag=exit_reason,
            ))
            self.health.record_trade()
        except Exception as e:
            logger.debug(f"Metrics recording skipped: {e}")

        try:
            if profit_pct < 0:
                self.healer.record_error("trade_loss")
            else:
                self.healer.record_success()
        except Exception as e:
            logger.debug(f"Healer update skipped: {e}")

        try:
            risk_summary = self.risk.get_risk_summary()
            dd_pct = risk_summary.get("drawdown_pct", 0.0)
        except Exception:
            dd_pct = 0.0

        try:
            snap = self.metrics.snapshot()
            win_rate = snap.win_rate
        except Exception:
            win_rate = None

        dur_str = f"{int(duration_min)}m" if duration_min < 60 else f"{duration_min/60:.1f}h"
        self.notify.send_trade_close(
            pair=pair, direction=direction, leverage=trade.leverage,
            profit_pct=profit_pct, duration_str=dur_str, exit_reason=exit_reason,
            regime_label=self._last_regime.get("label"),
            regime_confidence=self._last_regime.get("confidence"),
            drawdown_pct=dd_pct, win_rate=win_rate,
        )
        return True
