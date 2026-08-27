from datetime import datetime
from zoneinfo import ZoneInfo

from market_data import MoomooDataClient, moomoo_symbol, snapshot_price


def test_moomoo_symbol_normalization():
    assert moomoo_symbol("aapl") == "US.AAPL"
    assert moomoo_symbol("US.NVDA") == "US.NVDA"


def test_moomoo_history_window_is_large_enough():
    assert MoomooDataClient._start_date("1h", 300) < MoomooDataClient._start_date("1h", 50)
    assert MoomooDataClient._start_date("1day", 300) < MoomooDataClient._start_date("1day", 50)


def ny_time(hour, minute=0):
    return datetime(2026, 8, 27, hour, minute, tzinfo=ZoneInfo("America/New_York"))


def test_snapshot_uses_pre_market_price_before_open():
    price, session = snapshot_price({"pre_price": 98, "last_price": 100}, ny_time(9, 15))
    assert (price, session) == (98, "PRE")


def test_snapshot_uses_regular_price_after_open():
    price, session = snapshot_price({"pre_price": 98, "last_price": 101}, ny_time(10))
    assert (price, session) == (101, "REGULAR")


def test_snapshot_falls_back_when_session_field_is_unavailable():
    price, session = snapshot_price({"pre_price": 0, "last_price": 100}, ny_time(9, 15))
    assert (price, session) == (100, "REGULAR")
