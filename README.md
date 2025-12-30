# YFinancer

Prometheus metrics exporter for Yahoo Finance stock ticker data.

## Installation

```bash
pip install yfinancer
```

## Usage

1. Create a configuration file at `/etc/yfinancer/yfinancer.toml`:

```toml
tickers = ["AAPL", "GOOGL", "MSFT"]
exchange_rates = ["EUR/USD", "GBP/USD"]
polling_interval = 60
http_port = 9100
```

2. Run the exporter:

```bash
yfinancer
```

3. Access metrics at `http://localhost:9100/metrics`

## Configuration Options

| Option | Description | Default |
|--------|-------------|---------|
| `tickers` | List of stock ticker symbols to monitor | `[]` |
| `exchange_rates` | List of currency pairs (e.g., "EUR/USD") | `[]` |
| `polling_interval` | Base polling interval in seconds | `60` |
| `http_port` | HTTP port for metrics endpoint | `9100` |

## Running with Podman

```bash
podman build -t yfinancer .
podman run -d -p 9100:9100 -v /etc/yfinancer:/etc/yfinancer:ro yfinancer
```

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linting
hatch run lint:all
```

## License

MIT
