import argparse
from datetime import datetime, timezone
from typing import Dict
import requests
from config import BASE_DIR, settings
from journal import Journal
from market_data import create_market_data_client
from strategy import Setup, daily_trend_confirmed, evaluate, indicators, rank_key, signal_values

class TelegramNotifier:
    def __init__(self, token: str, chat_id: str): self.token, self.chat_id = token, chat_id
    def send(self, text: str) -> None:
        if not self.token or not self.chat_id: print(text); return
        response = requests.post(f"https://api.telegram.org/bot{self.token}/sendMessage",
            json={"chat_id": self.chat_id, "text": text}, timeout=20)
        response.raise_for_status()

def entry_message(s: Setup) -> str:
    passed = " | ".join(f'{name}: {"PASS" if value else "FAIL"}' for name, value in s.signals.items())
    return (f"LONG — {s.symbol}\nScore: {s.score}/5 + Daily confirmation: PASS\n{passed}\n"
        f"Entry zone: ${s.entry_low:.2f}–${s.entry_high:.2f}\nStop loss: ${s.stop:.2f}\n"
        f"Take-profit 1: ${s.target1:.2f} ({s.rr1:.1f}R)\nTake-profit 2: ${s.target2:.2f}\n"
        f"Risk/reward to TP1: 1:{s.rr1:.1f}\nRecommended quantity: {s.shares} shares (up to {s.leverage:g}x)\n"
        f"Position notional: ${s.notional:.2f}\nMaximum planned stop-loss risk: ${s.max_risk:.2f}\n"
        f"Leverage warning: gaps and slippage can exceed planned risk; financing fees are excluded.\nSetup: {s.explanation}\n"
        f"Timestamp: {s.timestamp} America/New_York\nInvalidation: 1H close below ${s.stop:.2f}, or daily trend fails.\n"
        "Manual review/execution only. Check earnings, news, liquidity, and spread.")

def check_positions(journal: Journal, prices: Dict[str, float], notifier: TelegramNotifier) -> None:
    for trade in journal.open_trades():
        price = prices.get(trade["symbol"])
        if price is None: continue
        if price <= trade["stop_loss"]: kind, reason = "STOP", "Stop-loss reached; close manually."
        elif price >= trade["target2"]: kind, reason = "TP2", "TP2 reached; review closing the remainder manually."
        elif price >= trade["target1"]: kind, reason = "TP1", "TP1 reached; consider partial profit and stop management."
        else: continue
        reference = f"{trade['id']}:{kind}"
        if journal.recently_alerted(trade["symbol"], kind, reference, settings.alert_cooldown_hours): continue
        notifier.send(f"EXIT — {trade['symbol']}\nCurrent price: ${price:.2f}\n{reason}\n"
            f"Entry: ${trade['entry_price']:.2f} | Stop: ${trade['stop_loss']:.2f} | "
            f"TP1: ${trade['target1']:.2f} | TP2: ${trade['target2']:.2f}\n"
            f"Timestamp: {datetime.now(timezone.utc).isoformat()}\nManual execution only.")
        journal.record_alert(trade["symbol"], kind, reference)

def load_watchlist():
    symbols = []
    for line in settings.watchlist_path.read_text().splitlines():
        symbol = line.split("#", 1)[0].strip().upper()
        if symbol and symbol not in symbols: symbols.append(symbol)
    return symbols

def scan(dry_run: bool = False, progress_callback=None, result_callback=None) -> int:
    settings.validate(); client = create_market_data_client(settings)
    journal = Journal(settings.database_path); journal.import_positions_csv(BASE_DIR / "positions.csv")
    notifier = TelegramNotifier("" if dry_run else settings.telegram_bot_token,
                                "" if dry_run else settings.telegram_chat_id)
    symbols, setups, prices, evaluated = load_watchlist(), [], {}, set()
    try:
        quotes = client.fetch_quotes(symbols)
    except Exception as error:
        print(f"[live quotes] {error}; using latest completed candle closes.")
        quotes = {}
    for index, symbol in enumerate(symbols, 1):
        try:
            hourly = client.fetch_bars(symbol, settings.scan_interval)
            daily = client.fetch_bars(symbol, settings.confirmation_interval)
            quote = quotes.get(symbol)
            prices[symbol] = float(quote["price"] if quote else hourly.iloc[-1].close)
            hourly_indicators = indicators(hourly, settings.swing_lookback)
            current, previous = hourly_indicators.iloc[-1], hourly_indicators.iloc[-2]
            signals = signal_values(current, previous)
            daily_ok = daily_trend_confirmed(daily)
            setup = evaluate(symbol, hourly, daily, settings)
            # A completed candle can qualify while the live market has already left its entry zone.
            # Keep the technical evaluation, but do not publish a stale actionable entry.
            if setup and quote and not setup.entry_low <= prices[symbol] <= setup.entry_high:
                setup = None
            evaluated.add(symbol)
            if setup: setups.append(setup)
            if result_callback:
                result_callback({"ticker": symbol, "score": sum(signals.values()),
                    "dailyConfirmed": daily_ok, "decision": "LONG" if setup else "WAIT",
                    "price": prices[symbol], "signals": [name for name, passed in signals.items() if passed],
                    "timestamp": str(current.datetime), "error": None,
                    "quoteSession": quote["session"] if quote else "CANDLE",
                    "quoteUpdatedAt": quote.get("updated_at") if quote else str(current.datetime)})
        except Exception as error:
            print(f"[{symbol}] {error}")
            if result_callback:
                result_callback({"ticker": symbol, "score": None, "dailyConfirmed": False,
                    "decision": "WAIT", "price": None, "signals": [], "timestamp": None,
                    "error": str(error)})
        if progress_callback:
            progress_callback(index, len(symbols), symbol)
        client.rate_limit_pause(index * 2, len(symbols) * 2)
    journal.invalidate_failed_signals(evaluated, (setup.symbol for setup in setups))
    can_open, reason = journal.can_open(settings.max_positions, settings.max_daily_loss_r, settings.max_weekly_loss_r)
    for setup in setups:
        journal.record_signal(setup)
    sent = 0
    if can_open:
        slots = max(0, settings.max_positions - len(journal.open_trades()))
        for setup in sorted(setups, key=rank_key, reverse=True)[:min(settings.max_alerts, slots)]:
            reference = setup.timestamp.isoformat()
            if journal.recently_alerted(setup.symbol, "LONG", reference, settings.alert_cooldown_hours): continue
            notifier.send(entry_message(setup))
            if not dry_run:
                journal.record_alert(setup.symbol, "LONG", reference)
            sent += 1
    else: print(f"WAIT — no new entry alerts: {reason}.")
    check_positions(journal, prices, notifier)
    print(f"Scan complete: {len(symbols)} symbols, {len(setups)} qualified, {sent} LONG alerts.")
    return len(setups)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="1H US stock scanner with daily confirmation")
    parser.add_argument("--dry-run", action="store_true", help="print alerts instead of sending Telegram")
    scan(parser.parse_args().dry_run)
