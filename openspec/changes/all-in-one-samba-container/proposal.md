# Proposal

## Why

The current Docker deployment only writes the managed include file and depends on a
host `smbd` plus a separate systemd reload watcher. That breaks container
isolation, hides reload failures from the WebUI, and forces user and group
management to be unavailable in Docker. Making the container self-contained
removes the external daemon dependency while keeping the same full feature set
as the Host install.

## What Changes

This change modifies code, container packaging, tests, and documentation.

- Remove deployment profiles and all profile-based feature gating. Every
  supported installation provides shares, storage, configuration history, Samba
  user and group management, daemon status, and manual Samba reload.
- **BREAKING** Remove the `SAMBA_DEPLOYMENT_PROFILE` setting and the reduced
  `docker` config-writer behaviour. Existing environment entries are ignored as
  unknown keys.
- **BREAKING** Turn the production Docker image into a self-contained Samba
  appliance containing the WebUI, `smbd`, Samba administration tools, and Unix
  account-management tools. The container starts and supervises both `smbd` and
  the WebUI, and no longer depends on a host Samba daemon or host-side reload
  watcher.
- **BREAKING** Define the container storage layout around bind mounts:
  `/etc/samba` for Samba configuration and share history, `/var/lib/samba` for
  Samba password and server identity state, `/etc` for container account and
  system configuration, and `/storage` for shared data. First start initializes
  `/etc` and the Samba configuration from image defaults without external setup;
  later starts preserve existing state and accounts.
- Use host networking for the container so the WebUI listens on its configured
  port and Samba serves SMB on ports `445` and `139`.
- Make every managed share serialize `force user = root`, applying equally to
  Host and Docker installations and to existing shares when the include file is
  rewritten. Share access control remains enforced by Samba account and share
  rules.
- Keep configuration history and undo scoped to the managed include file.
  Documentation must tell operators to back up `/etc/samba`, `/etc`, and
  `/var/lib/samba` to preserve shares, accounts, passwords, and server identity.
- Keep the Host install as a supported full-feature installation path. The
  installer stops writing the obsolete profile setting.
- Require the complete Samba server and account-management toolset at startup
  instead of silently starting with user management unavailable.
- **BREAKING** Remove the previous Docker config-writer mode and its systemd
  reload-watcher units without an automatic migration path.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `deployment-profiles`: remove the two-profile feature split and require one
  full feature set for all supported installations.
- `docker-deployment`: replace the configuration-writer container contract with
  an all-in-one Samba container, including image contents, mount layout,
  first-start initialization, host networking, persistence, and test stack.
- `runtime-configuration`: remove the deployment-profile setting and require the
  complete Samba/account toolset during startup preflight.
- `samba-share-management`: force root file ownership on every managed share,
  require immediate apply/reload, and remove Docker profile-specific editor and
  reload behaviour.
- `samba-daemon-control`: always inspect the Samba PID file and signal SIGHUP;
  remove the Docker no-daemon mode.
- `samba-user-management`: make Samba user management available in every
  deployment and remove the host-profile-only restriction.
- `samba-group-management`: make Samba group management available in every
  deployment and remove the host-profile-only restriction.
- `webui-dashboard`: always display daemon status, PID, and last reload time;
  remove the Docker configuration-status dashboard and profile conditions.
- `linux-installer`: stop writing `SAMBA_DEPLOYMENT_PROFILE`, keep the Host
  install fully featured, and describe Host and Docker as supported installation
  paths rather than a full profile plus a reduced Docker profile.

## Impact

- Application code: deployment-profile module, settings, route registration,
  backend capability branches, dashboard/header/share-editor profile branches,
  share parsing/serialization, and startup preflight.
- Container packaging: production Dockerfile, container initialization and
  supervision, test image, and test Compose stack; remove the host reload
  watcher units.
- Installer and documentation: generated environment file, installer tests,
  README Docker and Host install sections, security notes, backup guidance, and
  project architecture notes.
- Operator-visible breaking changes: old Docker config-writer deployments are no
  longer supported, host `smbd` and the container cannot both bind SMB ports on
  the same host, and files created through Samba are owned by root on the host.
