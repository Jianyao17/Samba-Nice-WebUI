# deployment-profiles Specification

## Purpose

Defines the deployment profiles that determine which Samba administration
features are available, so Host and Docker installations present an honest and
consistent set of capabilities.

## Requirements

### Requirement: Deployment profile feature sets

The system SHALL support two deployment profiles. The `host` profile SHALL
provide the complete feature set: share management, storage explorer,
configuration history, user and group management, Samba daemon status, and
manual reload. The `docker` profile SHALL provide only share management, storage
explorer, and configuration history.

#### Scenario: Host profile enables all administration features

- **WHEN** the WebUI runs with the `host` profile
- **THEN** shares, storage, history, users and groups, daemon status, and manual reload are available

#### Scenario: Docker profile limits feature set

- **WHEN** the WebUI runs with the `docker` profile
- **THEN** shares, storage, and configuration history are available, while user/group management and daemon status or reload controls are unavailable

#### Scenario: Profile is fixed for the process

- **WHEN** the WebUI is running with one profile
- **THEN** the available features do not change until the process is restarted with a different profile

### Requirement: Docker profile config-writer behavior

In the `docker` profile, saving or deleting a share SHALL validate and atomically
write the managed include file, record configuration history, and report that
the change was saved for the host to apply. It SHALL NOT read a Samba PID file,
send `SIGHUP`, or require a Samba daemon to be present in the container.

#### Scenario: Save succeeds without daemon access

- **WHEN** an administrator saves a valid share in the `docker` profile
- **THEN** the include file is updated and history is recorded without reading a PID file or signalling a daemon

#### Scenario: Save does not claim immediate reload

- **WHEN** a share change is saved in the `docker` profile
- **THEN** the success message indicates the configuration was saved for host-side reload rather than signalling Samba directly

#### Scenario: Validation failure still blocks write

- **WHEN** the configuration fails validation in the `docker` profile
- **THEN** the include file and history remain unchanged

### Requirement: Docker profile navigation and route gating

The `docker` profile SHALL hide the Users navigation entry and SHALL NOT expose
user or group management through the `/users` route. It SHALL hide the manual
reload action from the application header. The `host` profile SHALL keep these
entries and actions visible.

#### Scenario: Users page is unavailable in Docker

- **WHEN** a user requests `/users` in the `docker` profile
- **THEN** the WebUI does not show user or group management content or perform user management operations

#### Scenario: Navigation is profile-aware

- **WHEN** the WebUI renders navigation in the `docker` profile
- **THEN** the Users link is absent, while Dashboard, Shares, Storage, and History remain available

#### Scenario: Reload control is profile-aware

- **WHEN** the WebUI renders the header in the `docker` profile
- **THEN** no manual reload button is shown

### Requirement: No host identity access in Docker profile

In the `docker` profile, the application SHALL NOT invoke Samba user or group
management tools and SHALL NOT depend on host identity files being mounted.

#### Scenario: Docker startup without identity mounts

- **WHEN** the WebUI starts with the `docker` profile and no host identity files are mounted
- **THEN** startup succeeds and share, storage, and history features work normally

#### Scenario: No user management operations

- **WHEN** the WebUI runs with the `docker` profile
- **THEN** no user or group creation, modification, listing, or deletion operation is exposed
