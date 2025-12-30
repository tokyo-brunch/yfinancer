"""Pytest fixtures for yfinancer tests."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from yfinancer.config import Config
from yfinancer.fetcher import TickerData, YFinanceFetcher


@pytest.fixture
def sample_config() -> Config:
    """Create a sample configuration for testing."""
    return Config(
        tickers=["AAPL", "GOOGL", "MSFT"],
        exchange_rates=["EUR/USD", "GBP/USD"],
        polling_interval=60,
        http_port=9100,
    )


@pytest.fixture
def sample_ticker_data() -> TickerData:
    """Create sample ticker data for testing."""
    return TickerData(
        symbol="AAPL",
        name="Apple Inc.",
        currency="USD",
        current_price=150.0,
        previous_close=148.0,
        open_price=149.0,
        day_high=152.0,
        day_low=147.0,
        volume=1000000,
        market_cap=2500000000000,
        fifty_day_average=145.0,
        two_hundred_day_average=140.0,
        is_exchange_rate=False,
        last_updated=datetime.now(),
    )


@pytest.fixture
def sample_fx_data() -> TickerData:
    """Create sample exchange rate data for testing."""
    return TickerData(
        symbol="EURUSD=X",
        name="EUR/USD",
        currency="USD",
        current_price=1.08,
        previous_close=1.07,
        open_price=1.075,
        day_high=1.085,
        day_low=1.070,
        volume=None,
        market_cap=None,
        fifty_day_average=None,
        two_hundred_day_average=None,
        is_exchange_rate=True,
        last_updated=datetime.now(),
    )


@pytest.fixture
def mock_yfinance_info() -> dict[str, Any]:
    """Create mock yfinance ticker info."""
    return {
        "shortName": "Apple Inc.",
        "currency": "USD",
        "regularMarketPrice": 150.0,
        "previousClose": 148.0,
        "regularMarketOpen": 149.0,
        "regularMarketDayHigh": 152.0,
        "regularMarketDayLow": 147.0,
        "regularMarketVolume": 1000000,
        "marketCap": 2500000000000,
        "fiftyDayAverage": 145.0,
        "twoHundredDayAverage": 140.0,
    }


@pytest.fixture
def tmp_config_file(tmp_path: Path) -> Path:
    """Create a temporary config file for testing."""
    config_content = """
tickers = ["AAPL", "GOOGL"]
exchange_rates = ["EUR/USD"]
polling_interval = 30
http_port = 9200
"""
    config_file = tmp_path / "yfinancer.toml"
    config_file.write_text(config_content)
    return config_file


@pytest.fixture
def mock_fetcher(sample_ticker_data: TickerData, sample_fx_data: TickerData) -> MagicMock:
    """Create a mock fetcher for testing."""
    fetcher = MagicMock(spec=YFinanceFetcher)
    fetcher.fetch_all.return_value = [sample_ticker_data, sample_fx_data]
    return fetcher
