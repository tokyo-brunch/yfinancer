"""HTTP server for exposing Prometheus metrics."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, generate_latest

from yfinancer.logging import get_logger

logger = get_logger(__name__)


class MetricsHandler(BaseHTTPRequestHandler):
    """HTTP handler for Prometheus metrics endpoint."""

    def do_GET(self) -> None:
        """Handle GET requests."""
        if self.path == "/metrics":
            self._serve_metrics()
        elif self.path in ("/health", "/healthz"):
            self._serve_health()
        elif self.path == "/":
            self._serve_index()
        else:
            self.send_error(404, "Not Found")

    def _serve_metrics(self) -> None:
        """Serve Prometheus metrics."""
        try:
            output = generate_latest(REGISTRY)
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(output)))
            self.end_headers()
            self.wfile.write(output)
        except Exception as e:
            logger.exception("Error generating metrics", error=str(e))
            self.send_error(500, str(e))

    def _serve_health(self) -> None:
        """Serve health check endpoint."""
        response = b"OK"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def _serve_index(self) -> None:
        """Serve index page with links."""
        html = b"""<!DOCTYPE html>
<html>
<head><title>YFinancer Exporter</title></head>
<body>
<h1>YFinancer Prometheus Exporter</h1>
<p>Exposes Yahoo Finance stock ticker data as Prometheus metrics.</p>
<ul>
  <li><a href="/metrics">/metrics</a> - Prometheus metrics</li>
  <li><a href="/health">/health</a> - Health check</li>
</ul>
</body>
</html>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, format: str, *args: object) -> None:
        """Override to use structured logging instead of stderr."""
        logger.debug("HTTP request", client=self.address_string(), message=format % args)


class MetricsServer:
    """HTTP server for Prometheus metrics."""

    def __init__(self, port: int = 9100, host: str = "0.0.0.0"):
        self._port = port
        self._host = host
        self._server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Start the HTTP server in a background thread."""
        self._server = HTTPServer((self._host, self._port), MetricsHandler)
        self._thread = threading.Thread(target=self._server.serve_forever)
        self._thread.daemon = True
        self._thread.start()
        logger.info("Metrics server started", host=self._host, port=self._port)

    def stop(self) -> None:
        """Stop the HTTP server."""
        if self._server:
            self._server.shutdown()
            logger.info("Metrics server stopped")

    @property
    def port(self) -> int:
        """Return the server port."""
        return self._port
