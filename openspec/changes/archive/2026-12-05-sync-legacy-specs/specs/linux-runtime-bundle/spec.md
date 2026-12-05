# Spec Delta

## MODIFIED Requirements

### Requirement: Self-contained Linux release bundle

The release process SHALL publish a Linux x86_64 archive containing a portable Python 3.12 runtime, all application dependencies, and the application itself. The archive SHALL run on a host without a system Python, pip, uv, or compiler.

#### Scenario: Install on a host without Python

- **WHEN** an administrator installs the release bundle on a supported x86_64 host that has no Python interpreter installed
- **THEN** the application starts and serves the login page without installing Python or build tools

#### Scenario: Unsupported architecture

- **WHEN** the installer runs on a non-x86_64 host
- **THEN** it exits with an architecture error before downloading the bundle or changing the system

### Requirement: Read-only runtime

The bundle SHALL start from a read-only installation directory. Bytecode caching SHALL be disabled so the application creates no `__pycache__` or cache files there. Successful runtime writes SHALL be limited to the managed Samba directory, configured storage roots, and the host identity databases used for user and group management.

#### Scenario: Protect application files

- **WHEN** the service runs from `/opt/samba-nice-webui` with the installation directory read-only
- **THEN** the application starts, serves the login page, and creates no new `__pycache__` or cache files in that directory

### Requirement: Supported host compatibility

The bundle SHALL run on Debian 12 or 13 and Ubuntu 22.04 or 24.04 on x86_64. The bundle SHALL NOT require newer glibc symbols than those releases provide.

#### Scenario: Run on the oldest supported Ubuntu release

- **WHEN** the bundle is installed on a clean Ubuntu 22.04 x86_64 host
- **THEN** the service starts and reports a running WebUI without a missing shared-library error
