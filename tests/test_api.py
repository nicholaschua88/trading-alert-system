from pathlib import Path

import pytest

import api_server
from journal import Journal


def valid_config():
    return {"account":"2779.14","risk":"0.005","leverage":"1","minScore":"4","maxPositions":"3",
            "dailyLoss":"2","weeklyLoss":"5","cadence":"60","watchlist":"AAPL\nMSFT"}


def test_config_validation_normalizes_symbols():
    assert api_server.validate_config(valid_config()) == ["AAPL", "MSFT"]


def test_config_validation_rejects_risk_above_two_percent():
    payload = valid_config(); payload["risk"] = "0.03"
    with pytest.raises(ValueError): api_server.validate_config(payload)

def test_config_validation_rejects_leverage_above_ten():
    payload = valid_config(); payload["leverage"] = "11"
    with pytest.raises(ValueError): api_server.validate_config(payload)


def test_statistics_from_closed_trades(tmp_path):
    journal = Journal(tmp_path / "journal.db")
    journal.connection.executemany("""INSERT INTO trades
      (symbol,entry_time,entry_price,stop_loss,target1,target2,shares,status,realized_r)
      VALUES(?,?,?,?,?,?,?,'CLOSED',?)""", [
        ("AAPL","2026-01-01",100,99,102,103,1,2.0),
        ("MSFT","2026-01-02",100,99,102,103,1,-1.0),
    ])
    journal.connection.commit()
    result = api_server.stats(journal)
    assert result["trades"] == 2
    assert result["winRate"] == .5
    assert result["expectancy"] == .5
    assert result["profitFactor"] == 2.0
