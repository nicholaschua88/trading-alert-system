import csv
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional
from zoneinfo import ZoneInfo


class Journal:
    def __init__(self, path: Path):
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript("""
        CREATE TABLE IF NOT EXISTS trades (
          id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, side TEXT NOT NULL DEFAULT 'LONG',
          entry_time TEXT NOT NULL, entry_price REAL NOT NULL, stop_loss REAL NOT NULL,
          target1 REAL NOT NULL, target2 REAL NOT NULL, shares INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'OPEN', exit_time TEXT, exit_price REAL,
          exit_reason TEXT, realized_r REAL, notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS alerts (
          id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, kind TEXT NOT NULL,
          sent_at TEXT NOT NULL, reference TEXT, UNIQUE(symbol, kind, reference)
        );
        CREATE TABLE IF NOT EXISTS signal_history (
          id INTEGER PRIMARY KEY, symbol TEXT NOT NULL, triggered_at TEXT NOT NULL,
          market_time TEXT NOT NULL, decision TEXT NOT NULL DEFAULT 'LONG', score INTEGER NOT NULL,
          signals TEXT NOT NULL, entry_low REAL NOT NULL, entry_high REAL NOT NULL,
          stop_loss REAL NOT NULL, target1 REAL NOT NULL, target2 REAL NOT NULL,
          shares INTEGER NOT NULL, max_risk REAL NOT NULL, risk_reward REAL NOT NULL,
          explanation TEXT NOT NULL, invalidation TEXT NOT NULL,
          UNIQUE(symbol, market_time, decision)
        );
        CREATE INDEX IF NOT EXISTS idx_trades_status_entry_time ON trades(status, entry_time);
        CREATE INDEX IF NOT EXISTS idx_alerts_symbol_kind_sent ON alerts(symbol, kind, sent_at);
        CREATE INDEX IF NOT EXISTS idx_signal_history_triggered ON signal_history(triggered_at DESC);
        """)
        signal_columns = {row[1] for row in self.connection.execute("PRAGMA table_info(signal_history)")}
        if "status" not in signal_columns:
            self.connection.execute("ALTER TABLE signal_history ADD COLUMN status TEXT NOT NULL DEFAULT 'ACTIVE'")
        self.connection.execute("PRAGMA optimize")
        self.connection.commit()

    def open_trades(self) -> List[sqlite3.Row]:
        return list(self.connection.execute("SELECT * FROM trades WHERE status='OPEN' ORDER BY entry_time"))

    def can_open(self, max_positions: int, daily_limit: float, weekly_limit: float):
        usage = self.risk_guardrail_usage()
        if len(self.open_trades()) >= max_positions:
            return False, "maximum open positions reached"
        if usage["daily_r"] <= -daily_limit:
            return False, "daily loss limit reached"
        if usage["weekly_r"] <= -weekly_limit:
            return False, "weekly loss limit reached"
        return True, "risk gates passed"

    def risk_guardrail_usage(self, now: Optional[datetime] = None) -> Dict[str, float]:
        """Return realized R and dollars for the current Malaysia day and ISO week."""
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        local = current.astimezone(ZoneInfo("Asia/Kuala_Lumpur"))
        day = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
        week = (local - timedelta(days=local.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
        query = """SELECT COALESCE(SUM(realized_r),0),
            COALESCE(SUM((exit_price-entry_price)*shares),0)
            FROM trades WHERE status='CLOSED' AND exit_time>=?"""
        daily_r, daily_usd = self.connection.execute(query, (day,)).fetchone()
        weekly_r, weekly_usd = self.connection.execute(query, (week,)).fetchone()
        return {"daily_r": float(daily_r), "weekly_r": float(weekly_r),
                "daily_usd": float(daily_usd), "weekly_usd": float(weekly_usd)}

    def recently_alerted(self, symbol: str, kind: str, reference: str, hours: int) -> bool:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        row = self.connection.execute(
            "SELECT 1 FROM alerts WHERE symbol=? AND kind=? AND reference=? AND sent_at>=?",
            (symbol, kind, reference, cutoff)).fetchone()
        return row is not None

    def record_alert(self, symbol: str, kind: str, reference: str):
        self.connection.execute("INSERT OR IGNORE INTO alerts(symbol,kind,sent_at,reference) VALUES(?,?,?,?)",
                                (symbol, kind, datetime.now(timezone.utc).isoformat(), reference))
        self.connection.commit()

    def record_signal(self, setup) -> None:
        market_time = setup.timestamp.isoformat()
        self.connection.execute("""INSERT OR IGNORE INTO signal_history
            (symbol,triggered_at,market_time,decision,score,signals,entry_low,entry_high,
             stop_loss,target1,target2,shares,max_risk,risk_reward,explanation,invalidation)
            VALUES(?,?,?,'LONG',?,?,?,?,?,?,?,?,?,?,?,?)""",
            (setup.symbol, datetime.now(timezone.utc).isoformat(), market_time, setup.score,
             json.dumps([name for name, passed in setup.signals.items() if passed]),
             setup.entry_low, setup.entry_high, setup.stop, setup.target1, setup.target2,
             setup.shares, setup.max_risk, setup.rr1, setup.explanation,
             f"1H close below ${setup.stop:.2f}, or daily trend fails."))
        self.connection.commit()

    def invalidate_failed_signals(self, evaluated_symbols: Iterable[str], qualified_symbols: Iterable[str]) -> int:
        """Invalidate active alerts whose latest successful evaluation no longer qualifies."""
        failed = sorted(set(evaluated_symbols) - set(qualified_symbols))
        if not failed:
            return 0
        placeholders = ",".join("?" for _ in failed)
        cursor = self.connection.execute(
            f"UPDATE signal_history SET status='INVALIDATED' WHERE status='ACTIVE' AND symbol IN ({placeholders})",
            failed)
        self.connection.commit()
        return cursor.rowcount

    def signal_history(self) -> List[sqlite3.Row]:
        return list(self.connection.execute("SELECT * FROM signal_history ORDER BY triggered_at DESC, id DESC"))

    def import_positions_csv(self, path: Path) -> int:
        if not path.exists():
            return 0
        count = 0
        with path.open(newline="") as source:
            for row in csv.DictReader(source):
                if row.get("status", "").upper() != "OPEN":
                    continue
                exists = self.connection.execute(
                    "SELECT 1 FROM trades WHERE symbol=? AND status='OPEN'", (row["symbol"].upper(),)).fetchone()
                if exists:
                    continue
                self.connection.execute("""INSERT INTO trades
                    (symbol,entry_time,entry_price,stop_loss,target1,target2,shares,status)
                    VALUES(?,?,?,?,?,?,?,'OPEN')""", (row["symbol"].upper(), datetime.now(timezone.utc).isoformat(),
                    float(row["entry_price"]), float(row["stop_loss"]), float(row["target1"]),
                    float(row["target2"]), int(row["shares"])))
                count += 1
        self.connection.commit()
        return count

    def close_trade(self, trade_id: int, price: float, reason: str, exit_time: Optional[str] = None) -> float:
        trade = self.connection.execute("SELECT * FROM trades WHERE id=? AND status='OPEN'", (trade_id,)).fetchone()
        if trade is None:
            raise ValueError("Open trade not found")
        initial_risk = trade["entry_price"] - trade["stop_loss"]
        realized_r = (price - trade["entry_price"]) / initial_risk
        self.connection.execute("""UPDATE trades SET status='CLOSED',exit_time=?,exit_price=?,exit_reason=?,realized_r=?
            WHERE id=?""", (exit_time or datetime.now(timezone.utc).isoformat(), price, reason, realized_r, trade_id))
        self.connection.commit()
        return realized_r

    def export_csv(self, path: Path):
        rows = list(self.connection.execute("SELECT * FROM trades ORDER BY id"))
        with path.open("w", newline="") as target:
            writer = csv.writer(target)
            writer.writerow([column[0] for column in self.connection.execute("SELECT * FROM trades LIMIT 0").description])
            writer.writerows([tuple(row) for row in rows])
