# Design

## Context

See `proposal.md` for motivation. The current implementation branches on
`DeploymentProfile` in `src/config.py`, `src/main.py`,
`src/samba/linux_backend.py`, `src/ui/layout.py`, `src/ui/dashboard_page.py`,
and `src/ui/shares/shares_dialogs.py`. The production Dockerfile intentionally
removed the `passwd` account-management binaries and only copied `testparm` from
Samba, while a separate test Dockerfile and `scripts/docker-entrypoint.sh`
already ran `smbd` and the full Host-profile WebUI in one container.

Constraints:

- The Host install remains supported and must keep the same full feature set.
- The container must own its Samba daemon, Unix accounts, Samba passwords,
  configuration, and server identity; only data and state folders are mounted
  from the host.
- `/etc` state is separate from `/etc/samba` in the deployment layout.
- The container runs with host networking and standard SMB ports.
- Files created through Samba must be owned by root, so filesystem permissions
  no longer partition users.
- Configuration history remains scoped to the managed share include file;
  account and Samba identity backups are host-level operational backups.

## Goals / Non-Goals

**Goals:**

- One application feature set and one backend/UI code path for Host and Docker.
- A self-contained production container that needs no host Samba daemon, host
  Python, host account tooling, or host reload watcher.
- Automatic first-start initialization of container system and account state.
- Persistent share configuration, history, Linux accounts, Samba passwords, and
  server identity across container recreation.
- Every managed share written with `force user = root` in both installations.
- Clear startup failure when required Samba or account tools are missing.

**Non-Goals:**

- Automatic migration from the removed config-writer Docker deployment.
- Expanding History/Undo to back up `/etc` accounts or `/var/lib/samba`
  databases.
- Active Directory, domain joins, LDAP, or host Linux account management.
- Supporting host Samba and the container Samba server simultaneously on the
  same host ports.
- Custom minimal extraction of Samba binaries to reduce image size.

## Decisions

### Single runtime without deployment profiles

Remove `src/core/deployment.py`, `DeploymentProfile`,
`ProfileCapabilities`, and `SAMBA_DEPLOYMENT_PROFILE`. `Settings` no longer
defines the field, so a legacy environment entry is ignored by the existing
unknown-key rule. Route registration, `LinuxHostSambaBackend`, the Users route,
dashboard, header, and share editor always use the full behavior. The share
editor always resolves Samba users and groups from `LinuxSambaUserBackend`.

Alternative considered: keep profiles as internal modes without exposing them.
Rejected because the only remaining difference between Host and container is
process packaging, not application behavior; keeping dead branches would leave
the old configuration-writer path and its tests in place.

### Startup preflight requires the complete toolset

`ensure_supported_runtime()` validates Linux plus the required commands:
`smbd`, `testparm`, `smbpasswd`, `pdbedit`, `useradd`, `groupadd`, `usermod`,
`gpasswd`, `userdel`, and `groupdel`. Missing tools produce one startup error
naming what is missing. `create_user_backend` always constructs
`LinuxSambaUserBackend` and no longer logs a degraded-mode warning.

Alternative considered: keep lazy failures when a user opens the Users page.
Rejected because every supported installation now requires account management;
failing at startup is easier to diagnose.

### Production image runs Samba and the WebUI under a supervisor

Install Debian packages `samba`, `samba-common-bin`, and `passwd` (and keep the
`passwd` tools instead of deleting them), plus `supervisor`. Keep the Python
virtual environment from the builder stage. Run `smbd` and the WebUI as two
supervised programs, configured in the image under `/etc/supervisor`, with logs
sent to container stdout/stderr. The entrypoint finishes state initialization
and then execs `supervisord` in the foreground. `smbd` runs with foreground mode
and process-group options suitable for supervision while still writing the PID
file used by `SAMBA_PID_FILE`; implementation must verify status and SIGHUP
against the supervised process.

Alternatives considered:

