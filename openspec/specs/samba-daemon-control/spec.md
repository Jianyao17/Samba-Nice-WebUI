# samba-daemon-control Specification

## Purpose

Defines how the WebUI reports Samba daemon health, signals configuration reloads,
and behaves when the daemon or its PID file is unavailable.

## Requirements

### Requirement: Report daemon status

The system SHALL determine daemon status from the configured PID file. It SHALL
read the PID, verify that the process exists, and report whether Samba is
running, the PID when known, the number of managed shares, and the time of the
last successful reload in the current application session.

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

### Requirement: Reload configuration with SIGHUP

The system SHALL reload Samba by reading the PID file and sending `SIGHUP` to the
daemon. On success it SHALL record the reload time and report success. The system
SHALL NOT restart or stop the daemon.

#### Scenario: Successful reload

- **WHEN** the PID file contains a valid live PID and the signal is permitted
- **THEN** `SIGHUP` is sent, the last-reload time is updated, and the operation reports success

#### Scenario: Reload without a PID file

- **WHEN** a reload is requested but the PID file does not exist
- **THEN** the operation reports failure, records no reload time, and leaves Samba untouched

#### Scenario: Invalid PID

- **WHEN** the PID file contains a non-numeric or non-positive value
- **THEN** the operation reports failure, records no reload time, and sends no signal

#### Scenario: Signal is not permitted

- **WHEN** the process lacks permission to signal the daemon, for example because of container isolation or AppArmor
- **THEN** the operation reports failure, records no reload time, and logs guidance about the required container permissions

#### Scenario: Shared PID namespace is missing

- **WHEN** the daemon PID exists in the file but cannot be signaled because it is outside the process namespace
- **THEN** the operation reports failure and logs that a shared PID namespace is required

### Requirement: Reload failures do not roll back writes

A validated configuration write SHALL remain applied even when the subsequent
reload signal fails. The failure SHALL be logged, a later manual reload SHALL
surface it, and the saved configuration SHALL NOT be reverted automatically.

#### Scenario: Save succeeds but reload fails

- **WHEN** a share is validated and written but signaling the daemon fails
- **THEN** the share remains in the include file and the failure is logged

#### Scenario: Delete succeeds but reload fails

- **WHEN** a share is removed from the include file but signaling the daemon fails
- **THEN** the deletion remains applied and the failure is logged

### Requirement: Manual reload action

The WebUI SHALL expose a manual reload action that triggers a `SIGHUP` reload and
reports success or failure to the administrator. It SHALL also display daemon
running state, the PID when available, and the last reload time.

#### Scenario: Manual reload succeeds

- **WHEN** the administrator activates the reload action and the daemon accepts the signal
- **THEN** a success notification is shown

#### Scenario: Manual reload fails

- **WHEN** the administrator activates the reload action and the daemon cannot be signaled
- **THEN** a failure notification is shown and the page remains usable

#### Scenario: Last reload is displayed

- **WHEN** no reload has succeeded in the current session
- **THEN** the last-reload display shows that no reload has occurred
