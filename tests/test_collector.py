"""Tests for Prometheus collector."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import MagicMock

import pytest

from yfinancer.collector import YFinanceCollector
from yfinancer.config import Config
from yfinancer.fetcher import TickerData, YFinanceFetcher


class TestYFinanceCollector:
    """Tests for YFinanceCollector class."""

    def test_collector_initialization(
        self, sample_config: Config, mock_fetcher: MagicMock
    ) -> None:
        """Test collector initialization."""
        collector = YFinanceCollector(sample_config, mock_fetcher)
        assert collector._config == sample_config
        assert collector._fetcher == mock_fetcher
        assert collector._scrape_count == 0

    def test_collect_increments_scrape_count(
        self, sample_config: Config, mock_fetcher: MagicMock
    ) -> None:
        """Test that collect() increments scrape count."""
        collector = YFinanceCollector(sample_config, mock_fetcher)

        # Consume the generator
        list(collector.collect())
        assert collector._scrape_count == 1

        list(collector.collect())
        assert collector._scrape_count == 2

    def test_collect_yields_stock_metrics(
        self, sample_config: Config, mock_fetcher: MagicMock
    ) -> None:
        """Test that collect() yields stock metrics."""
        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        metric_names = [m.name for m in metrics]
        assert "yfinancer_stock_price" in metric_names
        assert "yfinancer_stock_previous_close" in metric_names
        assert "yfinancer_stock_day_high" in metric_names
        assert "yfinancer_stock_day_low" in metric_names
        assert "yfinancer_stock_open" in metric_names
        assert "yfinancer_stock_volume" in metric_names
        assert "yfinancer_stock_market_cap" in metric_names
        assert "yfinancer_stock_price_change" in metric_names
        assert "yfinancer_stock_price_change_percent" in metric_names

    def test_collect_yields_exchange_rate_metrics(
        self, sample_config: Config, mock_fetcher: MagicMock
    ) -> None:
        """Test that collect() yields exchange rate metrics."""
        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        metric_names = [m.name for m in metrics]
        assert "yfinancer_exchange_rate" in metric_names
        assert "yfinancer_exchange_rate_previous_close" in metric_names

    def test_collect_yields_metadata_metrics(
        self, sample_config: Config, mock_fetcher: MagicMock
    ) -> None:
        """Test that collect() yields metadata metrics."""
        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        metric_names = [m.name for m in metrics]
        assert "yfinancer_up" in metric_names
        assert "yfinancer_scrapes_total" in metric_names
        assert "yfinancer_tickers_configured" in metric_names
        assert "yfinancer_exchange_rates_configured" in metric_names
        assert "yfinancer_fetch_errors" in metric_names
        assert "yfinancer_ticker_error" in metric_names

    def test_stock_price_metric_value(
        self, sample_config: Config, sample_ticker_data: TickerData
    ) -> None:
        """Test that stock price metric has correct value."""
        mock_fetcher = MagicMock(spec=YFinanceFetcher)
        mock_fetcher.fetch_all.return_value = [sample_ticker_data]

        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        price_metric = next(m for m in metrics if m.name == "yfinancer_stock_price")
        assert len(price_metric.samples) == 1
        assert price_metric.samples[0].value == 150.0

    def test_price_change_calculation(
        self, sample_config: Config, sample_ticker_data: TickerData
    ) -> None:
        """Test that price change is calculated correctly."""
        mock_fetcher = MagicMock(spec=YFinanceFetcher)
        mock_fetcher.fetch_all.return_value = [sample_ticker_data]

        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        price_change = next(m for m in metrics if m.name == "yfinancer_stock_price_change")
        price_change_pct = next(
            m for m in metrics if m.name == "yfinancer_stock_price_change_percent"
        )

        # 150 - 148 = 2
        assert price_change.samples[0].value == 2.0
        # (2 / 148) * 100 ≈ 1.35%
        assert abs(price_change_pct.samples[0].value - 1.3513513513513513) < 0.0001

    def test_exchange_rate_pair_label(
        self, sample_config: Config, sample_fx_data: TickerData
    ) -> None:
        """Test that exchange rate pair label is formatted correctly."""
        mock_fetcher = MagicMock(spec=YFinanceFetcher)
        mock_fetcher.fetch_all.return_value = [sample_fx_data]

        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        rate_metric = next(m for m in metrics if m.name == "yfinancer_exchange_rate")
        assert len(rate_metric.samples) == 1
        # Check the pair label is formatted as EUR/USD
        labels = rate_metric.samples[0].labels
        assert labels["pair"] == "EUR/USD"

    def test_fetch_errors_count(self, sample_config: Config) -> None:
        """Test that fetch errors are counted correctly."""
        error_data = TickerData(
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

        mock_fetcher = MagicMock(spec=YFinanceFetcher)
        mock_fetcher.fetch_all.return_value = [error_data]

        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        errors_metric = next(m for m in metrics if m.name == "yfinancer_fetch_errors")
        assert errors_metric.samples[0].value == 1

        ticker_error = next(m for m in metrics if m.name == "yfinancer_ticker_error")
        assert ticker_error.samples[0].value == 1

    def test_up_metric_always_one(self, sample_config: Config, mock_fetcher: MagicMock) -> None:
        """Test that up metric is always 1."""
        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        up_metric = next(m for m in metrics if m.name == "yfinancer_up")
        assert up_metric.samples[0].value == 1

    def test_configured_counts(self, sample_config: Config, mock_fetcher: MagicMock) -> None:
        """Test that configured ticker/fx counts are correct."""
        collector = YFinanceCollector(sample_config, mock_fetcher)
        metrics = list(collector.collect())

        tickers_metric = next(m for m in metrics if m.name == "yfinancer_tickers_configured")
        fx_metric = next(m for m in metrics if m.name == "yfinancer_exchange_rates_configured")

        assert tickers_metric.samples[0].value == 3  # AAPL, GOOGL, MSFT
        assert fx_metric.samples[0].value == 2  # EUR/USD, GBP/USD