- **s6-overlay**: robust, but adds a third-party service-manager bundle and more
  configuration than this two-process container needs.
- **Shell script with `smbd -D` and a wait loop**: small, but weak restart and
  signal handling, harder log routing, and more custom process-management code.
- **Keeping `smbd` outside the container**: rejected by the proposal.

One multi-stage `Dockerfile` provides the default `runtime` target for
production and a `test` target that adds dev dependencies, tests, `smbclient`,
and `procps`. The production target stays lean; both targets share the Samba
base, supervisor configuration (`packaging/supervisor.conf`), and container
initialization.

### Container bootstrap and first-start state seeding

At image build time, snapshot the final image `/etc` into `/opt/etc-default`
after packages, supervisor configuration, and other image-owned files are in
place. At container start, run a shared initialization script before
supervision:

1. If `/etc/passwd` is absent, copy the snapshot into `/etc` with permissions
   and symlinks preserved. Exclude `samba` (separately mounted at `/etc/samba`)
   and the Docker-managed `hosts`, `hostname`, and `resolv.conf`. A marker or
   completed-passwd check prevents re-seeding; partially populated state is
   repaired without overwriting existing accounts where possible.
2. Ensure `/etc/samba` and the managed include file exist.
3. If `/etc/samba/smb.conf` is absent, create a minimal standalone
   configuration whose last `[global]` directive includes
   `SAMBA_INCLUDE_CONF_PATH`. If present without the include, insert the include
   as the last `[global]` directive and preserve other content.
4. Ensure runtime directories (`/var/run/samba`, `/storage`, and configured
   state parents) exist, then exec the process supervisor.

The test target reuses the same initialization logic, with `PYTEST_ONLY=1`
shortcutting the entrypoint to run pytest directly. The test Compose stack
overrides the command to use the same supervisord path as production. No image
exports `SAMBA_DEPLOYMENT_PROFILE`.

Alternative considered: bind-mount individual `/etc/passwd`, `/etc/group`, and
`/etc/shadow` files. Rejected because Unix account tools replace these files via
temporary files and rename, which fails on single-file bind mounts; symlinks are
also rejected by shadow-utils on Debian bookworm.

### Persistence and mount contract

The deployment uses host bind mounts:

- `/etc/samba`: `smb.conf`, managed include file, and history backups.
- `/var/lib/samba`: Samba passdb, secrets, and server SID.
- `/etc`: container `/etc`, including `/etc/passwd`, `/etc/group`,
  `/etc/shadow`, and other image defaults.
- `/storage`: default allowed storage root.

`/etc/samba` is mounted independently over `/etc`. Docker orders parent mounts
before nested mounts, so the separate `/etc/samba` mount remains visible; the
host directory corresponding to `/etc/samba` inside the `/etc` bind source may
appear as an empty mountpoint and is not used. Runtime-only `/var/run/samba` is
not persisted. The container uses a stable hostname (`samba-nice-webui` in the
Compose example) because Samba keys its local server SID by hostname.

### Host networking and SMB port ownership

The documented Compose deployment uses `network_mode: host`; the image exposes
`8080`, `445`, and `139` for documentation/inspection. WebUI port and SMB ports
bind directly on the host. Documentation tells operators to stop a host `smbd`
before starting the container because the container cannot bind ports already
owned by the host daemon. The repository keeps a documentation Compose example
rather than hardcoding `/DATA/...` host paths into a production Compose file.

### Root-forced share serialization

Samba serialization writes `force user = root` for every managed share. The
serializer filters any case-insensitive `force user` key from
`extra_options` and emits the managed value once; other additional options are
preserved. Because every save/delete rewrites the full include file from the
parsed shares, existing shares are normalized on the next write even if the
share editor has no field for `force user`. The parser still round-trips other
unknown options. UI copy and README/AGENTS notes explain that Samba file
operations run as root and Samba access lists remain the authorization boundary.

