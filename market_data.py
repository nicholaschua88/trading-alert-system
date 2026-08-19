import time
from typing import Optional

import pandas as pd
import requests


class TwelveDataClient:
    URL = "https://api.twelvedata.com/time_series"

    def __init__(self, api_key: str, session: Optional[requests.Session] = None):
        if not api_key:
            raise ValueError("Missing TWELVE_DATA_API_KEY in .env")
        self.api_key = api_key
        self.session = session or requests.Session()

    def fetch_bars(self, symbol: str, interval: str, outputsize: int = 300) -> pd.DataFrame:
        response = self.session.get(self.URL, params={
            "symbol": symbol, "interval": interval, "outputsize": outputsize,
            "apikey": self.api_key, "format": "JSON", "timezone": "America/New_York",
        }, timeout=30)
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") == "error" or "values" not in payload:
            raise RuntimeError(f'{symbol} {interval}: {payload.get("message", payload)}')
        frame = pd.DataFrame(payload["values"])
        for column in ("open", "high", "low", "close", "volume"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame["datetime"] = pd.to_datetime(frame["datetime"])
        return (frame.sort_values("datetime").drop_duplicates("datetime")
                .dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True))

    @staticmethod
    def rate_limit_pause(index: int, total: int) -> None:
        if index % 7 == 0 and index < total:
            time.sleep(60)
