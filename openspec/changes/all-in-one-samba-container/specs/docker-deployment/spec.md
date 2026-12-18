# Spec Delta

## ADDED Requirements

### Requirement: All-in-one Docker host contract

The Docker deployment SHALL target a Linux host with Docker Engine, the Compose
plugin, and host networking. The container SHALL run its own Samba server, Samba
administration tools, Unix account tools, and the WebUI. It SHALL NOT require a
Samba daemon, Samba packages, or Python on the host, and a host Samba daemon
SHALL be stopped while the container owns SMB ports 445 and 139.

#### Scenario: Supported host

- **WHEN** the container runs on a Linux host without Samba or Python installed
- **THEN** the WebUI and its Samba server start and serve configured shares

#### Scenario: No host Samba required

- **WHEN** the host has no `smbd` process
- **THEN** the container still reports its Samba daemon as running and reloads it after share changes

#### Scenario: Host Samba port conflict

- **WHEN** a host `smbd` is already bound to SMB ports 445 or 139
- **THEN** the container Samba server cannot bind those ports and the operator must stop the host daemon before the container can serve SMB

### Requirement: Production image and tooling

The production image SHALL contain a Python 3.12 runtime with application
dependencies, the application source, `smbd`, `testparm`, `smbpasswd`,
`pdbedit`, and Unix account-management commands (`useradd`, `groupadd`,
`usermod`, `gpasswd`, `userdel`, `groupdel`). It SHALL start `smbd` and the
WebUI, expose container ports `8080`, `445`, and `139`, and SHALL NOT require a
deployment profile setting.

#### Scenario: Self-contained runtime

- **WHEN** the image starts on a host without Python, pip, or a compiler
- **THEN** the WebUI and Samba are available inside the container

#### Scenario: Required tooling is present

- **WHEN** the production image is inspected
- **THEN** Samba validation, password, user, and group management tools are present

#### Scenario: Both services are started

- **WHEN** the production container starts
- **THEN** both `smbd` and the WebUI process are running

### Requirement: Process supervision and lifecycle

The container SHALL supervise the Samba daemon and WebUI as separate managed
processes. It SHALL restart a managed process that exits unexpectedly, stop both
processes cleanly when the container terminates, and ensure the Samba PID file is
written to `SAMBA_PID_FILE` so WebUI status and reload work against the container
daemon.

#### Scenario: Managed processes start

- **WHEN** the container starts successfully
- **THEN** both `smbd` and the WebUI run under the container process supervisor

#### Scenario: Failed process is restarted

- **WHEN** the WebUI or `smbd` exits unexpectedly
- **THEN** the supervisor restarts that process without recreating the container

#### Scenario: Graceful container stop

- **WHEN** the container receives a termination signal
- **THEN** the supervisor stops `smbd` and the WebUI cleanly

#### Scenario: Reload signals the container daemon

- **WHEN** the administrator saves a share or requests a reload
- **THEN** the WebUI reads the container `smbd` PID and sends `SIGHUP` to it

### Requirement: Persistent state mounts

The deployment SHALL persist state through four writable bind mounts:
`/etc/samba` for Samba configuration and share history, `/var/lib/samba` for
Samba account passwords and server identity, `/etc` for container system and
Unix account databases, and `/storage` for shared data. `/etc/samba` SHALL be
mounted independently over `/etc`; runtime files such as `/var/run/samba` need
not be persisted.

#### Scenario: Samba configuration is persisted

- **WHEN** `/etc/samba` is bind-mounted from the host
- **THEN** `smb.conf`, the managed include file, and share history are stored there

#### Scenario: Samba identity state is persisted

- **WHEN** `/var/lib/samba` is bind-mounted from the host
- **THEN** Samba passwords and server identity survive container recreation

#### Scenario: Container account state is persisted

- **WHEN** `/etc` is bind-mounted from the host
- **THEN** Unix users, groups, and system configuration survive container recreation

#### Scenario: Storage is shared

- **WHEN** a host directory is bind-mounted at `/storage`
- **THEN** the Storage page can browse and create folders in it and shares under `/storage` are served

#### Scenario: Samba config mount overlays etc

