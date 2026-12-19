# syntax=docker/dockerfile:1

# Stage 1: build the production Python virtual environment.
FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.5.26 /uv /bin/uv

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=0 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY src/ ./src/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# Stage 2: shared runtime with Samba, account tools, supervisor, and WebUI.
FROM python:3.12-slim-bookworm AS base

ENV DEBIAN_FRONTEND=noninteractive

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends \
        samba samba-common-bin \
        passwd supervisor

COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY src/ ./src/
COPY scripts/container-init.sh scripts/docker-entrypoint.sh ./scripts/
COPY packaging/supervisor.conf /etc/supervisor/conf.d/webui.conf

RUN chmod +x ./scripts/container-init.sh ./scripts/docker-entrypoint.sh \
    && mkdir -p /var/lib/samba/private /var/cache/samba /var/run/samba /storage \
    && cp -a /etc /opt/etc-default

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    SAMBA_CONF=/etc/samba/smb.conf \
    SAMBA_INCLUDE_CONF_PATH=/etc/samba/smb.webui.conf \
    SAMBA_BACKUP_DIR=/etc/samba/.backups \
    SAMBA_PID_FILE=/var/run/samba/smbd.pid \
    ALLOWED_STORAGE_ROOTS=/storage

EXPOSE 8080 445 139

ENTRYPOINT ["/app/scripts/docker-entrypoint.sh"]
CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/supervisord.conf"]

# Stage 3: test image, built explicitly with --target test.
FROM base AS test

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends smbclient procps

COPY --from=builder /bin/uv /bin/uv
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=0 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv

COPY pyproject.toml uv.lock README.md ./
COPY tests/ ./tests/
COPY scripts/ ./scripts/
RUN chmod +x ./scripts/container-init.sh ./scripts/docker-entrypoint.sh
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --extra dev --no-editable

ENV PYTEST_ONLY=1 \
    SAMBA_NICE_INTEGRATION=1
CMD ["pytest", "-v"]

# Stage 4: production image (default target).
FROM base AS runtime
