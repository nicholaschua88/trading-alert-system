# Trading Alert System

A manual-execution US swing-trading scanner for the **eToro active account** (starting equity **US$2,779.14**). Tiger is a separate long-term/protective account and is never included in sizing or active-trading decisions. This project contains no broker API and cannot place orders.

## Strategy and controls

Each candidate must pass the configured threshold (default 4/5) on the 1-hour chart:

1. EMA20 > EMA50 and price > EMA20
2. RSI(14) between 50 and 70
3. MACD above signal with a positive, non-declining histogram
4. Price above the Bollinger midline and below the upper band
5. Volume at least 105% of its 20-bar average

The Daily chart must independently confirm `close > EMA20 > EMA50` and MACD at/above its signal. Candidates are ranked by transparent technical quality, not parameters optimized for maximum historical profit.

Risk defaults: 0.5% equity per trade, 1x leverage, at most three positions, 2R daily and 5R weekly realized-loss gates, ATR/recent-swing stops, TP1 at 2R, and TP2 at 3R. `LEVERAGE` may be configured from 1x to 10x; it expands the notional buying-power ceiling but never the per-trade stop-loss budget. Gaps, slippage, margin liquidation, and financing costs can still make realized losses larger. Never average down, use martingale sizing, or widen a stop.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Install and sign in to Moomoo OpenD, leaving its quote service on `127.0.0.1:11111`. Moomoo is the default read-only market-data provider; Twelve Data remains an optional fallback. Add Telegram bot credentials to `.env` and keep it private. Edit `watchlist.txt` to configure symbols; blank lines and `# comments` are accepted.

Historical 1H and daily bars are cached as CSV files under `data/market/`. The local API warms this cache at startup and downloads newly added watchlist symbols after configuration is saved. Hourly files refresh after 30 minutes and daily files after 6 hours; cached history remains usable if the provider is temporarily unavailable.

Moomoo market snapshots are requested separately and never use the candle cache. The dashboard and position checks use `pre_price` before the US open, `last_price` during the regular session, and `after_price` after the close (with safe fallbacks when a session field is unavailable). Indicators continue to use completed candles. A new LONG alert is suppressed if the live quote has already moved outside its calculated entry zone.

With `AUTO_SCAN_ENABLED=true`, the local API runs the complete read-only scan shortly after each completed hourly candle during the US regular session (America/New_York time). The dashboard button remains available for an immediate on-demand scan. The scheduler only runs while `start-local.sh` is running and never places broker orders.

## Scan and schedule

```bash
python scanner.py --dry-run   # fetch data and print alerts
python scanner.py             # send Telegram alerts
python scheduler.py           # repeat at CADENCE_MINUTES
```

## Local dashboard

The dashboard and its private local API can be started together:

```bash
./start-local.sh
```

Then open `http://localhost:3000`. Scanner, Positions, Journal, and Configuration have separate views. The API binds only to `127.0.0.1:8000`; it records manual trades and configuration but has no broker/order endpoints.

On macOS, you can also double-click `Start Northstar.command` in Finder. It starts both services and opens the dashboard. Double-click `Stop Northstar.command` to stop them. Runtime output is written to `northstar-local.log`.

Alerts include LONG/EXIT, score and passed signals, entry zone, stop, two targets, R:R, share quantity, maximum risk, explanation, timestamp, and invalidation. If position/loss gates block entries the console reports WAIT. Duplicate alerts are suppressed in SQLite.

## Journal manually executed trades

These commands only record your decisions; they never place broker orders.

```bash
python journal_cli.py open NVDA 180 176.50 187 190.50 3
python journal_cli.py list
python journal_cli.py close 1 187 --reason tp1
python journal_cli.py export trade_journal.csv
```

Legacy OPEN rows in `positions.csv` are imported once. Thereafter, prefer the CLI. Exit/stop/profit alerts do **not** mark a trade closed, because you must confirm the manual fill with `journal_cli.py close`.

## Backtest

```bash
python backtest.py --symbols AAPL MSFT NVDA --output backtest_trades.csv
```

It reports number of trades, win rate, expectancy, profit factor, max drawdown, and average R. The simulation prevents overlapping trades per symbol, uses only Daily bars available before each hourly decision, and assumes the stop wins when stop and target are both touched in one bar. It still excludes commissions, spread, slippage, earnings/news filters, portfolio-level capital contention, and survivorship bias. Use walk-forward/out-of-sample periods and paper trading; do not tune repeatedly on one sample.

## Tests

```bash
pytest -q
```

See `TRADING_RULES.md` for the operating policy. Alerts are decision support, not financial advice or a guarantee of returns.
