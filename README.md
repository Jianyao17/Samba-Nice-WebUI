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

Samba-Nice-WebUI lets you create, edit, and organize Samba shares from a clean browser UI instead of hand-editing `smb.conf`. It is written in Python with [NiceGUI](https://nicegui.io/) for the interface and [Pydantic](https://docs.pydantic.dev/) for typed configuration, and can be installed as a recommended **Host install** on a Linux host or deployed with Docker as a reduced configuration-writer option.

## ✨ Features

- **Deployment Profiles** – `host` (default) exposes the complete feature set; `docker` is a reduced configuration writer limited to shares, storage, and configuration history.
- **Dashboard** – The Host profile shows real-time Samba daemon status, PID, last reload, and a manual reload action. The Docker profile shows configuration status (managed include file and last write time) with a note that the host applies changes.
- **Share Management** – Create, edit, rename, and delete shares, with duplicate-name protection.
- **Directory Picker** – Browse a lazy, expandable folder tree to choose a share path inside your allowed storage roots.
- **Storage Explorer** – Browse and create folders in list or icon view, with one panel per storage root.
- **User & Group Management** – Available in the Host profile: create Samba accounts, change passwords, enable/disable users, and manage Unix groups used by share access lists.
- **SMB Access Address** – Every share shows a copyable `smb://` address (and a Windows UNC path when applicable).
- **Safe Config Handling** – All shares live in one dedicated include file, so your main `smb.conf` is never touched. Every change is validated with `testparm` before it is applied.
- **Change History & Undo** – A linear history with field-level diff previews and one-click undo.
- **Zero-Downtime Reload** – In the Host profile, changes are applied by sending `SIGHUP` to `smbd`, so connected clients are not interrupted. In Docker, changes are saved atomically and a host-side watcher reloads Samba.

## 📸 Screenshots

[![Dashboard showing Samba status, active shares, and storage roots](docs/img/dashboard.png)](docs/img/dashboard.png)

[![Share management page with access badges and copyable SMB addresses](docs/img/shares.png)](docs/img/shares.png)

[![Configuration history with field-level diffs and one-click undo](docs/img/history.png)](docs/img/history.png)

## 🚀 Installation

### Option A: Host Install (Recommended) (Debian 12/13 & Ubuntu 22.04/24.04, x86_64)

The Host install is the primary, fully featured installation path. The setup script downloads a self-contained bundle (portable Python 3.12 plus locked dependencies), installs it under `/opt/samba-nice-webui`, creates a hardened systemd service, and optionally adds the managed include line to `/etc/samba/smb.conf`. It runs the WebUI with the `host` deployment profile, so shares, storage, history, user/group management, daemon status, and manual reload are all available. The host needs no Python, pip, uv, or compiler.

The generated `/etc/samba-nice-webui/webui.env` includes `SAMBA_DEPLOYMENT_PROFILE=host`. Existing env files without that setting default to `host`, so upgrades keep the full feature set.

```bash
curl -fsSL https://jianyao17.github.io/Samba-Nice-WebUI/setup.sh | sudo bash
```

The installer is served from GitHub Pages, so the URL path is case-sensitive. It resolves the latest release itself, which makes the same command work for install, update, and rollback (`--version <tag>`).

On first install it asks three questions: admin username (`admin`), admin password (blank generates one), and allowed storage roots (`/mnt`). For unattended installs:

```bash
curl -fsSL https://jianyao17.github.io/Samba-Nice-WebUI/setup.sh \
  | sudo bash -s -- \
      --non-interactive \
      --admin-user admin \
      --admin-password "secret" \
      --allowed-roots /mnt/data,/mnt/media
```

**Managing the installation:**
- **Update or roll back:** re-run the setup script without arguments, or with `--version <tag>`. Configuration, `/etc/samba/smb.webui.conf`, backups, and storage data are preserved.
- **Change storage roots:** re-run with `--allowed-roots ...`; only `ALLOWED_STORAGE_ROOTS`, the systemd drop-in, and the service restart change.
- **Change password or port:** edit `/etc/samba-nice-webui/webui.env` (mode `0600`) and run `sudo systemctl restart samba-nice-webui`.
- **Uninstall:** re-run with `--uninstall` to keep shares, backups, and configuration, or add `--purge` to also remove WebUI config, backups, and the include line. Storage directories are never deleted.
- **Preview changes:** `--dry-run` prints the planned actions without modifying the system.
- **Get help:** `--help` lists every supported flag.

> **Default root & exposure:** `/mnt` is the default storage root, so the Storage page can browse and create folders anywhere under it; use `--allowed-roots` for a dedicated folder if `/mnt` holds unrelated data. Using `/` as a root is allowed but grants the service write access to the entire filesystem through `ReadWritePaths=/`, which defeats `ProtectSystem=strict`. The service runs as root because it manages `/etc/samba` and reloads `smbd`, and is hardened with `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, and `NoNewPrivileges=yes`. Do not expose port 8080 to the internet over plain HTTP; use a LAN, VPN, or TLS reverse proxy.

**Troubleshooting:** `systemctl status samba-nice-webui`, `journalctl -u samba-nice-webui -f`, and `testparm -s /etc/samba/smb.conf`.

### Option B: Docker Compose (Reduced Configuration-Writer Deployment, All Linux Distributions)

The Docker deployment is a reduced configuration writer. It provides **share management, storage browsing, and configuration history only**:

- User and group management is not available in the container, and the `/users` route is disabled.
- Daemon status and manual reload controls are hidden. The container never reads a PID file and never signals `smbd`.
- Saved changes are validated and written atomically to the managed include file; a host-side watcher applies them on the Linux host.

**Requirements:** a Linux host with Samba (`smbd`) installed and running, plus Docker with the Compose plugin. No need to clone the repository.

**1. Add the include line (one-time).** Open `/etc/samba/smb.conf` and add this line under `[global]`:

```ini
[global]
   # ... your existing settings ...
   include = /etc/samba/smb.webui.conf
```

The filename can be anything, as long as it matches `SAMBA_INCLUDE_CONF_PATH` below.

This include file is fully managed by the WebUI: the app rewrites the whole file whenever a share is saved or deleted, so comments, hand-written sections, and custom formatting there are not preserved. Put manual Samba settings in a separate include file (for example `/etc/samba/smb.custom.conf`) and add another `include = ...` line for it.

**2. Create a `docker-compose.yml`:**

```yaml
services:
  samba-webui:
    image: ghcr.io/jianyao17/samba-nice-webui:latest
    container_name: samba-nice-webui
    restart: unless-stopped
    ports:
      - "8082:8080"
    environment:
      - SAMBA_DEPLOYMENT_PROFILE=docker
      - WEBUI_ADMIN_USER=admin
      - WEBUI_ADMIN_PASSWORD=change-me
      - WEBUI_SECRET_KEY=change-me-to-a-long-random-string
      - ALLOWED_STORAGE_ROOTS=/storage
      - SAMBA_INCLUDE_CONF_PATH=/etc/samba/smb.webui.conf
      - SAMBA_BACKUP_DIR=/etc/samba/.backups
      # - SAMBA_SMB_HOST=nas.local
    volumes:
      - /etc/samba:/etc/samba
      - /srv/samba:/storage   # host folder that holds your shared data
```

Only the host Samba configuration directory and configured storage roots are mounted. The container does not need host identity files, the Samba run directory, host PID namespace sharing, or disabled security-module confinement.

**3. Start it:**

```bash
docker compose up -d
```

Open `http://<your-server-ip>:8080` and sign in with the credentials you set.

> **Note:** Change `WEBUI_ADMIN_PASSWORD` and `WEBUI_SECRET_KEY` before exposing the app to a network.

**4. Install the host-side Samba reload watcher.** The container only writes the managed include file; it never signals the host `smbd`. Samba must reload after the WebUI atomically replaces the include file, and after any direct edit of that file on the host. The repository ships example systemd units:

- `packaging/samba-nice-webui-reload.path` watches the managed include file (including atomic replacement).
- `packaging/samba-nice-webui-reload.service` is a one-shot unit that runs `smbcontrol smbd reload-config`.

Copy both units to `/etc/systemd/system/` and enable the path unit:

```bash
sudo cp packaging/samba-nice-webui-reload.path packaging/samba-nice-webui-reload.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now samba-nice-webui-reload.path
```

If you changed `SAMBA_INCLUDE_CONF_PATH` from the default, update the watched path in the `.path` unit to match. Check the watcher with:

```bash
systemctl status samba-nice-webui-reload.path
journalctl -u 'samba-nice-webui-reload.*' -f
```

The watcher triggers `smbcontrol smbd reload-config` for both WebUI saves (atomic replacement) and direct host edits. Reload failures are recorded in the host journal; the container does not report a reload result because it cannot signal or inspect the host daemon.

Image tags: `latest` follows the newest release, while a version tag such as
`1.1.0` pins an exact release (the git tag is `v1.1.0`; the image tag drops the
leading `v`). Pull a pinned version with
`docker pull ghcr.io/jianyao17/samba-nice-webui:1.1.0`.

> **Migrating from an older Docker Compose setup:** replace your Compose file with the reduced example above, remove host identity mounts, the Samba run-directory mount, shared PID namespace settings, and security-module overrides, and install the host reload watcher. Share files, backups, and storage remain compatible.

## 👥 User & Group Management

The **Users** page is available in the **Host profile** only. It creates Samba accounts and Unix groups referenced by a share's `valid users`, `write list`, and `@groupname` rules. It creates no-login Unix accounts, sets or changes Samba passwords, enables/disables authentication, and manages group memberships. Users and groups still referenced by an active share cannot be deleted, and system accounts or groups (GID below 1000) are protected. The Groups section only lists groups with GID 1000 and above, so distribution groups such as `sudo`, `users`, or `www-data` never appear there.

The page lists **Samba accounts** reported by `pdbedit -L`, not every Linux account. A Linux user becomes a Samba user only after it has a Samba password (`smbpasswd -a <user>`); accounts without one cannot authenticate and do not appear on the page. **Add User** creates a new no-login Unix account, so an existing Linux account still has to be registered with `smbpasswd -a` on the host.

- **Host install:** the installer provides `smbpasswd` and `testparm` from `samba-common-bin`, `pdbedit` from `samba`, and `useradd`/`groupadd` from `passwd`; the systemd unit may write `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow`, `/etc/samba`, and `/var/lib/samba/private`.
- **Docker:** user and group management is not available in the reduced Docker profile, and the container has no access to host credential databases. Manage accounts on the host with standard Linux/Samba tools such as `useradd`, `smbpasswd -a <user>`, `pdbedit`, and `groupadd`, then reference them in share `valid users`, `write list`, and `@groupname` rules. The share editor keeps **Valid Users** and **Write List** as free-text fields in Docker, with helper text noting that accounts are managed on the host. Use the Host install if you want WebUI-based user and group management.

Disabling or deleting a user blocks new authentications; existing SMB sessions may stay connected until the client disconnects.

**Reloading smbd:** in the Host profile, saving or deleting a share sends `SIGHUP` to the PID in `SAMBA_PID_FILE`, and the dashboard and header show live daemon status plus a manual reload button. In the Docker profile, the container is only a configuration writer: it does not read a PID file or signal the host daemon, and daemon status/reload controls are hidden. Install the host-side reload watcher described in Option B so `smbcontrol smbd reload-config` runs when the include file changes; the Docker dashboard shows the configuration status and last write time instead.

## ⚙️ Environment Variables

Settings are read from environment variables or a `.env` file (see [`.env.example`](.env.example)).

| Variable | Default | Description |
|---|---|---|
| `SAMBA_DEPLOYMENT_PROFILE` | `host` | Deployment profile: `host` enables all features, `docker` is a reduced configuration writer (shares, storage, history) |
| `WEBUI_HOST` | `0.0.0.0` | Interface the WebUI binds to |
| `WEBUI_PORT` | `8080` | WebUI HTTP port |
| `WEBUI_ADMIN_USER` | `admin` | Login username |
| `WEBUI_ADMIN_PASSWORD` | `adminpassword` | Login password. **Change in production** |
| `WEBUI_SECRET_KEY` | *(insecure default)* | Session signing key. **Change in production** |
| `WEBUI_AUTO_RELOAD` | `false` | Auto-reload on code changes (development only) |
| `SAMBA_INCLUDE_CONF_PATH` | `/etc/samba/smb.webui.conf` | The only file this app reads and writes |
| `SAMBA_BACKUP_DIR` | `/etc/samba/.backups` | Where configuration history is stored |
| `SAMBA_PID_FILE` | `/var/run/samba/smbd.pid` | `smbd` PID file used for `SIGHUP` reload (host profile only) |
| `SAMBA_SMB_HOST` | *(empty)* | Hostname/IP shown in SMB addresses. Empty uses the browser's host |
| `SAMBA_SMB_PORT` | `445` | SMB port shown in SMB addresses |
| `ALLOWED_STORAGE_ROOTS` | `/storage` | Comma-separated folders the WebUI may browse or create in. Each root gets its own panel |

> **Profile default:** if `SAMBA_DEPLOYMENT_PROFILE` is absent, the WebUI starts with the `host` profile, so existing Host install env files keep all features. Set `SAMBA_DEPLOYMENT_PROFILE=docker` explicitly for a reduced configuration-writer deployment.

> **Migration note:** `SAMBA_BACKEND` was removed. Existing `SAMBA_BACKEND=mock`
> entries are ignored; run the Docker stack instead.

## 💻 Local Setup

Clone the repository first:

```bash
git clone https://github.com/Jianyao17/Samba-Nice-WebUI.git
cd Samba-Nice-WebUI
```

The recommended development path is the Docker test stack, which runs a real `smbd` plus the WebUI in a self-contained container fully isolated from your host. The interactive WebUI runs with the `host` deployment profile against the container's own Samba daemon, identity database, and tools, so local development exercises the primary feature set. It works with Docker Desktop and needs no host `smb.conf` editing.

```bash
docker compose -f docker-compose.test.yml up --build --watch
```

- **WebUI:** http://localhost:8080 (default login: `admin` / `adminpassword`)
- **Samba:** `smb://localhost:1445/<share_name>`

To reset everything, run `docker compose -f docker-compose.test.yml down -v`.

Running the app directly with `uv run python -m src.main` is supported only on Linux with `testparm` installed (for example with `sudo apt install samba-common-bin`). On Windows and macOS, use the test stack above.

### Building & Testing the Release Bundle

```bash
bash scripts/build-bundle.sh
bash scripts/tests/test-bundle.sh
```

Both commands run in an `ubuntu:22.04` Docker container. The bundle lands in `dist/samba-nice-webui-<version>-linux-x86_64.tar.gz`, using the exact git tag at `HEAD` (fallback: `pyproject.toml`); `pyproject.toml` and `uv.lock` are synced first.

### Publishing a Release

Push a `v*` tag. CI tests the change, builds the bundle, creates the GitHub Release with exactly two assets (`samba-nice-webui-<version>-linux-x86_64.tar.gz` and `SHA256SUMS`), and then publishes `scripts/setup.sh` as `setup.sh` to GitHub Pages. The installer itself is never a release asset; it always resolves the latest release, so the public URL does not change between versions. Download both assets and run `sha256sum -c SHA256SUMS` to verify the archive before installing.

## 🧪 Running Tests

```bash
# Unit and workflow tests (real-Samba tests are skipped automatically)
uv run pytest -v

# Full suite, including integration tests against a real smbd in a container
docker build -f Dockerfile.test -t samba-nice-test .
docker run --rm samba-nice-test
```

## 🛡️ Security Model

- **No Docker socket and no `privileged` mode.** The Docker container runs with default capabilities and default security-module confinement, with no host process control or host identity file access.
- **No shell injection.** Subprocess calls always use argument lists.
- **Path traversal protection.** Browsing and folder creation are strictly limited to `ALLOWED_STORAGE_ROOTS`.
- **Minimal write scope.** In the Docker profile, only the include file and the history directory are ever written. The Host install additionally manages system identity databases through its user/group tools.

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
└── ui/            # Pages: dashboard, shares, storage, history
packaging/         # systemd service and host reload watcher units
tests/             # Unit, integration, and shell tests
```

## License
MIT License.
