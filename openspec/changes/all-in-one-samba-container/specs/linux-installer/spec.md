# Spec Delta

## MODIFIED Requirements

### Requirement: Generated configuration

On first install, the installer SHALL create `/etc/samba-nice-webui/webui.env`
with mode `0600`, containing the chosen admin username and password, a generated
session secret, `/etc/samba/smb.webui.conf`, `/etc/samba/.backups`,
`/run/samba/smbd.pid`, and the chosen allowed storage roots with `/mnt` as the
default. It SHALL NOT write a deployment profile setting. It SHALL NOT overwrite
an existing environment file, except that `--admin-user`, `--admin-password`,
and `--allowed-roots` SHALL each replace only their corresponding key after
backing up the file; values without a supplied flag SHALL be preserved. It SHALL
print the access URL and effective credentials on first install or reinstall,
and SHALL report that credentials are unchanged on an in-place update.

#### Scenario: First install creates configuration

- **WHEN** no environment file exists
- **THEN** the installer writes a new mode `0600` environment file with the chosen credentials, the documented paths, and no deployment profile setting

#### Scenario: Re-run preserves configuration

- **WHEN** the installer runs as an in-place update without credential or storage-root flags and the environment file already exists
- **THEN** the existing password, username, session secret, and path values remain unchanged and no first-run question is asked

#### Scenario: Storage roots are changed through the installer

- **WHEN** the installer runs again with `--allowed-roots /mnt/data,/mnt/media`
- **THEN** it backs up the environment file, replaces the `ALLOWED_STORAGE_ROOTS` line with those roots, updates the storage-roots drop-in, restarts the service, and leaves every other setting unchanged

#### Scenario: Credentials are changed through the installer

- **WHEN** the installer runs again with `--admin-user` or `--admin-password`
- **THEN** it backs up the environment file and replaces only the supplied credential keys while preserving the session secret and paths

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

### Requirement: Supported installation paths

The Host install and the all-in-one Docker deployment SHALL both be documented as
supported installations providing the complete feature set. User-facing
documentation SHALL use the "Host install" name instead of "bare-metal install"
and SHALL NOT describe Docker as reduced or configuration-writer-only.

#### Scenario: Host install is documented as full-featured

- **WHEN** an administrator reads the installation documentation
- **THEN** the Host install is presented as a supported installation with shares, storage, history, user and group management, daemon status, and manual reload

#### Scenario: Docker is documented as full-featured

- **WHEN** an administrator reads the Docker documentation
- **THEN** the all-in-one container is presented as a supported installation with the same complete feature set as the Host install

#### Scenario: Host install name is used

- **WHEN** user-facing documentation refers to the non-Docker installation
- **THEN** it uses the term "Host install" rather than "bare-metal install"

## REMOVED Requirements

### Requirement: Host install is the primary installation path

**Reason**: The all-in-one Docker container now provides the same complete
feature set as the Host install, so Docker is no longer a reduced option.

**Migration**: Update documentation to describe both supported full-feature
installation paths; existing Host installs continue to work without a profile
setting.
