# syntax=docker/dockerfile:1

# ============================================================
# Stage 1: builder — install Python dependencies into a virtual environment.
# uv is only used in this stage and is not included in the final image.
# ============================================================
FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.5.26 /uv /bin/uv

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=0 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# 1. Install dependencies only (cached while pyproject.toml and uv.lock are unchanged)
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

# 2. Install the project itself
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# ============================================================
# Stage 2: samba — extract testparm and its runtime libraries.
# ============================================================
FROM python:3.12-slim-bookworm AS samba

# testparm is the only Samba administration tool needed to validate shares.
RUN apt-get update \
    && apt-get install -y --no-install-recommends samba \
    && rm -rf /var/lib/apt/lists/*

COPY scripts/collect-samba-tools.sh /tmp/collect-samba-tools.sh
RUN OUT=/out sh /tmp/collect-samba-tools.sh

# ============================================================
# Stage 3: runtime — the minimal final image.
# ============================================================
FROM python:3.12-slim-bookworm AS runtime

# 1. Copy testparm and its libraries from the samba stage, then update the linker cache.
#    testparm expects its default state/cache directories to exist even when
#    only validating an include file.
COPY --from=samba /out/ /
RUN ldconfig \
    && mkdir -p /var/lib/samba /var/cache/samba

# 2. Remove account-management tools shipped by the base image's passwd and
#    adduser packages; the Docker profile does not manage Samba users or groups.
RUN rm -f \
    /usr/bin/chage /usr/bin/chfn /usr/bin/chsh /usr/bin/expiry \
    /usr/bin/gpasswd /usr/bin/passwd \
    /usr/sbin/addgroup /usr/sbin/adduser /usr/sbin/chgpasswd \
    /usr/sbin/chpasswd /usr/sbin/cppw /usr/sbin/cpgr \
    /usr/sbin/delgroup /usr/sbin/deluser /usr/sbin/groupadd \
    /usr/sbin/groupdel /usr/sbin/groupmems /usr/sbin/groupmod \
    /usr/sbin/grpck /usr/sbin/grpconv /usr/sbin/grpunconv \
    /usr/sbin/newusers /usr/sbin/pwck /usr/sbin/pwconv \
    /usr/sbin/pwunconv /usr/sbin/useradd /usr/sbin/userdel \
    /usr/sbin/usermod /usr/sbin/vigr /usr/sbin/vipw

# 3. Copy the builder virtual environment and application code (without uv or cache)
COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY src/ ./src/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    SAMBA_DEPLOYMENT_PROFILE=docker

EXPOSE 8080
CMD ["python", "-m", "src.main"]
