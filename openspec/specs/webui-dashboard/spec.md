# webui-dashboard Specification

## Purpose

Give administrators a single overview of Samba daemon health, configured shares, storage roots, and the client-facing share addresses.

## Requirements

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

### Requirement: Share summary

The dashboard SHALL show the number of shares currently managed in the dedicated include file. When no share exists it SHALL show an empty state with a link to the share management page.

#### Scenario: Share count

- **WHEN** the include file contains three valid shares
- **THEN** the dashboard reports three shares

#### Scenario: No shares

- **WHEN** the include file is missing or contains no share
- **THEN** the dashboard reports zero shares and offers a link to add one

### Requirement: Active share table

The dashboard SHALL list every managed share with its name, target path, access mode, guest access, valid users, and write list. Access SHALL read `Read-Only` or `Read/Write`; guest access SHALL read `Yes` or `No`; an empty valid-users or write-list value SHALL read `Everyone` or `None` respectively.

#### Scenario: Share fields are shown

- **WHEN** a share defines a path, read-only mode, guest access, valid users, and a write list
- **THEN** the table shows each value in its own column

#### Scenario: Empty access lists

- **WHEN** a share defines no valid users and no write list
- **THEN** the table shows `Everyone` for valid users and `None` for the write list

#### Scenario: Table is sortable

- **WHEN** the user activates a column header
- **THEN** the rows are sorted by that column

### Requirement: Storage root summary

The dashboard SHALL show the number of configured allowed storage roots and a comma-separated summary of their paths.

#### Scenario: Multiple roots

- **WHEN** two storage roots are configured
- **THEN** the dashboard reports a count of two and lists both paths

#### Scenario: Single root

- **WHEN** exactly one storage root is configured
- **THEN** the dashboard reports a count of one and lists that path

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

### Requirement: Client-facing SMB addresses

For each share, the WebUI SHALL display an `smb://` URI and, when the host can be represented, a Windows UNC path. The URI SHALL omit the port when it is the standard SMB port, include a non-standard port, percent-encode the share name, and bracket IPv6 literals. The UNC path SHALL be shown only for a host without a colon when the standard port is in use.

#### Scenario: Standard address

- **WHEN** the host is `nas.local`, the port is `445`, and the share is `public`
- **THEN** the URI is `smb://nas.local/public` and the UNC path is `\\nas.local\public`

#### Scenario: Custom port

- **WHEN** the configured SMB port is not `445`
- **THEN** the URI includes that port and no UNC path is shown

#### Scenario: IPv6 host

- **WHEN** the host is an IPv6 literal
- **THEN** the URI brackets the literal and no UNC path is shown

#### Scenario: Share name needs encoding

- **WHEN** a share name contains a space or other reserved character
- **THEN** the URI percent-encodes the name

### Requirement: SMB host resolution

The displayed SMB host SHALL be the configured `SAMBA_SMB_HOST` when set, otherwise the hostname the browser used to reach the WebUI, otherwise the local system hostname, otherwise `localhost`.

#### Scenario: Configured host wins

- **WHEN** `SAMBA_SMB_HOST` is set
- **THEN** every displayed SMB address uses that host

#### Scenario: Browser host fallback

- **WHEN** `SAMBA_SMB_HOST` is empty and a request hostname is available
- **THEN** the displayed addresses use the request hostname

#### Scenario: Local fallback

- **WHEN** neither a configured host nor a request hostname is available
- **THEN** the displayed addresses use the local hostname or `localhost`

### Requirement: SMB port normalization

The displayed SMB port SHALL default to `445`. A missing, non-numeric, zero, negative, or out-of-range value SHALL fall back to `445` instead of producing a malformed address.

#### Scenario: Invalid port falls back

- **WHEN** the configured SMB port is missing, zero, or above `65535`
- **THEN** the displayed address uses port `445`

### Requirement: Docker profile configuration status

In the `docker` profile, the dashboard SHALL show configuration management status instead of daemon status: the managed include file name or path, its last modification time when available, and a note that the host applies configuration changes automatically. It SHALL render successfully when the include file does not exist yet.

#### Scenario: Configuration status is shown

- **WHEN** the dashboard renders in the `docker` profile with an existing include file
- **THEN** it shows the managed include file and its last modification time with a note that the host applies changes

#### Scenario: Missing include file

- **WHEN** the dashboard renders in the `docker` profile and the include file does not exist
- **THEN** the configuration status still renders without a daemon error or failed page
