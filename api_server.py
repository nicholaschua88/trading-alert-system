"""Local-only JSON API for the Northstar dashboard.

This server records manual decisions and exposes scanner data. It deliberately
contains no broker client and no order-execution endpoint.
"""
import json
import os
import re
import threading
from dataclasses import asdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from config import BASE_DIR, settings
from journal import Journal

HOST, PORT = "127.0.0.1", 8000
ENV_PATH = BASE_DIR / ".env"
LATEST_SCAN_PATH = BASE_DIR / "data" / "latest_scan.json"
SECRET_KEYS = {"TWELVE_DATA_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"}
CONFIG_KEYS = {
    "provider": "MARKET_DATA_PROVIDER", "moomooHost": "MOOMOO_OPEND_HOST",
    "moomooPort": "MOOMOO_OPEND_PORT", "extendedHours": "MOOMOO_EXTENDED_HOURS",
    "account": "ACCOUNT_SIZE_USD", "risk": "RISK_PER_TRADE", "leverage": "LEVERAGE", "minScore": "MIN_SCORE",
    "maxPositions": "MAX_OPEN_POSITIONS", "dailyLoss": "MAX_DAILY_LOSS_R",
    "weeklyLoss": "MAX_WEEKLY_LOSS_R", "cadence": "CADENCE_MINUTES",
    "apiKey": "TWELVE_DATA_API_KEY", "botToken": "TELEGRAM_BOT_TOKEN", "chatId": "TELEGRAM_CHAT_ID",
}
EMPTY_SCAN = {"status": "idle", "processed": 0, "total": 0, "symbol": None,
              "qualified": 0, "results": [], "trigger": None, "startedAt": None, "finishedAt": None, "error": None}
try:
    LAST_COMPLETED_SCAN = json.loads(LATEST_SCAN_PATH.read_text()) if LATEST_SCAN_PATH.exists() else None
except (json.JSONDecodeError, OSError):
    LAST_COMPLETED_SCAN = None
SCAN_STATE = dict(LAST_COMPLETED_SCAN or EMPTY_SCAN)


def scan_payload():
    return {**SCAN_STATE, "lastCompleted": LAST_COMPLETED_SCAN}


def persist_completed_scan():
    global LAST_COMPLETED_SCAN
    LAST_COMPLETED_SCAN = dict(SCAN_STATE)
    LATEST_SCAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = LATEST_SCAN_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(LAST_COMPLETED_SCAN, default=str))
    temporary.replace(LATEST_SCAN_PATH)


def run_scan_job(trigger="manual"):
    from scanner import load_watchlist, scan
    SCAN_STATE.update(status="running", processed=0, total=len(load_watchlist()), symbol=None,
                      qualified=0, results=[], trigger=trigger, startedAt=datetime.now(timezone.utc).isoformat(), finishedAt=None, error=None)
    try:
        def progress(processed, total, symbol):
            SCAN_STATE.update(processed=processed, total=total, symbol=symbol)
        def result(item):
            SCAN_STATE["results"] = [*SCAN_STATE["results"], item]
        qualified = scan(dry_run=True, progress_callback=progress, result_callback=result)
        SCAN_STATE.update(status="complete", qualified=qualified,
                          finishedAt=datetime.now(timezone.utc).isoformat())
        persist_completed_scan()
    except Exception as error:
        SCAN_STATE.update(status="error", error=str(error), finishedAt=datetime.now(timezone.utc).isoformat())


def read_env():
    values = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            if line and not line.lstrip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def masked(value):
    return "••••••••" if value else ""


def public_config():
    env = read_env()
    defaults = {
        "provider": "moomoo", "moomooHost": "127.0.0.1", "moomooPort": "11111", "extendedHours": "false",
        "account": "2856.74", "risk": "0.005", "leverage": "1", "minScore": "4", "maxPositions": "3",
        "dailyLoss": "2", "weeklyLoss": "5", "cadence": "60", "apiKey": "",
        "botToken": "", "chatId": "",
    }
    for field, key in CONFIG_KEYS.items():
        if key in env:
            defaults[field] = masked(env[key]) if key in SECRET_KEYS else env[key]
    defaults["watchlist"] = settings.watchlist_path.read_text() if settings.watchlist_path.exists() else ""
    return defaults


