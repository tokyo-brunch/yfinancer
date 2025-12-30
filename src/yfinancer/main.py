"""Main entry point for yfinancer service."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from pathlib import Path
from typing import NoReturn

from prometheus_client import REGISTRY

from yfinancer.collector import YFinanceCollector
from yfinancer.config import DEFAULT_CONFIG_PATH, Config, load_config
from yfinancer.fetcher import YFinanceFetcher
from yfinancer.server import MetricsServer

logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False) -> None:
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler()],
    )


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Prometheus exporter for Yahoo Finance stock data",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help=f"Path to configuration file (default: {DEFAULT_CONFIG_PATH})",
    )
    parser.add_argument(
        "-p",
        "--port",
        type=int,
        default=None,
        help="HTTP port to listen on (overrides config file)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    return parser.parse_args()


def main() -> NoReturn:
    """Main entry point."""
    args = parse_args()
    setup_logging(args.verbose)

    # Load configuration
    try:
        config = load_config(args.config)
    except FileNotFoundError:
        logger.error(f"Configuration file not found: {args.config}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Error loading configuration: {e}")
        sys.exit(1)

    # Override port from command line if provided
    if args.port:
        config.http_port = args.port

    logger.info(f"Loaded configuration from {args.config}")
    logger.info(
        f"Tracking {len(config.tickers)} tickers and {len(config.exchange_rates)} exchange rates"
    )
    logger.info(f"Effective polling interval: {config.effective_polling_interval}s")

    # Initialize components
    fetcher = YFinanceFetcher()
    collector = YFinanceCollector(config, fetcher)

    # Register collector
    REGISTRY.register(collector)

    # Start HTTP server
    server = MetricsServer(port=config.http_port)
    server.start()

    # Setup signal handlers
    shutdown_event = False

    def handle_signal(signum: int, frame: object) -> None:
        nonlocal shutdown_event
        logger.info(f"Received signal {signum}, shutting down...")
        shutdown_event = True

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    logger.info(f"YFinancer exporter running on port {config.http_port}")
    logger.info("Press Ctrl+C to stop")

    # Main loop - keep running until shutdown signal
    try:
        while not shutdown_event:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()

    sys.exit(0)


if __name__ == "__main__":
    main()
