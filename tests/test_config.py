"""Tests for configuration loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from yfinancer.config import (
    DEFAULT_HTTP_PORT,
    DEFAULT_POLLING_INTERVAL,
    MIN_POLLING_INTERVAL,
    RATE_LIMIT_DELAY_PER_TICKER,
    RATE_LIMIT_TICKER_THRESHOLD,
    Config,
    load_config,
)


class TestConfig:
    """Tests for Config dataclass."""

    def test_default_config(self) -> None:
        """Test default configuration values."""
        config = Config()
        assert config.tickers == []
        assert config.exchange_rates == []
        assert config.polling_interval == DEFAULT_POLLING_INTERVAL
        assert config.http_port == DEFAULT_HTTP_PORT

    def test_all_symbols_combines_tickers_and_fx(self) -> None:
        """Test that all_symbols returns tickers and converted exchange rates."""
        config = Config(
            tickers=["AAPL", "GOOGL"],
            exchange_rates=["EUR/USD", "GBP/USD"],
        )
        symbols = config.all_symbols
        assert "AAPL" in symbols
        assert "GOOGL" in symbols
        assert "EURUSD=X" in symbols
        assert "GBPUSD=X" in symbols
        assert len(symbols) == 4

    def test_effective_polling_interval_below_threshold(self) -> None:
        """Test polling interval when below ticker threshold."""
        config = Config(
            tickers=["AAPL", "GOOGL", "MSFT"],
            polling_interval=60,
        )
        assert config.effective_polling_interval == 60

    def test_effective_polling_interval_above_threshold(self) -> None:
        """Test polling interval adjustment when above threshold."""
        # Create config with more tickers than threshold
        tickers = [f"TICKER{i}" for i in range(15)]
        config = Config(
            tickers=tickers,
            polling_interval=60,
        )
        # Should add 2 seconds for each ticker above threshold (15 - 10 = 5)
        expected = 60 + (5 * RATE_LIMIT_DELAY_PER_TICKER)
        assert config.effective_polling_interval == expected

    def test_effective_polling_interval_minimum(self) -> None:
        """Test that effective polling interval respects minimum."""
        config = Config(
            tickers=["AAPL"],
            polling_interval=5,  # Below minimum
        )
        assert config.effective_polling_interval == MIN_POLLING_INTERVAL


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_config_from_file(self, tmp_config_file: Path) -> None:
        """Test loading configuration from file."""
        config = load_config(tmp_config_file)
        assert config.tickers == ["AAPL", "GOOGL"]
        assert config.exchange_rates == ["EUR/USD"]
        assert config.polling_interval == 30
        assert config.http_port == 9200

    def test_load_config_file_not_found(self, tmp_path: Path) -> None:
        """Test error when config file doesn't exist."""
        with pytest.raises(FileNotFoundError):
            load_config(tmp_path / "nonexistent.toml")

    def test_load_config_with_defaults(self, tmp_path: Path) -> None:
        """Test loading config with missing optional fields."""
        config_file = tmp_path / "minimal.toml"
        config_file.write_text('tickers = ["AAPL"]')
        config = load_config(config_file)
        assert config.tickers == ["AAPL"]
        assert config.exchange_rates == []
        assert config.polling_interval == DEFAULT_POLLING_INTERVAL
        assert config.http_port == DEFAULT_HTTP_PORT

    def test_load_config_empty_file(self, tmp_path: Path) -> None:
        """Test loading empty config file uses defaults."""
        config_file = tmp_path / "empty.toml"
        config_file.write_text("")
        config = load_config(config_file)
        assert config.tickers == []
        assert config.exchange_rates == []