def validate_config(payload):
    numeric = {"account": (1, None), "risk": (0.0001, 0.02), "leverage": (1, 10), "minScore": (1, 5),
               "maxPositions": (1, 3), "dailyLoss": (0.1, None), "weeklyLoss": (0.1, None),
               "cadence": (5, None)}
    for field, (minimum, maximum) in numeric.items():
        value = float(payload[field])
        if value < minimum or (maximum is not None and value > maximum):
            raise ValueError(f"Invalid {field}")
    symbols = []
    for raw in str(payload.get("watchlist", "")).splitlines():
        symbol = raw.strip().upper()
        if symbol and not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", symbol):
            raise ValueError(f"Invalid ticker: {symbol}")
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    if not symbols:
        raise ValueError("Watchlist must contain at least one ticker")
    if payload.get("provider", "moomoo") not in {"moomoo", "twelve_data"}:
        raise ValueError("Invalid market-data provider")
    if payload.get("moomooHost", "127.0.0.1") not in {"127.0.0.1", "localhost"}:
        raise ValueError("Moomoo OpenD must remain localhost-only")
    return symbols


def save_config(payload):
    previous = set(line.strip().upper() for line in public_config().get("watchlist", "").splitlines() if line.strip())
    symbols = validate_config(payload)
    existing = read_env()
    for field, key in CONFIG_KEYS.items():
        value = str(payload.get(field, "")).strip()
        if key in SECRET_KEYS and (not value or "•" in value):
            continue
        existing[key] = value
    existing.setdefault("MARKET_DATA_PROVIDER", "moomoo")
    existing.setdefault("MOOMOO_OPEND_HOST", "127.0.0.1")
    existing.setdefault("MOOMOO_OPEND_PORT", "11111")
    existing.setdefault("MOOMOO_EXTENDED_HOURS", "false")
    existing.setdefault("SCAN_INTERVAL", "1h")
    existing.setdefault("CONFIRMATION_INTERVAL", "1day")
    ENV_PATH.write_text("".join(f"{key}={value}\n" for key, value in existing.items()))
    ENV_PATH.chmod(0o600)
    settings.watchlist_path.write_text("\n".join(symbols) + "\n")
    added = [symbol for symbol in symbols if symbol not in previous]
    if added:
        threading.Thread(target=warm_market_cache, args=(added,), daemon=True).start()


def warm_market_cache(symbols=None):
    from market_data import create_market_data_client
    from scanner import load_watchlist
    try:
        create_market_data_client(settings).warm(symbols or load_watchlist())
    except Exception as error:
        print(f"[market cache] {error}")


def hourly_market_slot(now=None):
    """Return a unique slot shortly after a completed regular-session 1H bar."""
    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("America/New_York"))
    if local.weekday() >= 5:
        return None
    if 10 <= local.hour <= 15 and local.minute >= 35:
        return f"{local.date()}-{local.hour:02d}"
    if local.hour == 16 and local.minute >= 5:
        return f"{local.date()}-close"
    return None


def scan_scheduler():
    last_slot = None
    while True:
        slot = hourly_market_slot()
        if settings.auto_scan_enabled and slot and slot != last_slot and SCAN_STATE["status"] not in {"starting", "running"}:
            last_slot = slot
            run_scan_job(trigger="scheduled")
        threading.Event().wait(30)


