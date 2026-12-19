# Spec Delta

## MODIFIED Requirements

### Requirement: Report daemon status

In the `host` profile, the system SHALL determine daemon status from the configured PID file. It SHALL read the PID, verify that the process exists, and report whether Samba is running, the PID when known, the number of managed shares, and the time of the last successful reload in the current application session. In the `docker` profile, the system SHALL NOT inspect a PID file or report a stopped daemon.

#### Scenario: Daemon is running

- **WHEN** the PID file contains the PID of a live process in the `host` profile
- **THEN** status reports running, exposes that PID, and includes the managed share count

#### Scenario: PID file is missing

- **WHEN** the configured PID file does not exist in the `host` profile
- **THEN** status reports stopped with no PID and does not raise an error

#### Scenario: PID file is malformed

- **WHEN** the PID file contains a value that is not a valid integer in the `host` profile
- **THEN** status reports stopped with no PID

#### Scenario: Process is not running

- **WHEN** the PID file references a process that no longer exists in the `host` profile
- **THEN** status reports stopped with no PID

#### Scenario: Status check is not permitted

- **WHEN** the process cannot be inspected because of a permission error in the `host` profile
- **THEN** status reports stopped with no PID instead of failing the page

#### Scenario: Docker profile skips daemon inspection

- **WHEN** the WebUI runs in the `docker` profile
- **THEN** daemon status is not derived from a PID file and the WebUI does not report Samba as stopped

### Requirement: Reload configuration with SIGHUP

In the `host` profile, the system SHALL reload Samba by reading the PID file and sending `SIGHUP` to the daemon. On success it SHALL record the reload time and report success. The system SHALL NOT restart or stop the daemon. In the `docker` profile, the system SHALL NOT read the PID file or send any signal to Samba.

#### Scenario: Successful reload

- **WHEN** the PID file contains a valid live PID in the `host` profile and the signal is permitted
- **THEN** `SIGHUP` is sent, the last-reload time is updated, and the operation reports success

#### Scenario: Reload without a PID file

- **WHEN** a reload is requested in the `host` profile but the PID file does not exist
- **THEN** the operation reports failure, records no reload time, and leaves Samba untouched

#### Scenario: Invalid PID

- **WHEN** the PID file contains a non-numeric or non-positive value in the `host` profile
- **THEN** the operation reports failure, records no reload time, and sends no signal

#### Scenario: Signal is not permitted

- **WHEN** the process lacks permission to signal the daemon in the `host` profile
- **THEN** the operation reports failure, records no reload time, and logs guidance about the required permissions

#### Scenario: Shared PID namespace is missing

- **WHEN** the daemon PID is not visible from the container in the `docker` profile
- **THEN** no reload signal is attempted and the configuration save still succeeds

#### Scenario: Docker profile does not signal Samba

- **WHEN** a share is saved or deleted in the `docker` profile
- **THEN** no PID file is read and no signal is sent to any Samba process

### Requirement: Manual reload action

The WebUI SHALL expose a manual reload action in the `host` profile that triggers a `SIGHUP` reload and reports success or failure to the administrator. It SHALL display daemon running state, the PID when available, and the last reload time. In the `docker` profile, the WebUI SHALL NOT expose a manual reload action.

#### Scenario: Manual reload succeeds

- **WHEN** the administrator activates the reload action in the `host` profile and the daemon accepts the signal
- **THEN** a success notification is shown

#### Scenario: Manual reload fails

- **WHEN** the administrator activates the reload action in the `host` profile and the daemon cannot be signaled
- **THEN** a failure notification is shown and the page remains usable

#### Scenario: Last reload is displayed

- **WHEN** no reload has succeeded in the current session in the `host` profile
- **THEN** the last-reload display shows that no reload has occurred

#### Scenario: Docker profile has no reload action

- **WHEN** the WebUI runs in the `docker` profile
- **THEN** no manual reload control is shown or available
