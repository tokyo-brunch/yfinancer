FROM registry.access.redhat.com/ubi10/python-312-minimal

LABEL maintainer="tokyo-brunch"
LABEL description="Prometheus metrics exporter for Yahoo Finance stock data"

WORKDIR /app

# Install the package
COPY pyproject.toml README.md ./
COPY src/ src/

RUN pip install --no-cache-dir .

# Create config directory (requires root)
USER root
RUN mkdir -p /etc/yfinancer && chown 1001:0 /etc/yfinancer
USER 1001

# Expose metrics port
EXPOSE 9100

# Run yfinancer
ENTRYPOINT ["yfinancer"]
CMD ["-c", "/etc/yfinancer/yfinancer.toml"]