def stats(journal):
    rows = list(journal.connection.execute("SELECT realized_r FROM trades WHERE status='CLOSED' AND realized_r IS NOT NULL"))
    values = [float(row[0]) for row in rows]
    gains, losses = sum(v for v in values if v > 0), -sum(v for v in values if v < 0)
    equity = peak = drawdown = 0.0
    for value in values:
        equity += value; peak = max(peak, equity); drawdown = max(drawdown, peak - equity)
    return {"trades": len(values), "winRate": sum(v > 0 for v in values) / len(values) if values else 0,
            "expectancy": sum(values) / len(values) if values else 0,
            "profitFactor": gains / losses if losses else None, "averageR": sum(values) / len(values) if values else 0,
            "maxDrawdown": drawdown}


def market_data(symbol, interval):
    import pandas as pd
    from market_data import create_market_data_client
    symbol = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", symbol):
        raise ValueError("Invalid ticker")
    if symbol not in set(__import__("scanner").load_watchlist()):
        raise ValueError("Ticker is not in the watchlist")
    if interval not in {"1h", "4h", "1day"}:
        raise ValueError("Interval must be 1h, 4h, or 1day")
    source_interval = "1h" if interval == "4h" else interval
    client = create_market_data_client(settings)
    frame = client.fetch_bars(symbol, source_interval, 300)
    if interval == "4h":
        frame = frame.copy()
        frame["session"] = pd.to_datetime(frame["datetime"]).dt.date
        frame["bucket"] = frame.groupby("session").cumcount() // 4
        frame = frame.groupby(["session", "bucket"], as_index=False).agg(
            datetime=("datetime", "first"), open=("open", "first"), high=("high", "max"),
            low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
    frame["ema20"] = frame["close"].ewm(span=20, adjust=False).mean()
    frame["ema50"] = frame["close"].ewm(span=50, adjust=False).mean()
    columns = ["datetime", "open", "high", "low", "close", "volume", "ema20", "ema50"]
    bars = [{key: (str(row[key]) if key == "datetime" else float(row[key])) for key in columns}
            for _, row in frame.tail(80).iterrows()]
    try:
        quote = client.fetch_quotes([symbol]).get(symbol)
    except Exception as error:
        print(f"[live quote] {symbol}: {error}; using latest candle close.")
        quote = None
    if quote is None and bars:
        quote = {"price": bars[-1]["close"], "session": "CANDLE",
                 "updated_at": bars[-1]["datetime"]}
    return {"bars": bars, "quote": quote}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "http://localhost:3000")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_OPTIONS(self): self._send(204, {})

    def _body(self):
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        journal = Journal(settings.database_path); parsed = urlparse(self.path); path = parsed.path
        if path == "/api/status":
            cfg = public_config(); open_count = len(journal.open_trades())
            return self._send(200, {"mode": "MANUAL", "equity": float(cfg["account"]),
                "riskPerTrade": float(cfg["risk"]), "openPositions": open_count,
                "maxPositions": int(float(cfg["maxPositions"])), "watchlistCount": len(cfg["watchlist"].splitlines()),
                "autoScanEnabled": settings.auto_scan_enabled})
        if path == "/api/config": return self._send(200, public_config())
        if path == "/api/positions": return self._send(200, [dict(row) for row in journal.open_trades()])
        if path == "/api/journal":
            rows = journal.connection.execute("SELECT * FROM trades ORDER BY entry_time DESC")
            return self._send(200, [dict(row) for row in rows])
        if path == "/api/alerts":
            rows = []
            for row in journal.signal_history():
                item = dict(row)
                item["signals"] = json.loads(item["signals"])
                rows.append(item)
            return self._send(200, rows)
        if path == "/api/statistics": return self._send(200, stats(journal))
        if path == "/api/risk-guardrails": return self._send(200, journal.risk_guardrail_usage())
        if path == "/api/scans/latest": return self._send(200, scan_payload())
        if path == "/api/market-data":
            try:
                query = parse_qs(parsed.query)
                return self._send(200, market_data(query.get("symbol", [""])[0], query.get("interval", ["1h"])[0]))
            except (ValueError, RuntimeError) as error:
                return self._send(400, {"error": str(error)})
        return self._send(404, {"error": "Not found"})

    def do_PUT(self):
        if urlparse(self.path).path != "/api/config": return self._send(404, {"error": "Not found"})
        try: save_config(self._body()); self._send(200, {"ok": True, "config": public_config()})
        except (ValueError, KeyError) as error: self._send(400, {"error": str(error)})

    def do_POST(self):
        journal = Journal(settings.database_path); path = urlparse(self.path).path; payload = self._body()
        if path == "/api/scans":
            if SCAN_STATE["status"] in {"starting", "running"}:
                return self._send(409, {"error": "A scan is already running", "scan": scan_payload()})
            SCAN_STATE.update(status="starting", processed=0, total=0, symbol=None,
                              qualified=0, results=[], trigger="manual", startedAt=datetime.now(timezone.utc).isoformat(),
                              finishedAt=None, error=None)
            threading.Thread(target=run_scan_job, args=("manual",), daemon=True).start()
            return self._send(202, {"ok": True, "scan": scan_payload()})
        if path == "/api/positions":
            try:
                entry, stop, t1, t2, shares = (float(payload[k]) for k in ("entry_price", "stop_loss", "target1", "target2", "shares"))
                if not stop < entry < t1 <= t2 or shares < 1: raise ValueError("Require stop < entry < TP1 <= TP2 and shares >= 1")
                symbol = str(payload["symbol"]).strip().upper()
                if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", symbol): raise ValueError("Invalid ticker")
                raw_time = str(payload.get("entry_time", "")).strip()
                if raw_time:
                    parsed_time = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
                    if parsed_time.tzinfo is None: parsed_time = parsed_time.replace(tzinfo=ZoneInfo("Asia/Kuala_Lumpur"))
                    entry_time = parsed_time.astimezone(timezone.utc).isoformat()
                else:
                    entry_time = datetime.now(timezone.utc).isoformat()
                allowed, reason = journal.can_open(settings.max_positions, settings.max_daily_loss_r, settings.max_weekly_loss_r)
                if not allowed: raise ValueError(reason)
                journal.connection.execute("INSERT INTO trades(symbol,entry_time,entry_price,stop_loss,target1,target2,shares,status,notes) VALUES(?,?,?,?,?,?,?,'OPEN',?)",
                    (symbol, entry_time, entry, stop, t1, t2, int(shares), str(payload.get("notes", "")).strip()))
                journal.connection.commit(); return self._send(201, {"ok": True})
            except (ValueError, KeyError, OverflowError) as error: return self._send(400, {"error": str(error)})
        match = re.fullmatch(r"/api/positions/(\d+)/close", path)
        if match:
            try:
                price = float(payload["price"])
                if price <= 0: raise ValueError("Exit price must be positive")
                reason = str(payload.get("reason", "MANUAL")).strip().upper()
                if reason not in {"TP1", "TP2", "STOP", "MANUAL", "INVALIDATED"}: raise ValueError("Invalid exit reason")
                raw_time = str(payload.get("exit_time", "")).strip()
                exit_time = None
                if raw_time:
                    parsed_time = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
                    if parsed_time.tzinfo is None: parsed_time = parsed_time.replace(tzinfo=ZoneInfo("Asia/Kuala_Lumpur"))
                    exit_time = parsed_time.astimezone(timezone.utc).isoformat()
                return self._send(200, {"realized_r": journal.close_trade(int(match.group(1)), price, reason, exit_time)})
            except (ValueError, KeyError, OverflowError) as error: return self._send(400, {"error": str(error)})
        return self._send(404, {"error": "Not found"})

    def log_message(self, format, *args):
        print(f"[dashboard] {format % args}")


if __name__ == "__main__":
    print(f"Northstar local API: http://{HOST}:{PORT}")
    threading.Thread(target=warm_market_cache, daemon=True).start()
    threading.Thread(target=scan_scheduler, daemon=True).start()
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
