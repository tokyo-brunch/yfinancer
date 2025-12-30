"""Configuration loader for yfinancer."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path("/etc/yfinancer/yfinancer.toml")
DEFAULT_POLLING_INTERVAL = 60  # seconds
DEFAULT_HTTP_PORT = 9100
MIN_POLLING_INTERVAL = 10  # minimum seconds between polls
RATE_LIMIT_TICKER_THRESHOLD = 10  # adjust interval after this many tickers
RATE_LIMIT_DELAY_PER_TICKER = 2  # additional seconds per ticker above threshold


@dataclass
class Config:
    """Application configuration."""

    tickers: list[str] = field(default_factory=list)
    exchange_rates: list[str] = field(default_factory=list)
    polling_interval: int = DEFAULT_POLLING_INTERVAL
    http_port: int = DEFAULT_HTTP_PORT

    @property
    def all_symbols(self) -> list[str]:
        """Return all symbols to fetch (tickers + exchange rate symbols)."""
        # Exchange rates use format like "EURUSD=X" for EUR/USD
        fx_symbols = [f"{rate.replace('/', '')}=X" for rate in self.exchange_rates]
        return self.tickers + fx_symbols

    @property
    def effective_polling_interval(self) -> int:
        """Calculate adjusted polling interval based on ticker count."""
        total_symbols = len(self.all_symbols)

        if total_symbols <= RATE_LIMIT_TICKER_THRESHOLD:
            return max(self.polling_interval, MIN_POLLING_INTERVAL)

        # Add delay for each ticker above threshold to avoid rate limiting
        extra_delay = (total_symbols - RATE_LIMIT_TICKER_THRESHOLD) * RATE_LIMIT_DELAY_PER_TICKER
        adjusted = self.polling_interval + extra_delay

        return max(adjusted, MIN_POLLING_INTERVAL)


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> Config:
    """Load configuration from TOML file.

    Args:
        config_path: Path to the configuration file.

    Returns:
        Config object with loaded settings.

    Raises:
        FileNotFoundError: If config file doesn't exist.
        tomllib.TOMLDecodeError: If config file is malformed.
    """
    with open(config_path, "rb") as f:
        data: dict[str, Any] = tomllib.load(f)

    return Config(
        tickers=data.get("tickers", []),
        exchange_rates=data.get("exchange_rates", []),
        polling_interval=data.get("polling_interval", DEFAULT_POLLING_INTERVAL),
        http_port=data.get("http_port", DEFAULT_HTTP_PORT),
    )