Alternative considered: expose a per-share `force user` field. Rejected by the
decision to apply root everywhere for consistency between Host and container.

### Account and Samba state behavior

Samba users still need matching no-login Unix accounts for UID/SID mapping even
when shares force root ownership. Inside the container those accounts live in
the persisted `/etc`; Samba passwords and SID live in persisted `/var/lib/samba`.
No host identity files or host accounts are mounted. Because root inside the
container maps to host root in a normal rootful Docker setup, files created
through Samba are owned by root on the host; documentation warns that
rootless/userns-remapped deployments change UID mapping.

History/Undo stays unchanged and backs up only the managed include file.
Documentation requires operators to back up `/etc/samba`, `/etc`, and
`/var/lib/samba` together to preserve shares, accounts, passwords, and server
identity.

### Installer and documentation changes

Remove `SAMBA_DEPLOYMENT_PROFILE=host` from the installer's generated environment
template and tests. Existing Host install environment files may still contain
that key; it is ignored. Update README, AGENTS architecture notes, and installer
documentation so Host install and the all-in-one Docker container are both
full-feature paths. Remove the host reload watcher systemd units from
`packaging/` and their README instructions. No migration guide or automatic
migration is provided for the old Docker config-writer mode.

### Tests

- Replace profile-specific unit tests with tests asserting the single feature
  path, full tool preflight, and absent profile setting.
- Update parser/serializer and workflow tests for forced `force user = root`,
  including conflict replacement and preservation of other extra options.
- Update installer shell tests for the environment template with no profile
  setting.
- Update the container test stack to remove profile usage and verify first-start
  `/etc` seeding, Samba bootstrap, supervised `smbd` + WebUI, real SMB access,
  user/group management, SIGHUP reload, forced root ownership, and persistence
  across container recreation.
- Add container/image verification for required tools, first-start empty mounts,
  nested `/etc` + `/etc/samba` mounts, host networking ports, and graceful stop.

## Risks / Trade-offs

- **Persistent `/etc` can become stale after image upgrades** → Seed only on
  first start, preserve account state, document that system defaults in `/etc`
  are persistent and image upgrades may require manual merging; keep image
  upgrades deliberate.
- **Host `smbd` and container `smbd` compete for ports 445/139** → Document
  stopping host Samba first; container logs show bind failure and supervisor
  surfaces process failure.
- **`force user = root` bypasses host filesystem permission isolation** →
  Restrict mounts to documented state and storage paths, keep Samba
  `valid users`/`write list` authorization, and document overlapping share
  risks.
- **Samba-created files are root-owned on the host** → Document host access via
  root/sudo or adjusted ownership outside Samba; accepted for simplified home-lab
  permissions.
- **Account databases and server SID are not in History/Undo** → Document
  backup of `/etc/samba`, `/etc`, and `/var/lib/samba`; losing `state` loses
  Samba passwords and server identity.
- **Container runs with extra privileges required for Samba/account tools** →
  Run as root with default capabilities; no privileged mode, Docker socket,
  host PID namespace, or disabled confinement; mounts remain limited.
- **Supervising an exiting Samba daemon in the foreground may omit its PID
  file depending on flags** → Verify `smbd` foreground startup writes
  `SAMBA_PID_FILE`; adjust flags or configure the PID location and cover status
  and reload in container tests.
- **Image grows by roughly 90–110 MB** → Accept full Debian Samba packages for
  correctness and maintainability; do not hand-extract Samba modules initially.
- **Old config-writer Docker deployment breaks** → Declared breaking change; no
  automatic migration or migration guide; remove obsolete units and docs so the
  supported deployment is unambiguous.

## Migration Plan

No automatic migration or user migration guide is required. Update repository
packaging, tests, and documentation in one change. Rollback is by deploying the
previous release/image or returning to the Host install. Operators starting the
new container with empty bind mounts get initialized state automatically; using
existing host Samba configuration or account data starts from a clean container
unless the operator deliberately prepares the bind folders.
