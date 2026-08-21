from datetime import datetime
from zoneinfo import ZoneInfo

from api_server import hourly_market_slot


NY = ZoneInfo("America/New_York")


def test_hourly_slot_after_completed_bar():
    assert hourly_market_slot(datetime(2026, 8, 21, 10, 34, tzinfo=NY)) is None
    assert hourly_market_slot(datetime(2026, 8, 21, 10, 35, tzinfo=NY)) == "2026-08-21-10"
    assert hourly_market_slot(datetime(2026, 8, 21, 16, 5, tzinfo=NY)) == "2026-08-21-close"


def test_hourly_slot_skips_weekends_and_closed_market():
    assert hourly_market_slot(datetime(2026, 8, 22, 11, 35, tzinfo=NY)) is None
    assert hourly_market_slot(datetime(2026, 8, 21, 9, 35, tzinfo=NY)) is None
