from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np
import pandas as pd

from config import Settings


@dataclass
class Setup:
    symbol: str
    score: int
    signals: Dict[str, bool]
    daily_confirmed: bool
    entry_low: float
    entry_high: float
    stop: float
    target1: float
    target2: float
    shares: int
    max_risk: float
    rr1: float
    timestamp: pd.Timestamp
    explanation: str
    leverage: float = 1.0
    notional: float = 0.0


def indicators(df: pd.DataFrame, swing_lookback: int = 10) -> pd.DataFrame:
    d = df.copy()
    close = d["close"]
    d["ema20"] = close.ewm(span=20, adjust=False).mean()
    d["ema50"] = close.ewm(span=50, adjust=False).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    # A zero average loss is a valid RSI=100 condition, not missing data.
    d["rsi"] = 100 - 100 / (1 + gain / loss)
    ema12, ema26 = close.ewm(span=12, adjust=False).mean(), close.ewm(span=26, adjust=False).mean()
    d["macd"] = ema12 - ema26
    d["macd_signal"] = d["macd"].ewm(span=9, adjust=False).mean()
    d["macd_hist"] = d["macd"] - d["macd_signal"]
    d["bb_mid"] = close.rolling(20).mean()
    std = close.rolling(20).std(ddof=0)
    d["bb_upper"], d["bb_lower"] = d["bb_mid"] + 2 * std, d["bb_mid"] - 2 * std
    d["vol20"] = d["volume"].rolling(20).mean()
    previous = close.shift(1)
    true_range = pd.concat((d["high"] - d["low"], (d["high"] - previous).abs(),
                            (d["low"] - previous).abs()), axis=1).max(axis=1)
    d["atr14"] = true_range.ewm(alpha=1 / 14, adjust=False).mean()
    d["swing_low"] = d["low"].shift(1).rolling(swing_lookback).min()
    return d


def signal_values(current: pd.Series, previous: pd.Series) -> Dict[str, bool]:
    return {
        "EMA trend": bool(current.ema20 > current.ema50 and current.close > current.ema20),
        "RSI(14)": bool(50 <= current.rsi <= 70),
        "MACD": bool(current.macd > current.macd_signal and current.macd_hist > 0
                     and current.macd_hist >= previous.macd_hist),
        "Bollinger Bands": bool(current.bb_mid < current.close < current.bb_upper),
        "Volume": bool(pd.notna(current.vol20) and current.volume >= current.vol20 * 1.05),
    }


def daily_trend_confirmed(daily: pd.DataFrame) -> bool:
    if len(daily) < 55:
        return False
    x = indicators(daily).iloc[-1]
    return bool(x.close > x.ema20 > x.ema50 and x.macd >= x.macd_signal)


def evaluate(symbol: str, hourly: pd.DataFrame, daily: pd.DataFrame, cfg: Settings) -> Optional[Setup]:
    if len(hourly) < 55 or len(daily) < 55:
        return None
    d = indicators(hourly, cfg.swing_lookback)
    x, prior = d.iloc[-1], d.iloc[-2]
    signals = signal_values(x, prior)
    score = sum(signals.values())
    confirmed = daily_trend_confirmed(daily)
    if score < cfg.min_score or not confirmed:
        return None
    entry = float(x.close)
    candidates = [entry - cfg.atr_multiplier * float(x.atr14), float(x.swing_low)]
    candidates = [v for v in candidates if np.isfinite(v) and v < entry]
    if not candidates:
        return None
    # Higher level controls risk, but reject stops so tight that normal noise is likely to trigger them.
    stop = max(candidates)
    minimum_distance = 0.5 * float(x.atr14)
    if entry - stop < minimum_distance:
        stop = entry - minimum_distance
    risk_per_share = entry - stop
    risk_budget = cfg.account_size * cfg.risk_per_trade
    buying_power = cfg.account_size * cfg.leverage
    shares = min(int(risk_budget // risk_per_share), int(buying_power // entry))
    if shares < 1:
        return None
    entry_half_width = min(0.25 * float(x.atr14), risk_per_share * 0.2)
    target1, target2 = entry + cfg.target1_r * risk_per_share, entry + cfg.target2_r * risk_per_share
    passed = ", ".join(k for k, value in signals.items() if value)
    return Setup(symbol, score, signals, confirmed, entry - entry_half_width, entry + entry_half_width,
                 stop, target1, target2, shares, shares * risk_per_share, cfg.target1_r,
                 pd.Timestamp(x.datetime), f"Daily uptrend confirmed; 1H confluence: {passed}.",
                 cfg.leverage, shares * entry)


def rank_key(setup: Setup):
    # Deterministic and deliberately simple to avoid tuning against historical profit.
    return setup.score, setup.max_risk / max(setup.shares, 1), -setup.entry_high
