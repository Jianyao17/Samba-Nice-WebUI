# Spec Delta

## ADDED Requirements

### Requirement: Daemon status in every deployment

In every deployment, the dashboard SHALL report whether `smbd` is running by
reading the configured PID file and checking that the process is alive. It SHALL
show the running state and the PID when available, or a stopped state and `N/A`
when the PID cannot be read.

#### Scenario: Daemon is running

- **WHEN** the PID file contains a live process ID
- **THEN** the dashboard shows a running state with that PID

#### Scenario: Daemon is stopped

- **WHEN** the PID file is missing or contains a process that is no longer alive
- **THEN** the dashboard shows a stopped state and no PID

#### Scenario: PID file is unreadable

- **WHEN** the PID file exists but cannot be parsed or read
- **THEN** the dashboard reports a stopped state instead of failing the page

#### Scenario: Container dashboard reports daemon state

- **WHEN** the dashboard renders in the all-in-one container with its Samba daemon running
- **THEN** it shows the running state and the container `smbd` PID

### Requirement: Last reload in every deployment

In every deployment, the dashboard SHALL show the local time of the last
successful SMB reload performed by the WebUI, or `Never` when no reload has
succeeded in the current process.

#### Scenario: Reload has succeeded

- **WHEN** the WebUI has successfully signaled `smbd` to reload
- **THEN** the dashboard shows the time of that reload

#### Scenario: No reload yet

- **WHEN** the WebUI has not reloaded Samba since it started
- **THEN** the dashboard shows `Never`

## REMOVED Requirements

### Requirement: Daemon status summary

**Reason**: Replaced by daemon status behavior that applies to every deployment.

**Migration**: No action; the dashboard always shows daemon status.

### Requirement: Last reload time

**Reason**: Replaced by last-reload behavior that applies to every deployment.

**Migration**: No action; the dashboard always shows the WebUI reload time.

### Requirement: Docker profile configuration status

**Reason**: The Docker container now runs and reloads its own Samba daemon, so
the reduced configuration-writer dashboard no longer applies.

**Migration**: Use the standard daemon status and reload summary shown in every
deployment.
