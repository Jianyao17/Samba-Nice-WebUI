# Proposal

## Why

The current Docker deployment tries to manage host Samba users, groups, and daemon
signals from inside a container. To do that it needs host PID sharing, disabled
AppArmor/SELinux confinement, writable host identity files, and access to the
host run directory. Those requirements remove most of the isolation Docker was
supposed to provide, while still creating fragile behavior and extra maintenance.

The project should instead make the **Host install** (installed on the Linux
host under `/opt/samba-nice-webui`) the primary and fully featured path. Docker
should become a simpler, honest configuration writer for administrators who
prefer a container, with a clear reduced feature set and no access to host
identity data or host process control.

## What Changes

This change modifies code and documentation.

- Rename the primary installation path in user-facing docs from "bare-metal" to
  **Host install** and make it the recommended installation.
- Add an explicit deployment profile setting, `SAMBA_DEPLOYMENT_PROFILE`, with
  two values:
  - `host` (default): full feature set, including user/group management, live
    Samba daemon status, and manual SIGHUP reload.
  - `docker`: share management, storage explorer, and configuration history
    only. User/group management is not available, and daemon status/reload
    controls are not shown.
- In the Docker profile, keep **Valid Users** and **Write List** in the share
  editor as free-text chip inputs. Only the helper text changes to explain that
  Samba accounts are managed on the host with standard Linux/Samba tools.
- Make the Docker profile a configuration writer:
  - It validates and atomically writes the managed include file and records
    history.
  - It does not read a PID file, send `SIGHUP`, or report a false "smbd stopped"
    status.
  - The host owns reloading. Document a host-side systemd `.path` unit that
    watches the managed include file and runs a one-shot Samba reload.
- Simplify the production Docker image and Compose file:
  - Remove `pid: "host"`.
  - Remove `label=disable` and `apparmor=unconfined`.
  - Remove `/var/run/samba` and all identity database mounts (`/var/lib/samba/private`,
    `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow`).
  - Keep only the mounts needed for `/etc/samba`, backups under `/etc/samba/.backups`,
    and configured storage roots.
  - Remove user-management tooling from the production image; keep `testparm`
    for share validation.
- Update the Docker test stack and local development flow to exercise the
  primary **Host profile** inside its self-contained container (real `smbd`,
  local identities, full feature set). Remove tests and documentation that
  existed only for the old Docker user-management/reload arrangement.
- Add profile-aware dashboard and share-editor behavior:
  - Host profile keeps daemon status, PID, last reload, and reload action.
  - Docker profile shows configuration status (include file and last write
    time, with a note that the host applies changes) and has no reload action.

## Capabilities

### New Capabilities

- `deployment-profiles`: Defines the `host` and `docker` deployment profiles,
  how the profile is selected, which features each profile exposes, and how
  routes and UI controls are gated by profile.

### Modified Capabilities

- `runtime-configuration`: Adds `SAMBA_DEPLOYMENT_PROFILE` to the environment
  contract, including its default and startup validation.
- `docker-deployment`: Reworks Docker as a limited configuration-writer
  deployment; removes identity mounts, shared PID, confined-security
  exemptions, and daemon reload responsibility; adds the host-side reload
  contract and updates image contents and test stack behavior.
- `samba-daemon-control`: Scopes PID-based status and SIGHUP reload to the host
  profile; Docker profile performs no daemon inspection or signalling.
- `webui-dashboard`: Makes daemon status/last-reload cards and reload action
  profile-aware, and defines Docker profile configuration status instead of a
  false stopped daemon.
- `samba-share-management`: Keeps Valid Users and Write List available in both
  profiles and defines profile-specific helper guidance and apply behavior.
- `samba-user-management`: Restricts user management to the host profile.
- `samba-group-management`: Restricts group management to the host profile.
- `linux-installer`: Establishes the Host install as the primary installation,
  explicitly selects the `host` profile, and updates its documentation and
  generated configuration contract.

## Impact

- Configuration and startup: `src/config.py`, `src/main.py`, backend/profile
  wiring.
- Samba backends: split or parameterize behavior for full host control versus
  config-writer mode; keep share validation and backup/history shared.
- UI: navigation, `/users` route gating, top bar reload control, dashboard
  status card, share editor helper text.
- Docker assets: `Dockerfile`, `scripts/collect-samba-tools.sh`,
  `docker-compose.yml`, `docker-compose.test.yml`, test entrypoint.
- Documentation and packaging: `README.md`, `.env.example`, installer env
  generation, systemd reload unit example/instructions.
- Tests: profile gating tests, Docker config-writer tests, updated integration
  coverage focused on the host profile; remove obsolete Docker host-admin
  assumptions.
