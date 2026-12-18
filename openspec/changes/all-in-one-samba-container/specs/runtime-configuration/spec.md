# Spec Delta

## MODIFIED Requirements

### Requirement: Samba path settings

The WebUI SHALL manage only `SAMBA_INCLUDE_CONF_PATH` (default
`/etc/samba/smb.webui.conf`). It SHALL store history in `SAMBA_BACKUP_DIR`
(default `/etc/samba/.backups`) and read the daemon PID from `SAMBA_PID_FILE`
(default `/var/run/samba/smbd.pid`). The WebUI SHALL NOT read or write the
primary `smb.conf`; container startup and the Host installer may bootstrap its
include directive.

#### Scenario: Dedicated include file

- **WHEN** a share is saved or deleted
- **THEN** the WebUI writes only the configured include file and backup directory

#### Scenario: Custom include path

- **WHEN** `SAMBA_INCLUDE_CONF_PATH` points to another file
- **THEN** shares are read from and written to that file

#### Scenario: Primary file remains outside WebUI management

- **WHEN** the WebUI starts or changes shares
- **THEN** it does not read or edit `smb.conf`

### Requirement: Linux runtime preflight

The application SHALL refuse to start unless it is running on Linux and the
required Samba and account-management tools are available: `smbd`, `testparm`,
`smbpasswd`, `pdbedit`, `useradd`, `groupadd`, `usermod`, `gpasswd`, `userdel`,
and `groupdel`. The failure message SHALL name the unmet requirement and direct
the operator to the supported Docker image or Host install packages.

#### Scenario: Non-Linux host

- **WHEN** the application starts on a non-Linux host
- **THEN** it exits with an error that the WebUI requires a Linux host and suggests the supported installations

#### Scenario: Missing testparm

- **WHEN** the application starts on Linux without `testparm`
- **THEN** it exits with an error that `testparm` is required

#### Scenario: Missing account-management tool

- **WHEN** the application starts on Linux without one of the required Samba or account-management commands
- **THEN** it exits with an error naming the missing requirement

#### Scenario: Supported host

- **WHEN** the application starts on Linux with all required tools available
- **THEN** preflight passes and the WebUI starts

## REMOVED Requirements

### Requirement: Deployment profile setting

**Reason**: Deployment profiles no longer exist; every supported installation
provides the same full feature set.

**Migration**: Remove `SAMBA_DEPLOYMENT_PROFILE` from environment files if
present. Existing entries are ignored as unknown keys.
