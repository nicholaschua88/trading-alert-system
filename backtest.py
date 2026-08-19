import argparse, json
import numpy as np
import pandas as pd
from config import settings
from strategy import daily_trend_confirmed, indicators, signal_values

def backtest_symbol(symbol, hourly, daily):
    h, daily_indexed, trades = indicators(hourly, settings.swing_lookback), daily.set_index("datetime"), []
    i = 55
    while i < len(h) - 1:
        row, prior = h.iloc[i], h.iloc[i - 1]
        available_daily = daily_indexed[daily_indexed.index < row.datetime].reset_index()
        if sum(signal_values(row, prior).values()) < settings.min_score or not daily_trend_confirmed(available_daily): i += 1; continue
        entry = float(row.close); stop = max(entry-settings.atr_multiplier*float(row.atr14), float(row.swing_low)); risk = entry-stop
        if not np.isfinite(risk) or risk <= 0: i += 1; continue
        if risk < .5*row.atr14: risk, stop = .5*row.atr14, entry-.5*row.atr14
        target = entry + settings.target1_r*risk
        exit_price, reason, exit_i = float(h.iloc[-1].close), "end", len(h)-1
        for j in range(i+1, len(h)):
            bar = h.iloc[j]
            if bar.low <= stop: exit_price, reason, exit_i = stop, "stop", j; break
            if bar.high >= target: exit_price, reason, exit_i = target, "target", j; break
        trades.append({"symbol":symbol,"entry_time":str(row.datetime),"exit_time":str(h.iloc[exit_i].datetime),
            "entry":entry,"exit":exit_price,"reason":reason,"r":(exit_price-entry)/risk})
        i = exit_i+1
    return trades

def statistics(trades):
    r=np.array([t["r"] for t in trades],dtype=float)
    if not len(r): return {"trades":0,"win_rate":0,"expectancy_r":0,"profit_factor":0,"max_drawdown_r":0,"average_r":0}
    equity=np.cumsum(r); drawdown=np.maximum.accumulate(np.insert(equity,0,0))[1:]-equity
    gains,losses=r[r>0].sum(),-r[r<0].sum()
    return {"trades":len(r),"win_rate":float((r>0).mean()),"expectancy_r":float(r.mean()),
        "profit_factor":float(gains/losses) if losses else None,"max_drawdown_r":float(drawdown.max(initial=0)),"average_r":float(r.mean())}

def main():
    from market_data import TwelveDataClient
    p=argparse.ArgumentParser(description="Conservative historical evaluation"); p.add_argument("--symbols",nargs="+",required=True); p.add_argument("--output",default="backtest_trades.csv"); args=p.parse_args()
    client,trades=TwelveDataClient(settings.twelve_data_api_key),[]
    for symbol in args.symbols:
        trades += backtest_symbol(symbol.upper(),client.fetch_bars(symbol.upper(),settings.scan_interval,5000),client.fetch_bars(symbol.upper(),settings.confirmation_interval,500))
    pd.DataFrame(trades).to_csv(args.output,index=False); print(json.dumps(statistics(trades),indent=2)); print(f"Trade details written to {args.output}")
if __name__ == "__main__": main()
