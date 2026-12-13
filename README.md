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

Samba-Nice-WebUI lets you create, edit, and organize Samba shares from a clean browser UI instead of hand-editing `smb.conf`. It is written in Python with [NiceGUI](https://nicegui.io/) for the interface and [Pydantic](https://docs.pydantic.dev/) for typed configuration, and can be install via Docker Container or directly on linux host machine.

## ✨ Features

- **Dashboard** – Real-time overview of the Samba service status and the number of active shares.
- **Share Management** – Create, edit, rename, and delete shares, with duplicate-name protection.
- **Directory Picker** – Browse a lazy, expandable folder tree to choose a share path inside your allowed storage roots.
- **Storage Explorer** – Browse and create folders in list or icon view, with one panel per storage root.
- **User & Group Management** – Create Samba accounts, change passwords, enable/disable users, and manage Unix groups used by share access lists.
- **SMB Access Address** – Every share shows a copyable `smb://` address (and a Windows UNC path when applicable).
- **Safe Config Handling** – All shares live in one dedicated include file, so your main `smb.conf` is never touched. Every change is validated with `testparm` before it is applied.
- **Change History & Undo** – A linear history with field-level diff previews and one-click undo.
- **Zero-Downtime Reload** – Changes are applied by sending `SIGHUP` to `smbd`, so connected clients are not interrupted.

## 📸 Screenshots

[![Dashboard showing Samba status, active shares, and storage roots](docs/img/dashboard.png)](docs/img/dashboard.png)

[![Share management page with access badges and copyable SMB addresses](docs/img/shares.png)](docs/img/shares.png)

[![Configuration history with field-level diffs and one-click undo](docs/img/history.png)](docs/img/history.png)

## 🚀 Installation

### Option A: Bare-Metal (Debian 12/13 & Ubuntu 22.04/24.04, x86_64)

The setup script downloads a self-contained bundle (portable Python 3.12 plus locked dependencies), installs it under `/opt/samba-nice-webui`, creates a hardened systemd service, and optionally adds the managed include line to `/etc/samba/smb.conf`. The host needs no Python, pip, uv, or compiler.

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

### Option B: Docker Compose (All Linux Distributions)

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
    pid: "host"            # needed to send SIGHUP to the host's smbd
    security_opt:          # allows the reload signal on AppArmor hosts
      - label=disable
      - apparmor=unconfined
    ports:
      - "8082:8080"
    environment:
      - WEBUI_ADMIN_USER=admin
      - WEBUI_ADMIN_PASSWORD=change-me
      - WEBUI_SECRET_KEY=change-me-to-a-long-random-string
      - ALLOWED_STORAGE_ROOTS=/storage
      - SAMBA_INCLUDE_CONF_PATH=/etc/samba/smb.webui.conf
      - SAMBA_BACKUP_DIR=/etc/samba/.backups
      - SAMBA_PID_FILE=/var/run/samba/smbd.pid
      # - SAMBA_SMB_HOST=nas.local
    volumes:
      - /etc/samba:/etc/samba
      - /var/run/samba:/var/run/samba
      - /srv/samba:/storage   # host folder that holds your shared data
      # Host identity database, required by the Users page. Remove these
      # lines if you only manage shares; they grant the container write
      # access to host credentials.
      - /var/lib/samba/private:/var/lib/samba/private
      - /etc/passwd:/etc/passwd
      - /etc/shadow:/etc/shadow
      - /etc/gshadow:/etc/gshadow
      - /etc/group:/etc/group
```

**3. Start it:**

```bash
docker compose up -d
```

Open `http://<your-server-ip>:8080` and sign in with the credentials you set.

> **Note:** Change `WEBUI_ADMIN_PASSWORD` and `WEBUI_SECRET_KEY` before exposing the app to a network.

Image tags: `latest` follows the newest release, while a version tag such as
`1.1.0` pins an exact release (the git tag is `v1.1.0`; the image tag drops the
leading `v`). Pull a pinned version with
`docker pull ghcr.io/jianyao17/samba-nice-webui:1.1.0`.

## 👥 User & Group Management

The **Users** page creates Samba accounts and Unix groups referenced by a share's
`valid users`, `write list`, and `@groupname` rules. It creates no-login Unix
accounts, sets or changes Samba passwords, enables/disables authentication, and
manages group memberships. Users and groups still referenced by an active share
cannot be deleted, and system accounts or groups (GID below 1000) are protected.
The Groups section only lists groups with GID 1000 and above, so distribution
groups such as `sudo`, `users`, or `www-data` never appear there.

The page lists **Samba accounts** reported by `pdbedit -L`, not every Linux
account. A Linux user becomes a Samba user only after it has a Samba password
(`smbpasswd -a <user>`); accounts without one cannot authenticate and do not
appear on the page. **Add User** creates a new no-login Unix account, so an
existing Linux account still has to be registered with `smbpasswd -a` on the
host.

- **Bare-metal:** the installer provides `smbpasswd` and `testparm` from
  `samba-common-bin`, `pdbedit` from `samba`, and `useradd`/`groupadd` from
  `passwd`; the systemd unit may write `/etc/passwd`, `/etc/shadow`,
  `/etc/group`, `/etc/gshadow`, `/etc/samba`, and `/var/lib/samba/private`.
- **Docker:** the feature needs the host identity database mounted into the
  container:

```yaml
volumes:
  - /var/lib/samba/private:/var/lib/samba/private
  - /etc/passwd:/etc/passwd
  - /etc/shadow:/etc/shadow
  - /etc/group:/etc/group
  - /etc/gshadow:/etc/gshadow
```

Without these mounts the WebUI still manages shares normally, but the Users page
only sees the container's own accounts and changes fail with a clear error.
Mounting `/etc/shadow` gives the container write access to host credentials, so
only enable it on trusted hosts. Disabling or deleting a user blocks new
authentications; existing SMB sessions may stay connected until the client
disconnects.

**Reloading smbd:** the reload button sends `SIGHUP` to the PID in
`SAMBA_PID_FILE`. In Docker this needs `pid: "host"` (or a shared PID namespace
with a Samba sidecar) plus a writable `/var/run/samba` mount. On Docker Desktop
for Windows and macOS, `pid: "host"` points at the Docker VM rather than your
desktop, so the release image cannot signal a Samba daemon running outside that
VM. Run the image on the Linux host, or give the Samba container and the WebUI
the same PID namespace. To diagnose a failure, compare the PID file with the
process table and try the signal manually:

```bash
docker inspect -f '{{.HostConfig.PidMode}}' samba-nice-webui
docker exec samba-nice-webui cat /var/run/samba/smbd.pid
docker exec samba-nice-webui kill -HUP "$(cat /var/run/samba/smbd.pid)"
```

`No such process` means the PID namespace is not shared; `Operation not
permitted` means the container runs without permission to signal the host
daemon (for example rootless Docker or a user namespace remap). `Permission
denied` means a security module blocks the signal, which is the normal result on
Ubuntu because the container runs under the `docker-default` AppArmor profile
and cannot signal the unconfined host `smbd`.

Disable AppArmor for this container in the compose file, then recreate it:

```yaml
    security_opt:
      - apparmor=unconfined
```

```bash
docker compose up -d --force-recreate
```

The container already runs as root with access to `/etc/samba` and the host
identity files, so removing AppArmor confinement for it adds little exposure.
On SELinux hosts use `security_opt: ["label=disable"]` instead.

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
| `SAMBA_PID_FILE` | `/var/run/samba/smbd.pid` | `smbd` PID file used for `SIGHUP` reload |
| `SAMBA_SMB_HOST` | *(empty)* | Hostname/IP shown in SMB addresses. Empty uses the browser's host |
| `SAMBA_SMB_PORT` | `445` | SMB port shown in SMB addresses |
| `ALLOWED_STORAGE_ROOTS` | `/storage` | Comma-separated folders the WebUI may browse or create in. Each root gets its own panel |

> **Migration note:** `SAMBA_BACKEND` was removed. Existing `SAMBA_BACKEND=mock`
> entries are ignored; run the Docker stack instead.

## 💻 Local Setup

Clone the repository first:

```bash
git clone https://github.com/Jianyao17/Samba-Nice-WebUI.git
cd Samba-Nice-WebUI
```

The recommended development path is a Docker stack that runs a real `smbd` plus the WebUI, fully isolated from your host. It works with Docker Desktop and needs no `smb.conf` editing.

```bash
docker compose -f docker-compose.test.yml up --build --watch
```

- **WebUI:** http://localhost:8080 (default login: `admin` / `adminpassword`)
- **Samba:** `smb://localhost:1445/<share_name>`

To reset everything, run `docker compose -f docker-compose.test.yml down -v`.

Running the app directly with `uv run python -m src.main` is supported only on Linux with `testparm` installed (for example with `sudo apt install samba-common-bin`). On Windows and macOS, use the Docker stack above.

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

- **No Docker socket and no `privileged` mode.** The container runs with default capabilities.
- **No shell injection.** Subprocess calls always use argument lists.
- **Path traversal protection.** Browsing and folder creation are strictly limited to `ALLOWED_STORAGE_ROOTS`.
- **Minimal write scope.** Only the include file and the history directory are ever written.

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
tests/             # Unit and integration tests
```

## License
MIT License.