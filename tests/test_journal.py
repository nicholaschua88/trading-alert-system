from types import SimpleNamespace
from datetime import datetime, timezone

import pandas as pd

from journal import Journal


def test_signal_history_is_persistent_and_deduplicated(tmp_path):
    journal = Journal(tmp_path / "journal.db")
    setup = SimpleNamespace(
        symbol="CRM", timestamp=pd.Timestamp("2026-08-18 16:00:00"), score=4,
        signals={"EMA trend": True, "MACD": False, "Volume": True},
        entry_low=195.61, entry_high=196.67, stop=192.93, target1=202.56,
        target2=205.76, shares=4, max_risk=12.83, rr1=2.0,
        explanation="Daily uptrend confirmed.",
    )
    journal.record_signal(setup)
    journal.record_signal(setup)
    rows = journal.signal_history()
    assert len(rows) == 1
    assert rows[0]["symbol"] == "CRM"
    assert rows[0]["score"] == 4
    assert '"EMA trend"' in rows[0]["signals"]
    assert rows[0]["status"] == "ACTIVE"


def test_latest_scan_invalidates_only_successfully_evaluated_failed_signals(tmp_path):
    journal = Journal(tmp_path / "journal.db")
    for symbol in ("CRM", "NFLX", "MSFT"):
        setup = SimpleNamespace(
            symbol=symbol, timestamp=pd.Timestamp("2026-08-18 16:00:00"), score=4,
            signals={"EMA trend": True}, entry_low=100, entry_high=101, stop=98,
            target1=105, target2=108, shares=1, max_risk=2, rr1=2,
            explanation="Daily uptrend confirmed.")
        journal.record_signal(setup)

    changed = journal.invalidate_failed_signals({"CRM", "NFLX"}, {"NFLX"})

    statuses = {row["symbol"]: row["status"] for row in journal.signal_history()}
    assert changed == 1
    assert statuses == {"CRM": "INVALIDATED", "NFLX": "ACTIVE", "MSFT": "ACTIVE"}


def test_closed_trade_records_result_and_supplied_exit_time(tmp_path):
    journal = Journal(tmp_path / "journal.db")
    journal.connection.execute("""INSERT INTO trades
        (symbol,entry_time,entry_price,stop_loss,target1,target2,shares,status)
        VALUES('AAPL','2026-08-20T00:00:00+00:00',100,95,110,115,2,'OPEN')""")
    journal.connection.commit()
    trade_id = journal.open_trades()[0]["id"]
    result = journal.close_trade(trade_id, 110, "TP1", "2026-08-21T00:00:00+00:00")
    row = journal.connection.execute("SELECT * FROM trades WHERE id=?", (trade_id,)).fetchone()
    assert result == 2.0
    assert row["status"] == "CLOSED"
    assert row["exit_reason"] == "TP1"
    assert row["exit_time"] == "2026-08-21T00:00:00+00:00"


def test_risk_guardrail_usage_tracks_current_day_and_week(tmp_path):
    journal = Journal(tmp_path / "journal.db")
    journal.connection.executemany("""INSERT INTO trades
        (symbol,entry_time,entry_price,stop_loss,target1,target2,shares,status,exit_time,exit_price,realized_r)
        VALUES(?,?,?,?,?,?,?,'CLOSED',?,?,?)""", [
        ("AAPL", "2026-08-24T00:00:00+00:00", 100, 99, 102, 103, 1, "2026-08-26T01:00:00+00:00", 99, -1.0),
        ("CRM", "2026-08-24T00:00:00+00:00", 100, 99, 102, 103, 1, "2026-08-25T20:00:00+00:00", 99.75, -0.25),
        ("MSFT", "2026-08-24T00:00:00+00:00", 100, 99, 102, 103, 1, "2026-08-25T01:00:00+00:00", 99.5, -0.5),
        ("NVDA", "2026-08-17T00:00:00+00:00", 100, 99, 102, 103, 1, "2026-08-23T01:00:00+00:00", 98, -2.0),
    ])
    journal.connection.commit()

    usage = journal.risk_guardrail_usage(datetime(2026, 8, 26, 12, tzinfo=timezone.utc))

    assert usage == {"daily_r": -1.25, "weekly_r": -1.75,
                     "daily_usd": -1.25, "weekly_usd": -1.75}
