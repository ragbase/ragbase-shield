# syntax=docker/dockerfile:1
# RAGbase Shield container images: one recipe, two targets. Both run as 10001:10001 and default to "mcp".
#
#   docker build .                            default target "mcp": the stdio MCP server (GHCR image, unchanged)
#   docker build --target aws-marketplace .   the same image plus "batch", the S3 batch job of the paid AWS
#                                             Marketplace listing (boto3 from a hashed lock, packaging/aws-marketplace)
#
# The default target never installs boto3, and neither do pip or uv installs of ragbase-shield.

FROM python:3.12-slim AS base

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

# ------------------------------------------------------------------------------------------------------------------
# AWS Marketplace target: the same engine and MCP server, plus "batch" (packaging/aws-marketplace/shield_batch.py,
# licence check in entitlement.py). Customer-deployed on ECS Fargate (cloudformation/shield-batch-fargate.yaml).
FROM base AS aws-marketplace

LABEL org.opencontainers.image.title="RAGbase Shield (AWS Marketplace)" \
      org.opencontainers.image.description="Local, reversible PII pseudonymisation: MCP server and S3 batch job for your own AWS account (Apache-2.0 engine, zero telemetry)"

COPY packaging/aws-marketplace/requirements-aws.lock /tmp/requirements-aws.lock
RUN pip install --no-cache-dir --no-deps --require-hashes --only-binary=:all: -r /tmp/requirements-aws.lock \
 && rm -f /tmp/requirements-aws.lock

COPY packaging/aws-marketplace/entrypoint.py packaging/aws-marketplace/shield_batch.py \
     packaging/aws-marketplace/entitlement.py /opt/ragbase-shield-aws/
# In this image "ragbase-shield" is a two-line launcher of entrypoint.py: "ragbase-shield batch" runs the S3 job,
# every other command (default "mcp") is the unchanged command line of the package.
COPY packaging/aws-marketplace/bin/ragbase-shield /usr/local/bin/ragbase-shield

RUN chmod 0755 /opt/ragbase-shield-aws /usr/local/bin/ragbase-shield \
 && chmod 0644 /opt/ragbase-shield-aws/entrypoint.py /opt/ragbase-shield-aws/shield_batch.py \
               /opt/ragbase-shield-aws/entitlement.py \
 && python -I -c "import sys; sys.path.insert(0, '/opt/ragbase-shield-aws'); import boto3, entitlement, shield_batch" \
 && ragbase-shield --version

USER 10001:10001
WORKDIR /data

ENTRYPOINT ["ragbase-shield"]
CMD ["mcp"]

# ------------------------------------------------------------------------------------------------------------------
# Default target (last stage): the MCP server image published to GHCR by .github/workflows/publish-ghcr.yml.
FROM base AS mcp

USER 10001:10001
WORKDIR /data

ENTRYPOINT ["ragbase-shield"]
CMD ["mcp"]
