"""Tests for yfinance data fetcher."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from yfinancer.fetcher import (
    CACHE_EXPIRY_MINUTES,
    MAX_RETRIES,
    CachedData,
    TickerData,
    YFinanceFetcher,
)


class TestTickerData:
    """Tests for TickerData dataclass."""

    def test_ticker_data_creation(self, sample_ticker_data: TickerData) -> None:
        """Test creating ticker data."""
        assert sample_ticker_data.symbol == "AAPL"
        assert sample_ticker_data.current_price == 150.0
        assert sample_ticker_data.is_exchange_rate is False
        assert sample_ticker_data.fetch_error is None

    def test_ticker_data_with_error(self) -> None:
        """Test creating ticker data with error."""
        data = TickerData(
            symbol="INVALID",
            name="INVALID",
            currency="",
            current_price=None,
            previous_close=None,
            open_price=None,
            day_high=None,
            day_low=None,
            volume=None,
            market_cap=None,
            fifty_day_average=None,
            two_hundred_day_average=None,
            is_exchange_rate=False,
            last_updated=datetime.now(),
            fetch_error="Symbol not found",
        )
        assert data.fetch_error == "Symbol not found"
        assert data.current_price is None


class TestYFinanceFetcher:
    """Tests for YFinanceFetcher class."""

    def test_fetcher_initialization(self) -> None:
        """Test fetcher initialization."""
        fetcher = YFinanceFetcher()
        assert fetcher._request_delay == 2
        assert fetcher._cache == {}

    def test_fetcher_custom_settings(self) -> None:
        """Test fetcher with custom settings."""
        fetcher = YFinanceFetcher(request_delay=5, cache_expiry_minutes=10)
        assert fetcher._request_delay == 5
        assert fetcher._cache_expiry == timedelta(minutes=10)

    @patch("yfinancer.fetcher.yf.Ticker")
    def test_fetch_single_success(
        self, mock_ticker_class: MagicMock, mock_yfinance_info: dict[str, Any]
    ) -> None:
        """Test successful fetch of single ticker."""
        mock_ticker = MagicMock()
        mock_ticker.info = mock_yfinance_info
        mock_ticker_class.return_value = mock_ticker

        fetcher = YFinanceFetcher(request_delay=0)
        data = fetcher.fetch("AAPL")

        assert data.symbol == "AAPL"
        assert data.current_price == 150.0
        assert data.name == "Apple Inc."
        assert data.fetch_error is None

    @patch("yfinancer.fetcher.yf.Ticker")
    def test_fetch_caches_result(
        self, mock_ticker_class: MagicMock, mock_yfinance_info: dict[str, Any]
    ) -> None:
        """Test that successful fetches are cached."""
        mock_ticker = MagicMock()
        mock_ticker.info = mock_yfinance_info
        mock_ticker_class.return_value = mock_ticker

        fetcher = YFinanceFetcher(request_delay=0)
        fetcher.fetch("AAPL")

        assert "AAPL" in fetcher._cache
        assert fetcher._cache["AAPL"].data.current_price == 150.0

    @patch("yfinancer.fetcher.yf.Ticker")
    def test_fetch_uses_cache(
        self, mock_ticker_class: MagicMock, mock_yfinance_info: dict[str, Any]
    ) -> None:
        """Test that cached data is used when valid."""
        mock_ticker = MagicMock()
        mock_ticker.info = mock_yfinance_info
        mock_ticker_class.return_value = mock_ticker

        fetcher = YFinanceFetcher(request_delay=0)
        fetcher.fetch("AAPL")
        fetcher.fetch("AAPL")

        # Should only call yfinance once due to caching
        assert mock_ticker_class.call_count == 1

    @patch("yfinancer.fetcher.yf.Ticker")
    def test_fetch_force_refresh_bypasses_cache(
        self, mock_ticker_class: MagicMock, mock_yfinance_info: dict[str, Any]
    ) -> None:
        """Test that force_refresh bypasses cache."""
        mock_ticker = MagicMock()
        mock_ticker.info = mock_yfinance_info
        mock_ticker_class.return_value = mock_ticker

        fetcher = YFinanceFetcher(request_delay=0)
        fetcher.fetch("AAPL")
        fetcher.fetch("AAPL", force_refresh=True)

        # Should call yfinance twice
        assert mock_ticker_class.call_count == 2

    @patch("yfinancer.fetcher.yf.Ticker")
    @patch("yfinancer.fetcher.time.sleep")
    def test_fetch_retries_on_error(
        self, mock_sleep: MagicMock, mock_ticker_class: MagicMock
    ) -> None:
        """Test retry logic on fetch error."""
        mock_ticker = MagicMock()
        # Make accessing .info raise an exception
        type(mock_ticker).info = property(
            lambda self: (_ for _ in ()).throw(Exception("API error"))
        )
        mock_ticker_class.return_value = mock_ticker

        fetcher = YFinanceFetcher(request_delay=0)
        data = fetcher.fetch("INVALID")

        assert data.fetch_error is not None
        assert mock_ticker_class.call_count == MAX_RETRIES

    def test_fetch_all(self) -> None:
        """Test fetching multiple symbols."""
        fetcher = YFinanceFetcher(request_delay=0)

        with patch.object(fetcher, "fetch") as mock_fetch:
            mock_fetch.return_value = MagicMock(spec=TickerData)
            fetcher.fetch_all(["AAPL", "GOOGL", "MSFT"])

            assert mock_fetch.call_count == 3

    def test_clear_cache(self) -> None:
        """Test clearing cache."""
        fetcher = YFinanceFetcher()
        fetcher._cache["AAPL"] = CachedData(
            data=MagicMock(spec=TickerData),
            expires_at=datetime.now() + timedelta(minutes=5),
        )

        fetcher.clear_cache()
        assert fetcher._cache == {}

    def test_is_cache_valid_expired(self) -> None:
        """Test cache validity check for expired data."""
        fetcher = YFinanceFetcher()
        fetcher._cache["AAPL"] = CachedData(
            data=MagicMock(spec=TickerData),
            expires_at=datetime.now() - timedelta(minutes=1),
        )

        assert fetcher._is_cache_valid("AAPL") is False

    def test_is_cache_valid_not_expired(self) -> None:
        """Test cache validity check for valid data."""
        fetcher = YFinanceFetcher()
        fetcher._cache["AAPL"] = CachedData(
            data=MagicMock(spec=TickerData),
            expires_at=datetime.now() + timedelta(minutes=5),
        )

        assert fetcher._is_cache_valid("AAPL") is True

    @patch("yfinancer.fetcher.yf.Ticker")
    def test_fetch_exchange_rate(
        self, mock_ticker_class: MagicMock, mock_yfinance_info: dict[str, Any]
    ) -> None:
        """Test fetching exchange rate symbol."""
        mock_ticker = MagicMock()
        mock_ticker.info = mock_yfinance_info
        mock_ticker_class.return_value = mock_ticker

        fetcher = YFinanceFetcher(request_delay=0)
        data = fetcher.fetch("EURUSD=X")

        assert data.is_exchange_rate is True
