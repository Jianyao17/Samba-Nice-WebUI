# Design

## Context

See `proposal.md` for motivation. Today both installations start the same
application code and construct the same Linux Samba/user backends. The Docker
Compose file compensates for that by sharing the host PID namespace, disabling
AppArmor/SELinux confinement, and mounting host identity files and the Samba run
directory. The isolated test stack also runs `smbd` and full user tooling in one
container, which makes it a good place to exercise the primary host path, but
not the reduced production Docker profile.

## Goals / Non-Goals

**Goals:**

- Make feature availability explicit through one deployment profile value, not
  through container detection or binary sniffing.
- Keep share parsing, validation, serialization, storage, and history shared
  between profiles.
- Remove host administration capabilities from the production Docker container.
- Give the Docker profile a truthful UI (no fake daemon status or reload).
- Make the host reload contract for Docker simple and observable.

**Non-Goals:**

- Do not build a host agent, sidecar, or HTTP callback service.
- Do not manage Samba users from files; user creation remains a host tooling
  task in the Docker profile.
- Do not change share file format, backup format, storage confinement, or the
  primary `smb.conf` include rule.
- Do not remove `smbd` or Samba tooling from the isolated test image.

## Decisions

### Explicit profile setting

Add `SAMBA_DEPLOYMENT_PROFILE` with values `host` (default) and `docker`.
Validate it in settings at import/startup so an invalid value stops startup with
a clear error. Docker assets set `docker` explicitly; the installer and test
stack set `host` explicitly.

Why not detect the container or check which binaries exist? The test stack is
also a container and needs the full host feature set, and missing optional
binaries must not silently change product behavior. An explicit value keeps
deployment contracts readable and testable.

### Profile-aware wiring in the application

Pass a profile/capability object into routes and page layouts. In the `host`
profile, construct the full daemon and user backends as today. In the `docker`
profile:

- Do not construct the Linux user backend and do not check for user-management
  binaries at startup.
- Use a config-writer Samba path that shares parsing, planning, `testparm`
  validation, atomic replacement, and backup snapshots with the host path, but
  skips `reload_service()` and never reads a PID file.
- Do not register the `/users` route; filter the Users navigation entry out.
- Hide the reload button and render configuration status instead of daemon
  status.

The share save result message should come from the backend/profile so the
Docker profile reports that the file was saved for host-side apply rather than
claiming Samba was reloaded.

### Host reload for the Docker profile

The host owns `smbd`. Document a systemd `.path` unit for
`SAMBA_INCLUDE_CONF_PATH` paired with a one-shot `.service` that runs
`smbcontrol smbd reload-config`. The path unit watches the file written by the
WebUI, including the atomic rename used by save/delete, and also catches direct
host edits. The WebUI container only needs write access to the mounted include
file.

Provide the example unit files in the repository/documented installation steps
for Docker users. The WebUI does not install or verify host systemd units.

### Docker image and Compose

Production image:

- Keep `testparm` (share validation) and its runtime libraries.
- Remove `pdbedit` extraction and the `samba-common-bin`/`passwd` installation.
- Default to `SAMBA_DEPLOYMENT_PROFILE=docker`.

Production Compose:

- Keep `/etc/samba` and storage root mounts.
- Remove `pid: "host"`, `security_opt`, `/var/run/samba`, all identity database
  mounts, and `SAMBA_PID_FILE` from the example environment.
- Keep backup history under `/etc/samba/.backups`.

Test stack:

- Keep the self-contained container with real `smbd`, `smbclient`,
  `pdbedit`, `smbpasswd`, `useradd`, and `groupadd`.
- Run the interactive WebUI with `SAMBA_DEPLOYMENT_PROFILE=host` so local
  development exercises the primary path.
- Retain integration tests for the host path, and remove assertions/guidance
  tied only to the removed Docker host-admin arrangement (for example container
  AppArmor/PID-namespace reload hints).

### Share access fields

Keep `valid_users` and `write_list` in the model, parser, serializer, and share
dialog for both profiles. In the Docker profile, `user_backend` is `None`, so
the chip inputs keep existing values and accept free-text `user` or `@group`
names. Change only the helper text to say that accounts are managed on the host.

### Naming and documentation

Use **Host install** in user-facing documentation in place of "bare-metal
install". Present it as the recommended, fully featured path, with Docker as
the reduced configuration-writer deployment. Update `.env.example`, README,
compose examples, and installation instructions accordingly.

## Risks / Trade-offs

- **Atomic rename may not trigger the host path unit** → Verify the watcher with
  the save/replace flow before documenting it; if the chosen setting misses the
  rename, use a path unit setting/watch pattern that handles atomic replacement
  and document how to test it with `systemctl status` and journal logs.
- **Docker changes are not applied without the host watcher** → Make the host
  contract prominent in Docker setup docs and show a configuration-status note
  in the Docker dashboard.
- **Breaking change for Docker users who relied on user management** → Document
  removal of identity mounts and tooling, and point to host commands or the Host
  install. Existing share files, backups, and storage remain compatible.
- **Removing tooling could remove a validation dependency** → Confirm `testparm`
  alone is sufficient in the production image and keep it covered by smoke
  tests.
- **Two code paths could drift** → Share the write/validate/snapshot pipeline
  and make only reload/status and user-management wiring profile-dependent.

## Migration Plan

- Host installs: upgrade normally. Existing environment files without
  `SAMBA_DEPLOYMENT_PROFILE` use the default `host` profile; new installs write
  the key explicitly.
- Docker deployments: replace the Compose file with the reduced version, remove
  host identity/PID mounts and confinement exemptions, and install the
  documented host reload watcher. Manage Samba accounts on the host if needed.
- Rollback: pin the previous image tag and restore the previous Compose file;
  share configuration, storage, and backups are unchanged.
