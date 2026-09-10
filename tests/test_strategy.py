import numpy as np
import pandas as pd
from dataclasses import replace
from config import settings
from strategy import evaluate, indicators
from backtest import statistics

def bars(count=120, frequency="h"):
    close=np.linspace(100,130,count)
    volume=np.full(count,1000.0); volume[-1]=1500
    return pd.DataFrame({"datetime":pd.date_range("2025-01-01",periods=count,freq=frequency),
        "open":close-.1,"high":close+.5,"low":close-.5,"close":close,"volume":volume})

def test_indicators_have_required_columns():
    result=indicators(bars())
    assert {"ema20","ema50","rsi","macd","bb_upper","vol20","atr14","swing_low"} <= set(result.columns)

def test_evaluate_requires_daily_confirmation():
    cfg=replace(settings,min_score=3); hourly=bars(); daily=bars(frequency="D")
    assert evaluate("TEST",hourly,daily,cfg) is not None
    falling=daily.copy(); falling["close"]=np.linspace(130,80,len(falling)); falling["open"]=falling.close
    assert evaluate("TEST",hourly,falling,cfg) is None

def test_position_size_respects_risk_budget():
    cfg=replace(settings,min_score=3,account_size=2779.14,risk_per_trade=.005)
    setup=evaluate("TEST",bars(),bars(frequency="D"),cfg)
    assert setup.max_risk <= cfg.account_size*cfg.risk_per_trade+1e-9
    assert setup.shares*setup.entry_low <= cfg.account_size

def test_leverage_expands_buying_power_but_not_stop_risk():
    cfg=replace(settings,min_score=3,account_size=1000,risk_per_trade=.01,leverage=2)
    setup=evaluate("TEST",bars(),bars(frequency="D"),cfg)
    assert setup is not None
    assert setup.max_risk <= 10+1e-9
    assert setup.notional <= 2000+1e-9
    assert setup.leverage == 2

def test_statistics():
    result=statistics([{"r":2.0},{"r":-1.0},{"r":2.0},{"r":-1.0}])
    assert result["trades"]==4 and result["win_rate"]==.5
    assert result["expectancy_r"]==.5 and result["profit_factor"]==2.0
    assert result["max_drawdown_r"]==1.0
