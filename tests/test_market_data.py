from market_data import MoomooDataClient, moomoo_symbol


def test_moomoo_symbol_normalization():
    assert moomoo_symbol("aapl") == "US.AAPL"
    assert moomoo_symbol("US.NVDA") == "US.NVDA"


def test_moomoo_history_window_is_large_enough():
    assert MoomooDataClient._start_date("1h", 300) < MoomooDataClient._start_date("1h", 50)
    assert MoomooDataClient._start_date("1day", 300) < MoomooDataClient._start_date("1day", 50)
