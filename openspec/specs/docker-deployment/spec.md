# docker-deployment Specification

## Purpose

Describe how the WebUI runs in Docker against Samba and host storage, including the host contract, container contents, mounts, and isolated test stack.

## Requirements

### Requirement: Supported Docker host

The Docker deployment SHALL target a Linux host that runs Samba, with Docker Engine and the Compose plugin installed. The production WebUI container SHALL manage an existing host `smbd` and SHALL NOT be treated as a replacement Samba server.

#### Scenario: Supported host

- **WHEN** the image runs on a Linux host with `smbd` installed and running
- **THEN** the WebUI can manage shares and reload the host daemon

#### Scenario: Host without Samba

- **WHEN** the image runs on a host without a Samba daemon
- **THEN** share editing may still work, but daemon status and reload do not reflect a running Samba service

### Requirement: Host Samba include contract

The host `smb.conf` SHALL contain an include directive for the file named by `SAMBA_INCLUDE_CONF_PATH`, placed as the last directive of the `[global]` section. The WebUI SHALL manage only that include file and SHALL NOT edit the primary `smb.conf`.

#### Scenario: Include is present

- **WHEN** `smb.conf` includes the managed file as the last `[global]` directive
- **THEN** saved shares are visible to the host Samba daemon after a reload

#### Scenario: Include is missing

- **WHEN** the managed include file is not referenced by `smb.conf`
- **THEN** the WebUI still writes shares, but Samba does not serve them until the operator adds the include

#### Scenario: Primary file is untouched

- **WHEN** any share is saved or deleted
- **THEN** `smb.conf` is not modified by the WebUI

### Requirement: Production image contents

The production image SHALL contain a Python 3.12 runtime with application dependencies, the application source, `testparm`, `pdbedit`, `smbpasswd`, `useradd`, and `groupadd`. It SHALL NOT require a compiler, `uv`, or a system Python on the host, and it SHALL expose the WebUI on container port `8080`.

#### Scenario: Self-contained runtime

- **WHEN** the image starts on a host without Python, pip, or a compiler
- **THEN** the WebUI starts and serves the login page

#### Scenario: Required tooling is present

- **WHEN** a share is validated or a Samba user is managed
- **THEN** `testparm`, `pdbedit`, `smbpasswd`, `useradd`, and `groupadd` are available inside the container

#### Scenario: No Samba daemon in the image

- **WHEN** the production image starts
- **THEN** it starts the WebUI process, not its own `smbd`

### Requirement: Required mounts

The deployment SHALL mount the host `/etc/samba` directory and `/var/run/samba` directory into the container. It SHALL mount each host directory used as a storage root at the container path configured in `ALLOWED_STORAGE_ROOTS`. Mounts SHALL be writable where the WebUI must write.

#### Scenario: Samba configuration is shared

- **WHEN** the host `/etc/samba` is mounted
- **THEN** the WebUI reads and writes the same include file that the host daemon reads

#### Scenario: PID file is shared

- **WHEN** the host `/var/run/samba` is mounted writable
- **THEN** the container can read the host PID file and signal the daemon

#### Scenario: Storage is shared

- **WHEN** a host storage directory is mounted at a configured root
- **THEN** the Storage page can browse and create folders in it

### Requirement: Identity database mounts

To manage host Samba users and groups, the deployment SHALL mount `/var/lib/samba/private`, `/etc/passwd`, `/etc/shadow`, `/etc/group`, and `/etc/gshadow`. Without these mounts, share management SHALL continue to work while user management sees only the container's own accounts.

#### Scenario: Identity database is mounted

- **WHEN** all identity paths are mounted
- **THEN** the Users page can list and manage host Samba accounts and groups

#### Scenario: Identity database is absent

- **WHEN** the identity mounts are omitted
- **THEN** share management still works and user changes fail or show only container-local accounts

### Requirement: Shared PID namespace

The container SHALL share the host PID namespace, or the PID namespace of the Samba container, so that the PID from `SAMBA_PID_FILE` refers to the host `smbd`. Without a shared namespace, saving a share SHALL still succeed but the reload signal SHALL fail.

#### Scenario: Shared namespace reloads Samba

- **WHEN** the container uses the host PID namespace and reads a valid PID
- **THEN** a successful save sends `SIGHUP` and Samba reloads without downtime

#### Scenario: Isolated namespace

- **WHEN** the container has its own PID namespace
- **THEN** the save is written but the reload reports failure because the PID is not visible

### Requirement: Port exposure

The deployment SHALL publish container port `8080` to a host port chosen by the operator. The internal port SHALL remain `8080` unless the application is configured otherwise.

#### Scenario: Default mapping

- **WHEN** the operator publishes `8080:8080`
- **THEN** the WebUI is reachable on host port `8080`

#### Scenario: Alternate host port

- **WHEN** the operator publishes `8082:8080`
- **THEN** the WebUI is reachable on host port `8082` while the container still listens on `8080`

### Requirement: Security module permission

The deployment SHALL allow the container to signal the host `smbd`. On hosts where AppArmor or SELinux blocks that signal, the container SHALL run with confinement disabled for this container or with an equivalent permission grant.

#### Scenario: AppArmor blocks the signal

- **WHEN** the container runs under a confinement profile that denies signalling the host daemon
- **THEN** reload fails until the deployment disables that confinement for the container

#### Scenario: SELinux blocks the signal

- **WHEN** SELinux denies the signal
- **THEN** the deployment uses a label-disable option or an equivalent policy allowance

### Requirement: Container security posture

The production container SHALL run as root with default capabilities and SHALL NOT require privileged mode or access to the Docker socket.

#### Scenario: Default capabilities are sufficient

- **WHEN** the container starts without privileged mode and without the Docker socket
- **THEN** it manages shares, storage, and users within its mounts

### Requirement: Isolated test stack

The repository SHALL provide a test stack that runs a real `smbd`, Samba client tools, and the test suite in one container. The stack SHALL use named volumes for its Samba state and storage, expose the WebUI and SMB ports, and be resettable by removing its volumes.

#### Scenario: Test suite runs by default

- **WHEN** the test image starts without overriding its command
- **THEN** it runs the pytest suite inside the container

#### Scenario: Interactive test stack

- **WHEN** the test stack runs with `PYTEST_ONLY=0`
- **THEN** it seeds Samba configuration, starts `smbd`, and then starts the WebUI

#### Scenario: Test ports

- **WHEN** the test stack is running
- **THEN** the WebUI is reachable on host port `8080` and Samba on host port `1445`

#### Scenario: Reset

- **WHEN** the operator removes the test stack with its volumes
- **THEN** the next start begins from an empty Samba and storage state

### Requirement: Published images

Released images SHALL be published for Linux hosts with a `latest` tag that follows the newest release and a version tag that pins an exact release.

#### Scenario: Pin a release

- **WHEN** the operator pulls a version tag such as `1.1.0`
- **THEN** the deployment runs that exact release rather than the newest one

#### Scenario: Follow latest

- **WHEN** the operator pulls `latest`
- **THEN** the deployment runs the newest published release
