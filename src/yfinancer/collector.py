"""Prometheus custom collector for yfinance metrics."""

from __future__ import annotations

from typing import Iterator

from prometheus_client.core import GaugeMetricFamily
from prometheus_client.registry import Collector

from yfinancer.config import Config
from yfinancer.fetcher import TickerData, YFinanceFetcher
from yfinancer.logging import get_logger

logger = get_logger(__name__)


class YFinanceCollector(Collector):
    """Custom Prometheus collector for Yahoo Finance data.

    Following Prometheus best practices:
    - Create new metrics on each scrape
    - Use snake_case metric names prefixed with exporter name
    - Include help text for all metrics
    - Use labels for multi-dimensional data
    """

    METRIC_PREFIX = "yfinancer"

    def __init__(self, config: Config, fetcher: YFinanceFetcher):
        self._config = config
        self._fetcher = fetcher
        self._scrape_count = 0

    def collect(self) -> Iterator[GaugeMetricFamily]:
        """Collect metrics from Yahoo Finance.

        Yields Prometheus metric families for all configured tickers.
        """
        self._scrape_count += 1
        logger.info(
            "Prometheus scrape started",
            scrape_number=self._scrape_count,
            total_symbols=len(self._config.all_symbols),
        )

        # Fetch all ticker data
        all_data = self._fetcher.fetch_all(self._config.all_symbols)

        # Separate stocks and exchange rates
        stocks = [d for d in all_data if not d.is_exchange_rate]
        exchange_rates = [d for d in all_data if d.is_exchange_rate]

        # Yield stock metrics
        yield from self._collect_stock_metrics(stocks)

        # Yield exchange rate metrics
        yield from self._collect_exchange_rate_metrics(exchange_rates)

        # Yield scrape metadata metrics
        yield from self._collect_scrape_metrics(all_data)

        error_count = sum(1 for d in all_data if d.fetch_error is not None)
        logger.info(
            "Prometheus scrape completed",
            scrape_number=self._scrape_count,
            stocks_count=len(stocks),
            exchange_rates_count=len(exchange_rates),
            error_count=error_count,
        )

    def _collect_stock_metrics(self, stocks: list[TickerData]) -> Iterator[GaugeMetricFamily]:
        """Collect metrics for stock tickers."""

        # Current price
        price = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_price",
            "Current stock price in the stock's currency",
            labels=["symbol", "name", "currency"],
        )
        for stock in stocks:
            if stock.current_price is not None:
                price.add_metric(
                    [stock.symbol, stock.name, stock.currency],
                    stock.current_price,
                )
        yield price

        # Previous close
        prev_close = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_previous_close",
            "Previous closing price",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.previous_close is not None:
                prev_close.add_metric([stock.symbol], stock.previous_close)
        yield prev_close

        # Day high
        day_high = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_day_high",
            "Highest price during current trading day",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.day_high is not None:
                day_high.add_metric([stock.symbol], stock.day_high)
        yield day_high

        # Day low
        day_low = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_day_low",
            "Lowest price during current trading day",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.day_low is not None:
                day_low.add_metric([stock.symbol], stock.day_low)
        yield day_low

        # Open price
        open_price = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_open",
            "Opening price for current trading day",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.open_price is not None:
                open_price.add_metric([stock.symbol], stock.open_price)
        yield open_price

        # Volume
        volume = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_volume",
            "Trading volume for current day",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.volume is not None:
                volume.add_metric([stock.symbol], float(stock.volume))
        yield volume

        # Market cap
        market_cap = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_market_cap",
            "Market capitalization in stock's currency",
            labels=["symbol", "currency"],
        )
        for stock in stocks:
            if stock.market_cap is not None:
                market_cap.add_metric([stock.symbol, stock.currency], stock.market_cap)
        yield market_cap

        # 50-day moving average
        fifty_day_avg = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_fifty_day_average",
            "50-day moving average price",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.fifty_day_average is not None:
                fifty_day_avg.add_metric([stock.symbol], stock.fifty_day_average)
        yield fifty_day_avg

        # 200-day moving average
        two_hundred_day_avg = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_two_hundred_day_average",
            "200-day moving average price",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.two_hundred_day_average is not None:
                two_hundred_day_avg.add_metric([stock.symbol], stock.two_hundred_day_average)
        yield two_hundred_day_avg

        # Price change from previous close (calculated)
        price_change = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_price_change",
            "Price change from previous close (absolute)",
            labels=["symbol"],
        )
        price_change_pct = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_stock_price_change_percent",
            "Price change from previous close (percentage)",
            labels=["symbol"],
        )
        for stock in stocks:
            if stock.current_price is not None and stock.previous_close is not None:
                change = stock.current_price - stock.previous_close
                change_pct = (change / stock.previous_close) * 100
                price_change.add_metric([stock.symbol], change)
                price_change_pct.add_metric([stock.symbol], change_pct)
        yield price_change
        yield price_change_pct

    def _collect_exchange_rate_metrics(
        self, exchange_rates: list[TickerData]
    ) -> Iterator[GaugeMetricFamily]:
        """Collect metrics for exchange rates."""

        # Exchange rate
        rate = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_exchange_rate",
            "Exchange rate value",
            labels=["symbol", "pair"],
        )
        for fx in exchange_rates:
            if fx.current_price is not None:
                # Convert EURUSD=X back to EUR/USD for readability
                pair = fx.symbol.replace("=X", "")
                if len(pair) == 6:
                    pair = f"{pair[:3]}/{pair[3:]}"
                rate.add_metric([fx.symbol, pair], fx.current_price)
        yield rate

        # Exchange rate previous close
        fx_prev_close = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_exchange_rate_previous_close",
            "Exchange rate previous close",
            labels=["symbol"],
        )
        for fx in exchange_rates:
            if fx.previous_close is not None:
                fx_prev_close.add_metric([fx.symbol], fx.previous_close)
        yield fx_prev_close

    def _collect_scrape_metrics(self, all_data: list[TickerData]) -> Iterator[GaugeMetricFamily]:
        """Collect scrape-related metadata metrics."""

        # Up metric (1 if exporter is working)
        up = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_up",
            "Whether the yfinancer exporter is up and running",
        )
        up.add_metric([], 1)
        yield up

        # Total scrapes counter
        scrapes = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_scrapes_total",
            "Total number of scrapes performed",
        )
        scrapes.add_metric([], self._scrape_count)
        yield scrapes

        # Tickers configured
        tickers_configured = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_tickers_configured",
            "Number of tickers configured for monitoring",
        )
        tickers_configured.add_metric([], len(self._config.tickers))
        yield tickers_configured

        # Exchange rates configured
        fx_configured = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_exchange_rates_configured",
            "Number of exchange rates configured for monitoring",
        )
        fx_configured.add_metric([], len(self._config.exchange_rates))
        yield fx_configured

        # Fetch errors
        errors = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_fetch_errors",
            "Number of tickers with fetch errors in last scrape",
        )
        error_count = sum(1 for d in all_data if d.fetch_error is not None)
        errors.add_metric([], error_count)
        yield errors

        # Per-ticker error indicator
        ticker_error = GaugeMetricFamily(
            f"{self.METRIC_PREFIX}_ticker_error",
            "Whether a specific ticker had a fetch error (1=error, 0=ok)",
            labels=["symbol"],
        )
        for data in all_data:
            ticker_error.add_metric([data.symbol], 1 if data.fetch_error else 0)
        yield ticker_error