- **WHEN** both `/etc` and `/etc/samba` are mounted
- **THEN** the container reads and writes Samba configuration from the separate `/etc/samba` mount

### Requirement: Host networking and ports

The deployment SHALL use Docker host networking. The WebUI SHALL listen on
`WEBUI_PORT` (default `8080`) and Samba SHALL serve SMB on ports `445` and `139`
directly on the host. Documentation SHALL instruct the operator to stop any host
Samba daemon before starting the container.

#### Scenario: Host networking is used

- **WHEN** the container starts with host networking
- **THEN** the WebUI and Samba are reachable through the host network interfaces without port publishing

#### Scenario: Default WebUI port

- **WHEN** `WEBUI_PORT` is not configured
- **THEN** the WebUI listens on port `8080` on the host

#### Scenario: Custom WebUI port

- **WHEN** `WEBUI_PORT=9000` is configured
- **THEN** the WebUI listens on host port `9000`

#### Scenario: Standard SMB ports

- **WHEN** the container Samba daemon is running
- **THEN** clients connect to SMB on host ports `445` and `139`

### Requirement: All-in-one container security posture

The production container SHALL run as root with default capabilities and host
networking and SHALL NOT require privileged mode, Docker socket access, host PID
namespace sharing, disabled AppArmor or SELinux confinement, or host identity
file mounts beyond the configured state mounts. It SHALL manage only its own
Samba daemon and account databases.

#### Scenario: Default capabilities are sufficient

- **WHEN** the container starts without privileged mode and without the Docker socket
- **THEN** it manages its Samba daemon, shares, users, groups, and history within its mounts

#### Scenario: No host process access

- **WHEN** the container runs with its default security settings
- **THEN** it has no shared host PID namespace and cannot signal host processes

#### Scenario: Confinement stays enabled

- **WHEN** the container runs on an AppArmor or SELinux host
- **THEN** the deployment does not disable confinement for the container

### Requirement: Container test stack

The repository SHALL provide a test image and Compose stack that run real
`smbd`, Samba client and administration tools, Unix account tools, and the pytest
suite in one container. The stack SHALL exercise the full-feature WebUI and
container bootstrap without a deployment profile, use named volumes for Samba,
account, and storage state, expose WebUI and SMB ports, and be resettable by
removing its volumes.

#### Scenario: Test suite runs by default

- **WHEN** the test image starts without overriding its command
- **THEN** it runs the pytest suite inside the container

#### Scenario: Interactive test stack

- **WHEN** the test stack runs without forcing pytest-only mode
- **THEN** it initializes the container state, starts `smbd`, and starts the WebUI

#### Scenario: Full features are covered

- **WHEN** the integration suite runs in the test stack
- **THEN** it covers Samba reload, user and group management, and forced root share ownership against the container's own Samba instance

#### Scenario: Test ports

- **WHEN** the test stack is running
- **THEN** the WebUI is reachable on host port `8080` and Samba on host port `1445`

#### Scenario: Reset

- **WHEN** the operator removes the test stack with its volumes
- **THEN** the next start begins from an empty Samba, account, and storage state

### Requirement: First-start container initialization

On first start with an empty `/etc` mount, the container SHALL populate `/etc`
from image defaults without host-side setup, preserving file modes and symlinks
and excluding `samba`, `hosts`, `hostname`, and `resolv.conf`. On later starts it
SHALL preserve existing `/etc` contents and account databases without overwriting
them.

#### Scenario: Empty etc is seeded

- **WHEN** the container starts with an empty `/etc` bind mount
- **THEN** account databases and system configuration files are present in `/etc` before Samba and the WebUI start

#### Scenario: Docker-managed files are untouched

- **WHEN** the container populates `/etc`
- **THEN** `hosts`, `hostname`, and `resolv.conf` remain managed by Docker

#### Scenario: Existing accounts are preserved

- **WHEN** the container restarts with an already populated `/etc` mount
- **THEN** existing Unix users and groups are preserved

#### Scenario: No host-side preparation

- **WHEN** the operator starts the container with empty bind-mounted folders
- **THEN** initialization completes inside the container without an external script or manual copy

