# syntax=docker/dockerfile:1
FROM python:3.12-slim

LABEL org.opencontainers.image.title="RAGbase Shield" \
      org.opencontainers.image.description="Local, reversible PII pseudonymisation engine and MCP server (Apache-2.0, zero network calls, zero telemetry)" \
      org.opencontainers.image.url="https://shield.ragbase.ai" \
      org.opencontainers.image.source="https://github.com/ragbase/ragbase-shield" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.vendor="RAGbase"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    RAGBASE_SHIELD_KEYRING=0 \
    HOME=/home/shield

RUN groupadd --gid 10001 shield \
 && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin shield

WORKDIR /app

COPY pyproject.toml LICENSE NOTICE README.md README.fr.md ARCHITECTURE.md SECURITY.md CHANGELOG.md ./
COPY src ./src

RUN pip install --no-cache-dir . \
 && mkdir -p /data /home/shield/.ragbase-shield \
 && chown -R shield:shield /data /home/shield

USER 10001:10001
WORKDIR /data

ENTRYPOINT ["ragbase-shield"]
CMD ["mcp"]
