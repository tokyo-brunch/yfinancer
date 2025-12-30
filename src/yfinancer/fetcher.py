"""Yahoo Finance data fetcher with rate limiting and caching."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

import yfinance as yf

from yfinancer.logging import get_logger

logger = get_logger(__name__)

# Rate limiting settings
REQUEST_DELAY_SECONDS = 2  # Delay between individual ticker requests
CACHE_EXPIRY_MINUTES = 5  # Cache validity period
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 2  # Exponential backoff base


@dataclass
class TickerData:
    """Container for fetched ticker data."""

    symbol: str
    name: str
    currency: str
    current_price: Optional[float]
    previous_close: Optional[float]
    open_price: Optional[float]
    day_high: Optional[float]
    day_low: Optional[float]
    volume: Optional[int]
    market_cap: Optional[float]
    fifty_day_average: Optional[float]
    two_hundred_day_average: Optional[float]
    is_exchange_rate: bool
    last_updated: datetime
    fetch_error: Optional[str] = None


@dataclass
class CachedData:
    """Cached ticker data with expiry."""

    data: TickerData
    expires_at: datetime


class YFinanceFetcher:
    """Fetcher for Yahoo Finance data with caching and rate limiting."""

    def __init__(
        self,
        request_delay: float = REQUEST_DELAY_SECONDS,
        cache_expiry_minutes: int = CACHE_EXPIRY_MINUTES,
    ):
        self._request_delay = request_delay
        self._cache_expiry = timedelta(minutes=cache_expiry_minutes)
        self._cache: dict[str, CachedData] = {}
        self._last_request_time: Optional[datetime] = None

    def _wait_for_rate_limit(self) -> None:
        """Wait if needed to respect rate limits."""
        if self._last_request_time is None:
            return

        elapsed = (datetime.now() - self._last_request_time).total_seconds()
        if elapsed < self._request_delay:
            time.sleep(self._request_delay - elapsed)

    def _is_cache_valid(self, symbol: str) -> bool:
        """Check if cached data for symbol is still valid."""
        if symbol not in self._cache:
            return False
        return datetime.now() < self._cache[symbol].expires_at

    def _fetch_single(self, symbol: str) -> TickerData:
        """Fetch data for a single ticker with retry logic."""
        is_fx = symbol.endswith("=X")
        logger.info("Fetching ticker data", symbol=symbol, is_exchange_rate=is_fx)

        for attempt in range(MAX_RETRIES):
            try:
                self._wait_for_rate_limit()

                ticker = yf.Ticker(symbol)
                self._last_request_time = datetime.now()

                info = ticker.info
                logger.info(
                    "Ticker data fetched successfully",
                    symbol=symbol,
                    price=info.get("regularMarketPrice") or info.get("currentPrice"),
                )

                return TickerData(
                    symbol=symbol,
                    name=info.get("shortName", symbol),
                    currency=info.get("currency", "USD"),
                    current_price=info.get("regularMarketPrice") or info.get("currentPrice"),
                    previous_close=info.get("previousClose"),
                    open_price=info.get("regularMarketOpen") or info.get("open"),
                    day_high=info.get("regularMarketDayHigh") or info.get("dayHigh"),
                    day_low=info.get("regularMarketDayLow") or info.get("dayLow"),
                    volume=info.get("regularMarketVolume") or info.get("volume"),
                    market_cap=info.get("marketCap"),
                    fifty_day_average=info.get("fiftyDayAverage"),
                    two_hundred_day_average=info.get("twoHundredDayAverage"),
                    is_exchange_rate=is_fx,
                    last_updated=datetime.now(),
                )

            except Exception as e:
                logger.warning(
                    "Fetch attempt failed",
                    symbol=symbol,
                    attempt=attempt + 1,
                    max_retries=MAX_RETRIES,
                    error=str(e),
                )
                if attempt < MAX_RETRIES - 1:
                    # Exponential backoff
                    backoff = RETRY_BACKOFF_BASE**attempt
                    time.sleep(backoff)
                else:
                    # Return error data on final failure
                    return TickerData(
                        symbol=symbol,
                        name=symbol,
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
                        is_exchange_rate=is_fx,
                        last_updated=datetime.now(),
                        fetch_error=str(e),
                    )

        # Should not reach here, but return error data as fallback
        return TickerData(
            symbol=symbol,
            name=symbol,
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
            is_exchange_rate=is_fx,
            last_updated=datetime.now(),
            fetch_error="Max retries exceeded",
        )

    def fetch(self, symbol: str, force_refresh: bool = False) -> TickerData:
        """Fetch ticker data, using cache if available and valid."""
        if not force_refresh and self._is_cache_valid(symbol):
            logger.debug("Using cached data", symbol=symbol)
            return self._cache[symbol].data

        data = self._fetch_single(symbol)

        # Only cache successful fetches
        if data.fetch_error is None:
            self._cache[symbol] = CachedData(
                data=data,
                expires_at=datetime.now() + self._cache_expiry,
            )

        return data

    def fetch_all(self, symbols: list[str], force_refresh: bool = False) -> list[TickerData]:
        """Fetch data for all symbols."""
        logger.info("Starting batch fetch", symbol_count=len(symbols), force_refresh=force_refresh)
        results = []
        for symbol in symbols:
            results.append(self.fetch(symbol, force_refresh))
        error_count = sum(1 for r in results if r.fetch_error is not None)
        logger.info(
            "Batch fetch completed",
            symbol_count=len(symbols),
            success_count=len(symbols) - error_count,
            error_count=error_count,
        )
        return results

    def clear_cache(self) -> None:
        """Clear all cached data."""
        self._cache.clear()