### Requirement: Samba include configuration contract

The WebUI SHALL manage only `SAMBA_INCLUDE_CONF_PATH` and SHALL NOT edit the
primary `smb.conf`. Container startup SHALL ensure `/etc/samba/smb.conf` exists
and includes the managed file as the last directive of `[global]`, creating a
minimal standalone configuration when absent and inserting the include when
missing without overwriting existing settings.

#### Scenario: Include is created on empty config

- **WHEN** `/etc/samba/smb.conf` does not exist
- **THEN** container startup creates a standalone Samba configuration whose last `[global]` directive includes `SAMBA_INCLUDE_CONF_PATH`

#### Scenario: Missing include is inserted

- **WHEN** `/etc/samba/smb.conf` exists without the managed include
- **THEN** container startup inserts the include as the last directive of `[global]` and preserves other settings

#### Scenario: Include is already present

- **WHEN** `/etc/samba/smb.conf` already contains the managed include
- **THEN** container startup does not add a duplicate directive

#### Scenario: Primary file is untouched by WebUI saves

- **WHEN** a share is saved or deleted through the WebUI
- **THEN** only the managed include file and history are written by the WebUI

### Requirement: Persistent state across recreation

After container removal and recreation with the same state and data mounts,
Samba share definitions, configuration history, Unix users and groups, Samba
passwords, and Samba server identity SHALL remain available. No account or share
state SHALL be recreated as empty when the persisted mounts are present. The
documented deployment SHALL use a stable container hostname so Samba's
per-host SID key stays unchanged.

#### Scenario: Users and passwords survive recreation

- **WHEN** a container with persisted `/etc` and `/var/lib/samba` mounts is removed and recreated
- **THEN** an existing Samba user can authenticate with the previously set password

#### Scenario: Shares and history survive recreation

- **WHEN** a container with a persisted `/etc/samba` mount is removed and recreated
- **THEN** share definitions and configuration history remain listed

#### Scenario: Server identity survives recreation

- **WHEN** the container is recreated with its persisted `/var/lib/samba` mount
  and stable hostname
- **THEN** the Samba server identity is preserved

## REMOVED Requirements

### Requirement: Supported Docker host

**Reason**: Replaced by the all-in-one container host contract, which no longer
requires Samba or Python on the host.

**Migration**: Use the all-in-one deployment with host networking and the
container's own Samba runtime.

### Requirement: Host Samba include contract

**Reason**: The container now owns its Samba configuration and bootstraps its own
`smb.conf`; the old host include contract described a host daemon outside the
container.

**Migration**: Use the container's `/etc/samba` mount and the startup include
bootstrap; for Host installs the installer continues to add the include line.

### Requirement: Production image contents

**Reason**: Replaced by the self-contained Samba image and tooling contract.

**Migration**: Use the production image that includes `smbd`, Samba
administration tools, and Unix account tools.

### Requirement: Required mounts

**Reason**: Replaced by the four-mount persistent state contract, which also
covers `/etc` accounts and `/var/lib/samba` identity state.

**Migration**: Mount `/etc/samba`, `/var/lib/samba`, `/etc`, and `/storage` as
documented.

### Requirement: Port exposure

**Reason**: The deployment now uses host networking and serves SMB on standard
ports directly rather than publishing only the WebUI port.

**Migration**: Use `network_mode: host` and stop any host `smbd` before starting
the container.

### Requirement: Container security posture

**Reason**: Replaced by the all-in-one container security posture, which covers
supervising the container's own Samba daemon and account databases.

**Migration**: Keep default container capabilities and confinement; do not add
privileged mode, Docker socket access, or host PID namespace sharing.

### Requirement: Isolated test stack

**Reason**: Replaced by the container test stack that exercises the unified
full-feature application and container bootstrap.

**Migration**: Use the updated `Dockerfile` `test` target and `docker-compose.test.yml`.

### Requirement: Host-managed Samba reload

**Reason**: The container runs its own Samba daemon, so the WebUI reloads it
directly and host-side watcher units are no longer required.

**Migration**: Remove host reload watcher units and use the all-in-one container
where the WebUI signals its own `smbd` with `SIGHUP`.
