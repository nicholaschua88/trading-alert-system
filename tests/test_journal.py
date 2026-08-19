from types import SimpleNamespace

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
