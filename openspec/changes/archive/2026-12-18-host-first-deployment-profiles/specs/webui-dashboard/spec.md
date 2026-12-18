# Spec Delta

## MODIFIED Requirements

### Requirement: Daemon status summary

In the `host` profile, the dashboard SHALL report whether `smbd` is running by reading the configured PID file and checking that the process is alive. It SHALL show the running state and the PID when available, or a stopped state and `N/A` when the PID cannot be read. In the `docker` profile, the dashboard SHALL NOT show a running or stopped daemon state, PID, or `N/A`.

#### Scenario: Daemon is running

- **WHEN** the PID file contains a live process ID in the `host` profile
- **THEN** the dashboard shows a running state with that PID

#### Scenario: Daemon is stopped

- **WHEN** the PID file is missing or contains a process that is no longer alive in the `host` profile
- **THEN** the dashboard shows a stopped state and no PID

#### Scenario: PID file is unreadable

- **WHEN** the PID file exists but cannot be parsed or read in the `host` profile
- **THEN** the dashboard reports a stopped state instead of failing the page

#### Scenario: Docker profile avoids false daemon state

- **WHEN** the dashboard renders in the `docker` profile
- **THEN** it does not report Samba as stopped or running and does not display a PID

### Requirement: Last reload time

In the `host` profile, the dashboard SHALL show the local time of the last successful SMB reload performed by the WebUI, or `Never` when no reload has succeeded in the current process. In the `docker` profile, the dashboard SHALL NOT show a WebUI-performed reload time.

#### Scenario: Reload has succeeded

- **WHEN** the WebUI has successfully signalled `smbd` to reload in the `host` profile
- **THEN** the dashboard shows the time of that reload

#### Scenario: No reload yet

- **WHEN** the WebUI has not reloaded Samba since it started in the `host` profile
- **THEN** the dashboard shows `Never`

#### Scenario: Docker profile has no reload timestamp

- **WHEN** the dashboard renders in the `docker` profile
- **THEN** no "last reload" value is presented as a WebUI action

## ADDED Requirements

### Requirement: Docker profile configuration status

In the `docker` profile, the dashboard SHALL show configuration management status instead of daemon status: the managed include file name or path, its last modification time when available, and a note that the host applies configuration changes automatically. It SHALL render successfully when the include file does not exist yet.

#### Scenario: Configuration status is shown

- **WHEN** the dashboard renders in the `docker` profile with an existing include file
- **THEN** it shows the managed include file and its last modification time with a note that the host applies changes

#### Scenario: Missing include file

- **WHEN** the dashboard renders in the `docker` profile and the include file does not exist
- **THEN** the configuration status still renders without a daemon error or failed page
