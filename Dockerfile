# syntax=docker/dockerfile:1.7
# Two stages: build a wheel with the full toolchain, then install only that wheel into a slim
# runtime image. The runtime has no compiler, no pip cache, no tests and no git metadata.

ARG PYTHON_VERSION=3.13

FROM python:${PYTHON_VERSION}-slim AS build
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
# Optional build secret for networks with a TLS-intercepting proxy; never written to a layer:
#   docker build --secret id=ca_bundle,src=/path/to/ca.pem .
RUN --mount=type=secret,id=ca_bundle,required=false \
    if [ -s /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi; \
    python -m pip wheel --no-cache-dir --no-deps --wheel-dir /wheels .

FROM python:${PYTHON_VERSION}-slim AS runtime
ARG VERSION=dev
ARG REVISION=unknown
LABEL org.opencontainers.image.title="signalops" \
      org.opencontainers.image.description="Weather and rail data pipeline for four Rhine-Ruhr hubs" \
      org.opencontainers.image.source="https://github.com/enoshehu/SIGNAL-OPS" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SIGNALOPS_CONFIG=/app/config/base.toml \
    SIGNALOPS_DATA_DIR=/data

RUN groupadd --system --gid 10001 signalops \
 && useradd --system --uid 10001 --gid signalops --home-dir /app --shell /usr/sbin/nologin signalops

COPY --from=build /wheels /wheels
RUN python -m pip install --no-cache-dir /wheels/*.whl && rm -rf /wheels

WORKDIR /app
COPY --chown=signalops:signalops config ./config
COPY --chown=signalops:signalops site ./site
RUN mkdir -p /data /app/site/data && chown signalops:signalops /data /app/site/data

USER signalops
# Generated dashboard data is a volume too, so `sync` can publish under a read-only root.
VOLUME ["/data", "/app/site/data"]
# No image-level HEALTHCHECK: the default command is a one-shot run. The long-running Compose
# collector defines a freshness check instead.

ENTRYPOINT ["signalops"]
CMD ["sync", "--config", "/app/config/base.toml", "--env-file", "/dev/null"]
