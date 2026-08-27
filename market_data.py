import math
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
import requests


def _positive_number(value) -> Optional[float]:
    """Return a usable quote value; Moomoo uses zero/NaN for unavailable sessions."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def snapshot_price(row, now=None):
    """Choose the live Moomoo field for the active US trading session."""
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("America/New_York"))
    minutes = local.hour * 60 + local.minute
    if 4 * 60 <= minutes < 9 * 60 + 30:
        candidates = (("pre_price", "PRE"), ("last_price", "REGULAR"))
    elif 9 * 60 + 30 <= minutes < 16 * 60:
        candidates = (("last_price", "REGULAR"),)
    elif 16 * 60 <= minutes < 20 * 60:
        candidates = (("after_price", "AFTER"), ("last_price", "REGULAR"))
    else:
        candidates = (("overnight_price", "OVERNIGHT"), ("after_price", "AFTER"),
                      ("last_price", "REGULAR"))
    for field, session in candidates:
        price = _positive_number(row.get(field))
        if price is not None:
            return price, session
    return None, "UNAVAILABLE"


class CachedMarketDataClient:
    """Persist bars locally and refresh only when a timeframe is stale."""
    def __init__(self, client, cache_dir: Path):
        self.client, self.cache_dir = client, cache_dir
        self._downloaded_since_pause = False
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, symbol: str, interval: str) -> Path:
        safe = symbol.upper().replace(".", "_").replace("/", "_")
        return self.cache_dir / f"{safe}_{interval.lower()}.csv"

    def fetch_bars(self, symbol: str, interval: str, outputsize: int = 300) -> pd.DataFrame:
        path = self._path(symbol, interval)
        cached = pd.read_csv(path, parse_dates=["datetime"]) if path.exists() else pd.DataFrame()
        ttl = 30 * 60 if interval.lower() in {"1h", "60m"} else 6 * 60 * 60
        if path.exists() and time.time() - path.stat().st_mtime < ttl and len(cached) >= outputsize:
            return cached.tail(outputsize).reset_index(drop=True)
        try:
            downloaded = self.client.fetch_bars(symbol, interval, outputsize)
            self._downloaded_since_pause = True
            merged = pd.concat([cached, downloaded], ignore_index=True) if not cached.empty else downloaded
            merged = merged.sort_values("datetime").drop_duplicates("datetime", keep="last")
            merged.to_csv(path, index=False)
            return merged.tail(outputsize).reset_index(drop=True)
        except Exception:
            if len(cached) >= 55:
                return cached.tail(outputsize).reset_index(drop=True)
            raise

    def rate_limit_pause(self, index: int, total: int) -> None:
        if self._downloaded_since_pause:
            self.client.rate_limit_pause(index, total)
            self._downloaded_since_pause = False

    def fetch_quotes(self, symbols):
        """Live quotes deliberately bypass the historical-candle cache."""
        method = getattr(self.client, "fetch_quotes", None)
        return method(symbols) if method else {}

    def warm(self, symbols, intervals=("1h", "1day"), outputsize: int = 300):
        jobs = [(symbol, interval) for symbol in symbols for interval in intervals]
        for index, (symbol, interval) in enumerate(jobs, 1):
            self.fetch_bars(symbol, interval, outputsize)
            self.rate_limit_pause(index, len(jobs))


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


def moomoo_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    return symbol if "." in symbol else f"US.{symbol}"


class MoomooDataClient:
    """Read-only market-data adapter for a locally running Moomoo OpenD."""
    def __init__(self, host: str = "127.0.0.1", port: int = 11111, extended_hours: bool = False):
        self.host, self.port, self.extended_hours = host, port, extended_hours

    @staticmethod
    def _kind(interval: str):
        from moomoo import KLType
        mapping = {"1h": KLType.K_60M, "60m": KLType.K_60M, "1day": KLType.K_DAY, "1d": KLType.K_DAY}
        if interval.lower() not in mapping:
            raise ValueError(f"Moomoo provider does not support configured interval: {interval}")
        return mapping[interval.lower()]

    @staticmethod
    def _start_date(interval: str, outputsize: int) -> str:
        # Include weekends/holidays, then retain the requested number of completed bars.
        days = math.ceil(outputsize / 6.5 * 1.7) + 20 if interval.lower() in {"1h", "60m"} else math.ceil(outputsize * 1.7) + 20
        return (date.today() - timedelta(days=days)).isoformat()

    def fetch_bars(self, symbol: str, interval: str, outputsize: int = 300) -> pd.DataFrame:
        from moomoo import AuType, OpenQuoteContext, RET_OK
        context = OpenQuoteContext(host=self.host, port=self.port)
        pages, page_key = [], None
        try:
            while True:
                ret, data, page_key = context.request_history_kline(
                    code=moomoo_symbol(symbol), start=self._start_date(interval, outputsize),
                    end=date.today().isoformat(), ktype=self._kind(interval), autype=AuType.QFQ,
                    max_count=min(1000, max(outputsize, 100)), page_req_key=page_key,
                    extended_time=self.extended_hours,
                )
                if ret != RET_OK:
                    raise RuntimeError(f"{symbol} {interval}: {data}")
                pages.append(data)
                if page_key is None:
                    break
        finally:
            context.close()
        frame = pd.concat(pages, ignore_index=True) if pages else pd.DataFrame()
        if frame.empty:
            raise RuntimeError(f"{symbol} {interval}: no bars returned")
        frame = frame.rename(columns={"time_key": "datetime"})
        for column in ("open", "high", "low", "close", "volume"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame["datetime"] = pd.to_datetime(frame["datetime"])
        return (frame.sort_values("datetime").drop_duplicates("datetime")
                .dropna(subset=["open", "high", "low", "close"]).tail(outputsize).reset_index(drop=True))

    def fetch_quotes(self, symbols):
        """Return uncached session-aware snapshots keyed by the app's ticker symbol."""
        from moomoo import OpenQuoteContext, RET_OK
        symbols = list(symbols)
        if not symbols:
            return {}
        context = OpenQuoteContext(host=self.host, port=self.port)
        try:
            ret, data = context.get_market_snapshot([moomoo_symbol(symbol) for symbol in symbols])
            if ret != RET_OK:
                raise RuntimeError(f"Moomoo snapshots: {data}")
        finally:
            context.close()
        by_code = {str(row["code"]): row for _, row in data.iterrows()}
        quotes = {}
        for symbol in symbols:
            row = by_code.get(moomoo_symbol(symbol))
            if row is None:
                continue
            price, session = snapshot_price(row)
            if price is not None:
                quotes[symbol] = {"price": price, "session": session,
                                  "updated_at": str(row.get("update_time", ""))}
        return quotes

    @staticmethod
    def rate_limit_pause(index: int, total: int) -> None:
        if index < total:
            time.sleep(1.1)


def create_market_data_client(cfg):
    if cfg.market_data_provider == "moomoo":
        client = MoomooDataClient(cfg.moomoo_host, cfg.moomoo_port, cfg.moomoo_extended_hours)
    else:
        client = TwelveDataClient(cfg.twelve_data_api_key)
    from config import BASE_DIR
    return CachedMarketDataClient(client, BASE_DIR / "data" / "market")
