# Spec Delta

## MODIFIED Requirements

### Requirement: Supported Docker host

The Docker deployment SHALL target a Linux host that runs Samba, with Docker Engine and the Compose plugin installed. The production WebUI container SHALL act only as a configuration writer for the host's existing `smbd`; it SHALL NOT be treated as a replacement Samba server or as a manager of host Samba accounts or daemon processes.

#### Scenario: Supported host

- **WHEN** the image runs on a Linux host with `smbd` installed and running
- **THEN** the WebUI manages shares, storage, and history, and the host applies saved configuration changes

#### Scenario: Host without Samba

- **WHEN** the image runs on a host without a Samba daemon
- **THEN** share editing, storage, and history still work, while no daemon status is reported by the container

### Requirement: Host Samba include contract

The host `smb.conf` SHALL contain an include directive for the file named by `SAMBA_INCLUDE_CONF_PATH`, placed as the last directive of the `[global]` section. The WebUI SHALL manage only that include file and SHALL NOT edit the primary `smb.conf`.

#### Scenario: Include is present

- **WHEN** `smb.conf` includes the managed file as the last `[global]` directive
- **THEN** saved shares are visible to the host Samba daemon after the host reloads Samba

#### Scenario: Include is missing

- **WHEN** the managed include file is not referenced by `smb.conf`
- **THEN** the WebUI still writes shares, but Samba does not serve them until the operator adds the include

#### Scenario: Primary file is untouched

- **WHEN** any share is saved or deleted
- **THEN** `smb.conf` is not modified by the WebUI

### Requirement: Production image contents

The production image SHALL contain a Python 3.12 runtime with application dependencies, the application source, and `testparm`. It SHALL NOT contain user or group management tooling (`pdbedit`, `smbpasswd`, `useradd`, `groupadd`) and SHALL NOT require a compiler, `uv`, or a system Python on the host. It SHALL expose the WebUI on container port `8080` and SHALL run with the `docker` deployment profile by default.

#### Scenario: Self-contained runtime

- **WHEN** the image starts on a host without Python, pip, or a compiler
- **THEN** the WebUI starts and serves the login page

#### Scenario: Required tooling is present

- **WHEN** a share is validated inside the container
- **THEN** `testparm` is available

#### Scenario: No host administration tooling

- **WHEN** the production image is inspected
- **THEN** it does not include `pdbedit`, `smbpasswd`, `useradd`, or `groupadd`

#### Scenario: No Samba daemon in the image

- **WHEN** the production image starts
- **THEN** it starts the WebUI process, not its own `smbd`

### Requirement: Required mounts

The deployment SHALL mount the host `/etc/samba` directory writable so the WebUI can read and write the managed include file and configuration history. It SHALL mount each host directory used as a storage root at the container path configured in `ALLOWED_STORAGE_ROOTS`. The deployment SHALL NOT require mounting `/var/run/samba` or any host identity database.

#### Scenario: Samba configuration is shared

- **WHEN** the host `/etc/samba` is mounted
- **THEN** the WebUI reads and writes the same include file that the host daemon reads

#### Scenario: PID file is shared

- **WHEN** `/var/run/samba` is not mounted in the production container
- **THEN** the container neither reads a host PID file nor signals the daemon

#### Scenario: Storage is shared

- **WHEN** a host storage directory is mounted at a configured root
- **THEN** the Storage page can browse and create folders in it

#### Scenario: Minimal runtime mounts

- **WHEN** the deployment starts
- **THEN** only Samba configuration, storage roots, and configured backup storage need to be mounted

### Requirement: Container security posture

The production container SHALL run as root with default capabilities and SHALL NOT require privileged mode, access to the Docker socket, host PID namespace sharing, or disabled AppArmor/SELinux confinement.

#### Scenario: Default capabilities are sufficient

- **WHEN** the container starts without privileged mode and without the Docker socket
- **THEN** it manages shares, storage, and configuration history within its mounts

#### Scenario: No host process access

- **WHEN** the container runs with its default security settings
- **THEN** it has no shared host PID namespace and cannot signal host processes

#### Scenario: Confinement stays enabled

- **WHEN** the container runs on an AppArmor or SELinux host
- **THEN** the deployment does not disable confinement for the container

### Requirement: Isolated test stack

The repository SHALL provide a test stack that runs a real `smbd`, Samba client and administration tools, and the test suite in one container. The stack SHALL run the WebUI with the `host` profile inside the container so the primary feature set is covered. It SHALL use named volumes for its Samba state and storage, expose the WebUI and SMB ports, and be resettable by removing its volumes.

#### Scenario: Test suite runs by default

- **WHEN** the test image starts without overriding its command
- **THEN** it runs the pytest suite inside the container

#### Scenario: Interactive test stack

- **WHEN** the test stack runs with `PYTEST_ONLY=0`
- **THEN** it seeds Samba configuration, starts `smbd`, and starts the WebUI with the `host` deployment profile

#### Scenario: Primary path is covered

- **WHEN** the integration suite runs in the test stack
- **THEN** it exercises the `host` profile, including Samba reload and user/group management against the container's own Samba instance

#### Scenario: Test ports

- **WHEN** the test stack is running
- **THEN** the WebUI is reachable on host port `8080` and Samba on host port `1445`

#### Scenario: Reset

- **WHEN** the operator removes the test stack with its volumes
- **THEN** the next start begins from an empty Samba and storage state

## ADDED Requirements

### Requirement: Host-managed Samba reload

The Docker deployment SHALL rely on the host to reload Samba after the managed include file changes. The documentation SHALL describe a host-side watcher such as a systemd `.path` unit that runs a one-shot reload command when the include file changes. The WebUI SHALL NOT need to know the daemon PID or run inside the host PID namespace.

#### Scenario: WebUI change triggers host reload

- **WHEN** the WebUI atomically replaces the managed include file
- **THEN** the host watcher reloads Samba without the container signalling the daemon

#### Scenario: Manual file edit triggers host reload

- **WHEN** an administrator edits the managed include file directly on the host
- **THEN** the same host watcher reloads Samba

#### Scenario: Reload failure is visible on the host

- **WHEN** the host reload command fails
- **THEN** the failure is recorded by the host service manager rather than being reported as a successful Samba reload by the container

## REMOVED Requirements

### Requirement: Identity database mounts

**Reason**: The Docker profile no longer offers user or group management, so the container no longer needs access to host credential databases.

**Migration**: Remove `/var/lib/samba/private`, `/etc/passwd`, `/etc/shadow`, `/etc/group`, and `/etc/gshadow` mounts from the Compose file. Manage Samba accounts on the host, or use the Host install for WebUI-based user management.

### Requirement: Shared PID namespace

**Reason**: The Docker profile does not signal `smbd`; host-side reload replaces in-container SIGHUP reload.

**Migration**: Remove `pid: "host"` from the Compose file and configure the host reload watcher described in the Docker deployment documentation.

### Requirement: Security module permission

**Reason**: The container no longer signals the host daemon, so AppArmor or SELinux confinement does not need to be disabled.

**Migration**: Remove `security_opt` entries such as `label=disable` and `apparmor=unconfined` from the Compose file.
