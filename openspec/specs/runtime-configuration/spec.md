# runtime-configuration Specification

## Purpose

Define the environment-variable contract and startup preflight that configure the WebUI on a supported Linux host.

## Requirements

### Requirement: Configuration sources

The WebUI SHALL read settings from process environment variables and from a `.env` file in the working directory. A process environment variable SHALL take precedence over the same key in `.env`, and unknown keys SHALL be ignored. Missing keys SHALL use the documented defaults.

#### Scenario: Environment overrides file

- **WHEN** `.env` sets `WEBUI_PORT=8080` and the process environment sets `WEBUI_PORT=9090`
- **THEN** the WebUI listens on port `9090`

#### Scenario: Unknown key is ignored

- **WHEN** the environment contains a key the application does not define
- **THEN** startup succeeds and the unknown key has no effect

#### Scenario: Defaults apply

- **WHEN** a setting is absent from both sources
- **THEN** the documented default is used

### Requirement: WebUI server settings

The WebUI SHALL bind to `WEBUI_HOST` (default `0.0.0.0`) on `WEBUI_PORT` (default `8080`). `WEBUI_AUTO_RELOAD` (default `false`) SHALL enable automatic reload on source changes and SHALL be treated as a development-only setting.

#### Scenario: Default binding

- **WHEN** no host or port is configured
- **THEN** the WebUI listens on all interfaces on port `8080`

#### Scenario: Custom binding

- **WHEN** `WEBUI_HOST=127.0.0.1` and `WEBUI_PORT=9000` are configured
- **THEN** the WebUI listens only on loopback port `9000`

#### Scenario: Auto-reload enabled

- **WHEN** `WEBUI_AUTO_RELOAD=true`
- **THEN** the server reloads when application source files change

### Requirement: Administrator credential settings

The WebUI SHALL read the single administrator username from `WEBUI_ADMIN_USER` (default `admin`) and password from `WEBUI_ADMIN_PASSWORD` (default `adminpassword`). These values SHALL be the only credentials accepted at login.

#### Scenario: Default credentials

- **WHEN** neither credential variable is configured
- **THEN** the administrator account uses `admin` and `adminpassword`

#### Scenario: Custom credentials

- **WHEN** both credential variables are configured
- **THEN** only those values authenticate successfully

### Requirement: Session secret

The WebUI SHALL sign user sessions with `WEBUI_SECRET_KEY`. The documented default is not suitable for production, and deployments that accept remote clients SHALL set a long random value.

#### Scenario: Configured secret signs sessions

- **WHEN** the service starts with a configured `WEBUI_SECRET_KEY`
- **THEN** user sessions are signed with that value and remain valid across restarts that reuse it

#### Scenario: Insecure default is detectable

- **WHEN** the service starts without changing the default secret
- **THEN** the configured value is visibly the documented insecure default rather than a hidden fallback

### Requirement: Storage root parsing

`ALLOWED_STORAGE_ROOTS` SHALL accept either a comma-separated string or a JSON array of strings. Entries SHALL be trimmed and blank entries dropped, and the result SHALL be treated as an ordered list of allowed roots. The default SHALL be `/storage`.

#### Scenario: Comma-separated value

- **WHEN** `ALLOWED_STORAGE_ROOTS=/mnt/data, /mnt/media` is configured
- **THEN** the WebUI uses `/mnt/data` and `/mnt/media` as two roots

#### Scenario: JSON array value

- **WHEN** `ALLOWED_STORAGE_ROOTS=["/mnt/data","/mnt/media"]` is configured
- **THEN** the WebUI uses the same two roots

#### Scenario: Default root

- **WHEN** `ALLOWED_STORAGE_ROOTS` is not configured
- **THEN** the WebUI uses `/storage`

### Requirement: Samba path settings

The WebUI SHALL manage only `SAMBA_INCLUDE_CONF_PATH` (default `/etc/samba/smb.webui.conf`). It SHALL store history in `SAMBA_BACKUP_DIR` (default `/etc/samba/.backups`) and read the daemon PID from `SAMBA_PID_FILE` (default `/var/run/samba/smbd.pid`). The primary `smb.conf` SHALL NOT be read or written.

#### Scenario: Dedicated include file

- **WHEN** a share is saved or deleted
- **THEN** only the configured include file and backup directory are written

#### Scenario: Custom include path

- **WHEN** `SAMBA_INCLUDE_CONF_PATH` points to another file
- **THEN** shares are read from and written to that file

### Requirement: SMB display settings

`SAMBA_SMB_HOST` SHALL select the host shown in client-facing SMB addresses; an empty value SHALL fall back to the request hostname, then the local hostname, then `localhost`. `SAMBA_SMB_PORT` SHALL default to `445` and SHALL accept only values from `1` to `65535`.

#### Scenario: Explicit display host

- **WHEN** `SAMBA_SMB_HOST=nas.local` is configured
- **THEN** displayed SMB addresses use `nas.local`

#### Scenario: Empty display host

- **WHEN** `SAMBA_SMB_HOST` is empty
- **THEN** the WebUI uses the hostname the browser used to reach it

#### Scenario: Custom display port

- **WHEN** `SAMBA_SMB_PORT=1445` is configured
- **THEN** displayed SMB URIs include port `1445`

### Requirement: Linux runtime preflight

The application SHALL refuse to start unless it is running on Linux and the `testparm` binary is available. The failure message SHALL name the unmet requirement and direct the operator to the supported Docker image or the Samba common tools package.

#### Scenario: Non-Linux host

- **WHEN** the application starts on a non-Linux host
- **THEN** it exits with an error that the WebUI requires a Linux host and suggests Docker

#### Scenario: Missing testparm

- **WHEN** the application starts on Linux without `testparm`
- **THEN** it exits with an error that `testparm` is required

#### Scenario: Supported host

- **WHEN** the application starts on Linux with `testparm` available
- **THEN** preflight passes and the WebUI starts

### Requirement: Startup consistency

Configuration SHALL be parsed once at startup, and an invalid value for a required setting SHALL stop startup rather than silently using a different value. Changes to the environment file SHALL require a service restart.

#### Scenario: Invalid required value

- **WHEN** a required setting cannot be parsed into its documented type
- **THEN** startup fails with a configuration error

#### Scenario: Restart applies changes

- **WHEN** the operator edits the environment file and restarts the service
- **THEN** the new values are used by the restarted process

### Requirement: Deployment profile setting

The WebUI SHALL read `SAMBA_DEPLOYMENT_PROFILE` from the environment or `.env`
file. Accepted values SHALL be `host` and `docker`, with `host` as the default
when the setting is absent. A value outside those two options SHALL stop startup
with a configuration error naming the invalid value.

#### Scenario: Default profile

- **WHEN** `SAMBA_DEPLOYMENT_PROFILE` is not configured
- **THEN** the WebUI starts with the `host` profile

#### Scenario: Docker profile selected

- **WHEN** `SAMBA_DEPLOYMENT_PROFILE=docker` is configured
- **THEN** the WebUI starts with the `docker` profile and its reduced feature set

#### Scenario: Invalid profile rejected

- **WHEN** `SAMBA_DEPLOYMENT_PROFILE` contains a value other than `host` or `docker`
- **THEN** startup fails with a configuration error that names the invalid value
