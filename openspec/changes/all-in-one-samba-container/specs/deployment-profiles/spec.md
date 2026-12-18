# Spec Delta

## ADDED Requirements

### Requirement: Uniform full feature set

The system SHALL provide one complete feature set for every supported
installation: share management, storage explorer, configuration history, Samba
user and group management, Samba daemon status, and manual reload. The system
SHALL NOT support deployment profiles or hide features based on whether the
application runs as a Host install or in Docker.

#### Scenario: Host install exposes all administration features

- **WHEN** the WebUI runs as a Host install
- **THEN** shares, storage, history, users and groups, daemon status, and manual reload are available

#### Scenario: Docker container exposes all administration features

- **WHEN** the WebUI runs in the all-in-one Docker container
- **THEN** shares, storage, history, users and groups, daemon status, and manual reload are available

#### Scenario: No profile gating

- **WHEN** the WebUI is running
- **THEN** its available features do not depend on a deployment profile setting

## REMOVED Requirements

### Requirement: Deployment profile feature sets

**Reason**: Deployment profiles no longer exist; every supported installation
provides the complete feature set.

**Migration**: No action for Host installs; use the all-in-one Docker container
for the full feature set in Docker.

### Requirement: Docker profile config-writer behavior

**Reason**: The production container now runs its own Samba daemon and applies
changes directly instead of writing configuration for a host daemon.

**Migration**: Use the all-in-one Docker container or the Host install; both
reload Samba directly after a successful change.

### Requirement: Docker profile navigation and route gating

**Reason**: Deployment profiles are removed, so navigation and routes are no
longer gated by deployment type.

**Migration**: No action; every supported installation exposes the same pages and
actions.

### Requirement: No host identity access in Docker profile

**Reason**: The container now owns and persists its own Samba identity and Unix
account databases under its configured mounts.

**Migration**: Use the container's own `/etc` and `/var/lib/samba` state mounts
instead of host identity databases.
