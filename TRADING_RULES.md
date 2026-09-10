# Trading Rules — v1

## Account purpose
eToro is the active-trading account. Tiger is the separate long-term/protective account and must never be used for active trading or loss replacement.

## Capital and risk
- Starting capital: **US$2,779.14**.
- Initial risk: **0.5% of account equity per trade**.
- Maximum initial risk: ~**US$13.90** per trade.
- Do not increase to 1% until the journal shows a positive expectancy over at least 100 completed trades and acceptable drawdown.
- Leverage may be configured from 1x to 10x, but position sizing must remain capped by the fixed equity-based stop-loss budget. Treat 5x–10x as extreme risk; gaps, slippage, liquidation, and financing costs can exceed planned loss.
- The system sends alerts only and never places broker orders.
- Never transfer money from the protective investment account to replace trading losses.

## Entry filter — 5 signals
A long candidate needs at least **4 of 5**:
1. EMA20 > EMA50 and close > EMA20.
2. RSI(14) between 50 and 70.
3. MACD above signal, positive/rising histogram.
4. Close above Bollinger middle band but below upper band.
5. Volume above 20-bar average.

## Risk/exit
- Initial stop: recent swing-low / ATR-based protection.
- TP1: 2R.
- TP2: 3R.
- Never widen the original stop to avoid taking a loss.
- A Telegram alert is a **candidate**, not an instruction. Check spread, earnings/news, and market conditions before entering.

## Guardrails
- Maximum 3 simultaneous positions initially.
- Stop for the day after 2R realized loss.
- Stop for the week after 5R realized loss.
- No averaging down.
- No martingale / doubling after losses.
- No revenge trading.
- No new entries immediately before earnings unless the strategy is explicitly changed and tested for earnings.

## Validation goal
Do not call this an income stream until the system has a sufficiently large sample. Track at minimum:
- win rate
- average win (R)
- average loss (R)
- expectancy (R/trade)
- profit factor
- maximum drawdown
- largest losing streak
- rule-following rate
