# Spec Delta

## ADDED Requirements

### Requirement: Daemon status in every deployment

The system SHALL determine daemon status from the configured PID file in every
deployment. It SHALL read the PID, verify that the process exists, and report
whether Samba is running, the PID when known, the number of managed shares, and
the time of the last successful reload in the current application session. A
missing, malformed, dead, or unreadable PID SHALL be reported as stopped.

#### Scenario: Daemon is running

- **WHEN** the PID file contains the PID of a live process
- **THEN** status reports running, exposes that PID, and includes the managed share count

#### Scenario: PID file is missing

- **WHEN** the configured PID file does not exist
- **THEN** status reports stopped with no PID and does not raise an error

#### Scenario: PID file is malformed

- **WHEN** the PID file contains a value that is not a valid integer
- **THEN** status reports stopped with no PID

#### Scenario: Process is not running

- **WHEN** the PID file references a process that no longer exists
- **THEN** status reports stopped with no PID

#### Scenario: Status check is not permitted

- **WHEN** the process cannot be inspected because of a permission error
- **THEN** status reports stopped with no PID instead of failing the page

### Requirement: SIGHUP reload in every deployment

The system SHALL reload Samba by reading the configured PID file and sending
`SIGHUP` to the daemon in every deployment. On success it SHALL record the
reload time and report success. The system SHALL NOT restart or stop the daemon.

#### Scenario: Successful reload

- **WHEN** the PID file contains a valid live PID and the signal is permitted
- **THEN** `SIGHUP` is sent, the last-reload time is updated, and the operation reports success

#### Scenario: Reload inside the container

- **WHEN** the WebUI runs in the all-in-one container and a share change succeeds
- **THEN** it signals the container's `smbd` using the PID from `SAMBA_PID_FILE`

#### Scenario: Reload without a PID file

- **WHEN** a reload is requested but the PID file does not exist
- **THEN** the operation reports failure, records no reload time, and leaves Samba untouched

#### Scenario: Invalid PID

- **WHEN** the PID file contains a non-numeric or non-positive value
- **THEN** the operation reports failure, records no reload time, and sends no signal

#### Scenario: Signal is not permitted

- **WHEN** the process lacks permission to signal the daemon
- **THEN** the operation reports failure, records no reload time, and logs guidance about the required permissions

### Requirement: Manual reload in every deployment

The WebUI SHALL expose a manual reload action in every deployment that triggers a
`SIGHUP` reload and reports success or failure to the administrator. It SHALL
display daemon running state, the PID when available, and the last reload time.

#### Scenario: Manual reload succeeds

- **WHEN** the administrator activates the reload action and the daemon accepts the signal
- **THEN** a success notification is shown

#### Scenario: Manual reload fails

- **WHEN** the administrator activates the reload action and the daemon cannot be signaled
- **THEN** a failure notification is shown and the page remains usable

#### Scenario: Last reload is displayed

- **WHEN** no reload has succeeded in the current session
- **THEN** the last-reload display shows that no reload has occurred

#### Scenario: Container exposes manual reload

- **WHEN** the WebUI runs in the all-in-one container
- **THEN** the manual reload action is available and signals the container's Samba daemon

## REMOVED Requirements

### Requirement: Report daemon status

**Reason**: Replaced by daemon status behavior that applies to every deployment.

**Migration**: No action; status always uses the configured PID file.

### Requirement: Reload configuration with SIGHUP

**Reason**: Replaced by SIGHUP reload behavior that applies to every deployment.

**Migration**: No action; every supported deployment reloads its own Samba daemon.

### Requirement: Manual reload action

**Reason**: Replaced by the always-available manual reload action.

**Migration**: No action; the reload control is always available.
