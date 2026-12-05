# Proposal

## Why

The repository already ships a working WebUI, Docker image, and bare-metal installer, but most of that behavior is only described in code, tests, and README prose. Five capabilities have no OpenSpec spec at all, and the `linux-installer` spec has drifted from `scripts/setup.sh` and `packaging/samba-nice-webui.service`. Without a written contract, future changes can silently alter authentication, storage boundaries, runtime configuration, or deployment requirements.

This change is documentation-only. It records the behavior that exists today so later changes can be reviewed against a stable baseline; it does not change application code or runtime behavior.

## What Changes

- Add a new `storage-explorer` capability spec covering allowed storage roots, path safety, browsing, folder creation, rename, and delete protection.
- Add a new `webui-authentication` capability spec covering environment-based single-admin credentials, constant-time comparison, session state, login/logout, and the authentication guard.
- Add a new `webui-dashboard` capability spec covering daemon status, share summary, storage-root summary, last reload, the active-share table, and client-facing SMB address formatting.
- Add a new `runtime-configuration` capability spec covering the environment-variable contract, `.env` loading, storage-root parsing, Linux-only preflight, and SMB display settings.
- Add a new `docker-deployment` capability spec covering the production image contents, host requirements, PID namespace, mounts, port exposure, security-module guidance, and the isolated test stack.
- Modify the existing `linux-installer` capability spec so it matches the current installer: credential and root updates on re-run, rollback after a failed health check, systemd hardening and identity write paths, `--help`, `SAMBA_NICE_ADMIN_PASSWORD`, version rollback, and credential reporting only on first install or reinstall.
- Record the `/etc/gshadow` unit-file gap as an open question in `design.md` rather than as a spec requirement.

## Capabilities

### New Capabilities

- `storage-explorer`: Allowed storage roots, canonical path validation, per-root browsers, list and icon views, folder creation, rename, and delete protections.
- `webui-authentication`: Single-admin login backed by environment credentials, constant-time verification, session state, logout, and the page authentication guard.
- `webui-dashboard`: Daemon status, share and storage summaries, last reload time, active-share table, and client-facing SMB URI/UNC address formatting.
- `runtime-configuration`: Environment-variable contract, `.env` loading, storage-root list parsing, Linux and `testparm` preflight, server binding, session secret, and SMB display settings.
- `docker-deployment`: Production container contents and host requirements, PID namespace and mount contract, port exposure, AppArmor/SELinux guidance, and the isolated test stack.

### Modified Capabilities

- `linux-installer`: Re-run updates may change admin credentials as well as storage roots; a failed service health check rolls back to the previous installation; the systemd unit hardening and `ReadWritePaths` identity paths are documented; `--help`, `SAMBA_NICE_ADMIN_PASSWORD`, version rollback, and first-install-only credential reporting are documented.

## Impact

- **Documentation only:** new and modified files under `openspec/changes/document-webui-deployment/`.
- **No runtime impact:** no application code, tests, README, Dockerfiles, shell scripts, packaging files, or `openspec/specs/` are edited by this change.
- **Future work:** establishes the review baseline for storage, authentication, dashboard, configuration, Docker, and installer changes.
