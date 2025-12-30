"""Main entry point for yfinancer service."""

from __future__ import annotations

import signal
import sys
import time
from pathlib import Path
from typing import Annotated

import typer
from prometheus_client import REGISTRY

from yfinancer.collector import YFinanceCollector
from yfinancer.config import DEFAULT_CONFIG_PATH, load_config
from yfinancer.fetcher import YFinanceFetcher
from yfinancer.logging import get_logger, setup_logging
from yfinancer.server import MetricsServer

app = typer.Typer(
    name="yfinancer",
    help="Prometheus exporter for Yahoo Finance stock data",
    add_completion=False,
)


@app.command()
def main(
    config: Annotated[
        Path,
        typer.Option(
            "--config",
            "-c",
            help="Path to configuration file",
        ),
    ] = DEFAULT_CONFIG_PATH,
    port: Annotated[
        int | None,
        typer.Option(
            "--port",
            "-p",
            help="HTTP port to listen on (overrides config file)",
        ),
    ] = None,
    verbose: Annotated[
        bool,
        typer.Option(
            "--verbose",
            "-v",
            help="Enable verbose logging",
        ),
    ] = False,
    json_logs: Annotated[
        bool,
        typer.Option(
            "--json-logs",
            help="Output logs in JSON format",
        ),
    ] = False,
) -> None:
    """Run the YFinancer Prometheus exporter."""
    setup_logging(verbose=verbose, json_logs=json_logs)
    logger = get_logger(__name__)

    # Load configuration
    try:
        app_config = load_config(config)
    except FileNotFoundError:
        logger.error("Configuration file not found", config_path=str(config))
        sys.exit(1)
    except Exception as e:
        logger.error("Error loading configuration", error=str(e))
        sys.exit(1)

    # Override port from command line if provided
    if port:
        app_config.http_port = port

    logger.info(
        "Configuration loaded",
        config_path=str(config),
        tickers=len(app_config.tickers),
        exchange_rates=len(app_config.exchange_rates),
        polling_interval=app_config.effective_polling_interval,
    )

    # Initialize components
    fetcher = YFinanceFetcher()
    collector = YFinanceCollector(app_config, fetcher)

    # Register collector
    REGISTRY.register(collector)

    # Start HTTP server
    server = MetricsServer(port=app_config.http_port)
    server.start()

    # Setup signal handlers
    shutdown_event = False

    def handle_signal(signum: int, _frame: object) -> None:
        nonlocal shutdown_event
        logger.info("Received shutdown signal", signal=signum)
        shutdown_event = True

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    logger.info(
        "YFinancer exporter started",
        port=app_config.http_port,
        metrics_endpoint=f"http://0.0.0.0:{app_config.http_port}/metrics",
    )

    # Main loop - keep running until shutdown signal
    try:
        while not shutdown_event:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        logger.info("YFinancer exporter stopped")

    sys.exit(0)


if __name__ == "__main__":
    app()
