# Spec Delta

## MODIFIED Requirements

### Requirement: Generated configuration

On first install, the installer SHALL create `/etc/samba-nice-webui/webui.env` with mode `0600`, containing the chosen admin username and password, a generated session secret, `/etc/samba/smb.webui.conf`, `/etc/samba/.backups`, `/run/samba/smbd.pid`, the chosen allowed storage roots with `/mnt` as the default, and `SAMBA_DEPLOYMENT_PROFILE=host`. It SHALL NOT overwrite an existing environment file, except that `--admin-user`, `--admin-password`, and `--allowed-roots` SHALL each replace only their corresponding key after backing up the file; values without a supplied flag SHALL be preserved. It SHALL print the access URL and effective credentials on first install or reinstall, and SHALL report that credentials are unchanged on an in-place update.

#### Scenario: First install creates configuration

- **WHEN** no environment file exists
- **THEN** the installer writes a new mode `0600` environment file with the chosen credentials, the documented paths, and `SAMBA_DEPLOYMENT_PROFILE=host`

#### Scenario: Re-run preserves configuration

- **WHEN** the installer runs as an in-place update without credential or storage-root flags and the environment file already exists
- **THEN** the existing password, username, session secret, profile, and path values remain unchanged and no first-run question is asked

#### Scenario: Storage roots are changed through the installer

- **WHEN** the installer runs again with `--allowed-roots /mnt/data,/mnt/media`
- **THEN** it backs up the environment file, replaces the `ALLOWED_STORAGE_ROOTS` line with those roots, updates the storage-roots drop-in, restarts the service, and leaves every other setting unchanged

#### Scenario: Credentials are changed through the installer

- **WHEN** the installer runs again with `--admin-user` or `--admin-password`
- **THEN** it backs up the environment file and replaces only the supplied credential keys while preserving the session secret, profile, and paths

#### Scenario: Storage roots are created

- **WHEN** a configured storage root does not exist yet
- **THEN** the installer creates it before starting the service, and does not modify an existing directory

#### Scenario: Credentials are reported

- **WHEN** installation or reinstall completes
- **THEN** the installer prints the WebUI URL, admin username, and admin password

#### Scenario: In-place update hides the password

- **WHEN** an in-place update completes without changing credentials
- **THEN** the installer reports that credentials are unchanged and does not print the password

## ADDED Requirements

### Requirement: Host install is the primary installation path

The Host install (the release bundle installed under `/opt/samba-nice-webui`) SHALL be presented as the primary installation path in project documentation and SHALL provide the complete feature set of the `host` profile. User-facing documentation SHALL use the "Host install" name instead of "bare-metal install". The Docker deployment SHALL be documented as a reduced configuration-writer option.

#### Scenario: Primary installation documented

- **WHEN** an administrator reads the installation documentation
- **THEN** the Host install is shown first as the recommended path with all features available, and Docker is described as limited to shares, storage, and history

#### Scenario: Host install enables all features

- **WHEN** the WebUI runs from the Host install
- **THEN** the `host` profile is active and user/group management, daemon status, and manual reload are available

#### Scenario: Existing Host installs keep working

- **WHEN** an existing installation's environment file has no `SAMBA_DEPLOYMENT_PROFILE` setting
- **THEN** the service starts with the default `host` profile and keeps all existing features
