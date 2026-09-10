import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


@dataclass(frozen=True)
class Settings:
    market_data_provider: str = os.getenv("MARKET_DATA_PROVIDER", "moomoo").lower()
    moomoo_host: str = os.getenv("MOOMOO_OPEND_HOST", "127.0.0.1")
    moomoo_port: int = _int("MOOMOO_OPEND_PORT", 11111)
    moomoo_extended_hours: bool = os.getenv("MOOMOO_EXTENDED_HOURS", "false").lower() in {"1", "true", "yes"}
    twelve_data_api_key: str = os.getenv("TWELVE_DATA_API_KEY", "")
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")
    account_size: float = _float("ACCOUNT_SIZE_USD", 2856.74)
    risk_per_trade: float = _float("RISK_PER_TRADE", 0.005)
    leverage: float = _float("LEVERAGE", 1.0)
    min_score: int = _int("MIN_SCORE", 4)
    max_alerts: int = _int("MAX_ALERTS_PER_SCAN", 5)
    max_positions: int = _int("MAX_OPEN_POSITIONS", 3)
    max_daily_loss_r: float = _float("MAX_DAILY_LOSS_R", 2.0)
    max_weekly_loss_r: float = _float("MAX_WEEKLY_LOSS_R", 5.0)
    scan_interval: str = os.getenv("SCAN_INTERVAL", "1h")
    confirmation_interval: str = os.getenv("CONFIRMATION_INTERVAL", "1day")
    cadence_minutes: int = _int("CADENCE_MINUTES", 60)
    auto_scan_enabled: bool = os.getenv("AUTO_SCAN_ENABLED", "true").lower() in {"1", "true", "yes"}
    atr_multiplier: float = _float("ATR_STOP_MULTIPLIER", 1.5)
    swing_lookback: int = _int("SWING_LOOKBACK", 10)
    target1_r: float = _float("TARGET1_R", 2.0)
    target2_r: float = _float("TARGET2_R", 3.0)
    alert_cooldown_hours: int = _int("ALERT_COOLDOWN_HOURS", 20)
    watchlist_path: Path = BASE_DIR / os.getenv("WATCHLIST_FILE", "watchlist.txt")
    database_path: Path = BASE_DIR / os.getenv("DATABASE_FILE", "trading_journal.db")

    def validate(self) -> None:
        if self.account_size <= 0 or not 0 < self.risk_per_trade <= 0.02:
            raise ValueError("ACCOUNT_SIZE_USD must be positive and RISK_PER_TRADE must be in (0, 0.02]")
        if not 1 <= self.leverage <= 10:
            raise ValueError("LEVERAGE must be in [1, 10]")
        if not 1 <= self.min_score <= 5 or self.max_positions < 1:
            raise ValueError("MIN_SCORE must be 1..5 and MAX_OPEN_POSITIONS must be positive")
        if self.market_data_provider not in {"moomoo", "twelve_data"}:
            raise ValueError("MARKET_DATA_PROVIDER must be moomoo or twelve_data")


settings = Settings()
