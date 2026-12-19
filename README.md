<div align="center">

# 🗂️ Samba-Nice-WebUI

**A modern, minimal, and lightweight web interface for managing Samba shares on Linux.**

[![CI/CD](https://github.com/Jianyao17/Samba-Nice-WebUI/actions/workflows/ci.yml/badge.svg)](https://github.com/Jianyao17/Samba-Nice-WebUI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![NiceGUI](https://img.shields.io/badge/NiceGUI-2.x-5898D4)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Samba](https://img.shields.io/badge/Samba-SMB-green)

</div>

---

Samba-Nice-WebUI lets you create, edit, and organize Samba shares from a clean browser UI instead of hand-editing `smb.conf`. It is written in Python with [NiceGUI](https://nicegui.io/) for the interface and [Pydantic](https://docs.pydantic.dev/) for typed configuration. Install it as a **Host install** on a Linux host or run the all-in-one Docker container; both provide the same complete feature set.

## ✨ Features

- **Dashboard** – Shows real-time Samba daemon status, PID, last reload time, and the managed share count.
- **Share Management** – Create, edit, rename, and delete shares, with duplicate-name protection.
- **Directory Picker** – Browse a lazy, expandable folder tree to choose a share path inside your allowed storage roots.
- **Storage Explorer** – Browse and create folders in list or icon view, with one panel per storage root.
- **User & Group Management** – Create Samba accounts, change passwords, enable/disable users, and manage Unix groups used by share access lists.
- **SMB Access Address** – Every share shows a copyable `smb://` address (and a Windows UNC path when applicable).
- **Safe Config Handling** – All shares live in one dedicated include file, so your main `smb.conf` is never edited by the WebUI. Every change is validated with `testparm` before it is applied.
- **Change History & Undo** – A linear history with field-level diff previews and one-click undo.

## 📸 Screenshots

[![Dashboard showing Samba status, active shares, and storage roots](docs/img/dashboard.png)](docs/img/dashboard.png)

[![Share management page with access badges and copyable SMB addresses](docs/img/shares.png)](docs/img/shares.png)

[![Configuration history with field-level diffs and one-click undo](docs/img/history.png)](docs/img/history.png)

## 🚀 Installation

### A. 🖥️ Host Install

For Debian 12/13 or Ubuntu 22.04/24.04 (x86_64). The installer prepares the bundle, systemd service, Samba/account packages, and the managed include line; the host needs no Python, pip, or uv.

```bash
curl -fsSL https://jianyao17.github.io/Samba-Nice-WebUI/setup.sh | sudo bash
```

Unattended install:

```bash
curl -fsSL https://jianyao17.github.io/Samba-Nice-WebUI/setup.sh \
  | sudo bash -s -- \
      --non-interactive \
      --admin-user admin \
      --admin-password "secret" \
      --allowed-roots /mnt/data,/mnt/media
```

Common commands:
- Update or roll back: rerun the installer, optionally with `--version <tag>`.
- Change storage roots: rerun with `--allowed-roots ...`.
- Uninstall: `--uninstall` keeps data; `--purge` removes WebUI state.
- Help or preview: `--help`, `--dry-run`.

Default storage root is `/mnt`; use `--allowed-roots` for a dedicated folder. Manage the service with `systemctl status samba-nice-webui` and view logs with `journalctl -u samba-nice-webui -f`. Do not expose port 8080 to the internet without a VPN or TLS proxy.

### B. 🐳 Docker Compose

All-in-one container. The host needs Docker Engine, the Compose plugin, and Linux host networking; stop any host `smbd` first because the container binds ports `445` and `139` directly.

```bash
sudo mkdir -p /srv/samba/{config,state,etc,data}
```

```yaml
name: samba-nice-webui

services:
  samba-webui:
    image: ghcr.io/jianyao17/samba-nice-webui:latest
    container_name: samba-nice-webui
    hostname: samba-nice-webui
    restart: unless-stopped
    network_mode: host
    environment:
      - WEBUI_ADMIN_USER=admin
      - WEBUI_ADMIN_PASSWORD=change-me
      - WEBUI_SECRET_KEY=change-me-to-a-long-random-string
    volumes:
      - /srv/samba/etc:/etc
      - /srv/samba/config:/etc/samba
      - /srv/samba/state:/var/lib/samba
      - /srv/samba/data:/storage
```

Start the container and open `http://<your-server-ip>:8080`:

```bash
docker compose up -d
docker compose logs -f
```

Set `WEBUI_PORT` to change the HTTP port (default `8080`). SMB clients use ports `445` and `139`.

The four mounts preserve state:
- `/etc/samba`: Samba configuration, managed include file, and history.
- `/var/lib/samba`: Samba passwords and server identity.
- `/etc`: Unix accounts and container system files.
- `/storage`: shared data.

On first start with an empty `/etc`, the container initializes it from `/opt/etc-default` and creates `smb.conf` with the managed include as the last `[global]` directive. Later starts preserve existing accounts and settings. Keep `hostname` stable so the Samba server identity persists. Back up `/etc/samba`, `/etc`, and `/var/lib/samba` together. Runtime `/var/run/samba` is not persisted.

The container runs as root with host networking and no privileged mode or Docker socket. Change the default credentials before exposing it. Replace `latest` with a version tag such as `1.1.0` to pin a release.

## 👥 Users & Groups

The **Users** page manages Samba accounts and Unix groups used in share access lists. It creates no-login Unix accounts, sets passwords, enables or disables users, and manages group memberships. Samba accounts come from `pdbedit -L`; users without a Samba password do not appear. Users or groups referenced by an active share cannot be deleted, and system accounts and groups (GID below 1000) are protected.

Host and Docker provide the same features: the Host installer supplies the required packages, while the Docker container manages its own `/etc` and `/var/lib/samba` mounts. Saving or deleting a share reloads `smbd` with `SIGHUP`; the dashboard and header show daemon status and a manual reload button.

## 🔒 File Ownership

Every managed share is written with `force user = root`. Conflicting `force user` options are replaced and other extra options are preserved. Samba `valid users`, `write list`, and guest settings remain the authorization boundary. Files created through Samba are owned by root on the host; in a rootful container, container root maps to host root. Access lists control share access, and direct access on the host may require `sudo`.

## ⚙️ Environment Variables

Settings are read from environment variables or a `.env` file (see [`.env.example`](.env.example)).

| Variable | Default | Description |
|---|---|---|
| `WEBUI_HOST` | `0.0.0.0` | Interface the WebUI binds to |
| `WEBUI_PORT` | `8080` | WebUI HTTP port |
| `WEBUI_ADMIN_USER` | `admin` | Login username |
| `WEBUI_ADMIN_PASSWORD` | `adminpassword` | Login password. **Change in production** |
| `WEBUI_SECRET_KEY` | *(insecure default)* | Session signing key. **Change in production** |
| `WEBUI_AUTO_RELOAD` | `false` | Auto-reload on code changes (development only) |
| `SAMBA_INCLUDE_CONF_PATH` | `/etc/samba/smb.webui.conf` | The only file this app reads and writes |
| `SAMBA_BACKUP_DIR` | `/etc/samba/.backups` | Where configuration history is stored |
| `SAMBA_PID_FILE` | `/var/run/samba/smbd.pid` | `smbd` PID file used for daemon status and `SIGHUP` reload |
| `SAMBA_SMB_HOST` | *(empty)* | Hostname/IP shown in SMB addresses. Empty uses the browser's host |
| `SAMBA_SMB_PORT` | `445` | SMB port shown in SMB addresses |
| `ALLOWED_STORAGE_ROOTS` | `/storage` | Comma-separated folders the WebUI may browse or create in. Each root gets its own panel |


## 💻 Local Setup

Clone the repository first:

```bash
git clone https://github.com/Jianyao17/Samba-Nice-WebUI.git
cd Samba-Nice-WebUI
```

The recommended development path is the Docker test stack, which runs a real `smbd` plus the full-feature WebUI in a self-contained container fully isolated from your host. It works with Docker Desktop and needs no host `smb.conf` editing.

```bash
docker compose -f docker-compose.test.yml up --build --watch
```

- **WebUI:** http://localhost:8080 (default login: `admin` / `adminpassword`)
- **Samba:** `smb://localhost:1445/<share_name>`

To reset everything, run `docker compose -f docker-compose.test.yml down -v`.

Running the app directly with `uv run python -m src.main` is supported only on Linux with the complete Samba and account toolset installed (for example `sudo apt install samba samba-common-bin passwd`). The process refuses to start if `smbd`, `testparm`, `smbpasswd`, `pdbedit`, `useradd`, `groupadd`, `usermod`, `gpasswd`, `userdel`, or `groupdel` is missing. On Windows and macOS, use the test stack above.

### 📦 Building & Testing the Release Bundle

```bash
bash scripts/build-bundle.sh
bash scripts/tests/test-bundle.sh
```

Both commands run in an `ubuntu:22.04` Docker container. The bundle lands in `dist/samba-nice-webui-<version>-linux-x86_64.tar.gz`, using the exact git tag at `HEAD` (fallback: `pyproject.toml`); `pyproject.toml` and `uv.lock` are synced first.

### 🚀 Publishing a Release

Push a `v*` tag. CI tests the change, builds the bundle, creates the GitHub Release with exactly two assets (`samba-nice-webui-<version>-linux-x86_64.tar.gz` and `SHA256SUMS`), and then publishes `scripts/setup.sh` as `setup.sh` to GitHub Pages. The installer itself is never a release asset; it always resolves the latest release, so the public URL does not change between versions. Download both assets and run `sha256sum -c SHA256SUMS` to verify the archive before installing.

## 🧪 Running Tests

```bash
# Fast unit tests
uv run pytest -m unit -q

# Shell installer tests (Linux hosts; skipped quickly on Windows)
uv run pytest -m shell -v

# Integration tests against a real smbd, only inside the Docker test image
docker build --target test -t samba-nice-test .
docker run --rm samba-nice-test pytest -m integration -v

# Full suite inside the test container
docker run --rm samba-nice-test

# Build the production image
docker build -t samba-nice-prod .
```

Plain `uv run pytest` runs the unit and shell tests available on the host and skips integration tests outside the Docker test image. Integration tests create real Unix accounts inside the container, so they are gated to the test image and never touch a Linux host's Samba or account databases.

## 🔐 Security

- Container runs as root with default capabilities, host networking, and default confinement; it needs no privileged mode, Docker socket, or host PID namespace.
- Stop host Samba before starting the container; both bind ports `445` and `139`.
- Subprocess calls use argument lists; storage browsing is limited to `ALLOWED_STORAGE_ROOTS`.
- The WebUI writes only the managed include file and history; startup may create or update `smb.conf` to add the include. User and group tools manage local account databases.
- Shares force root file ownership; Samba access lists control access. Back up `/etc/samba`, `/etc`, and `/var/lib/samba` together.

## 🕘 Configuration History

Each successful save or delete records an entry in `SAMBA_BACKUP_DIR`, named `snapshot_<YYYYMMDD>T<HHMMSS>_<sha256[:8]>`. The History page shows added, removed, and changed shares, and **Undo** restores the configuration from before an entry while removing that entry and every newer one. If the include file is edited manually, a drift warning appears and the next save records it as a checkpoint.

## 📂 Project Structure

```text
src/
├── main.py        # Entry point and routes
├── config.py      # Typed settings (env → Pydantic)
├── core/          # Models, security, SMB address, diff, history manager
├── samba/         # Linux backend, parser, share operations
├── storage/       # Bounded directory manager
└── ui/            # Pages: dashboard, shares, storage, history, users
packaging/         # systemd service unit and supervisor configuration
scripts/           # installer, container initialization/entrypoint, and tests
tests/             # Unit, integration, and shell tests
```

## 📄 License
MIT License.
