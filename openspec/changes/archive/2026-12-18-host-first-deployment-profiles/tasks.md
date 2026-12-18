# Tasks

## 1. Deployment Profile Configuration

- [x] 1.1 Add `SAMBA_DEPLOYMENT_PROFILE` (`host` default, `docker`) to settings with validation that rejects other values at startup; verify with unit tests for default, `docker`, and invalid values.
- [x] 1.2 Add profile-aware application wiring so the `host` profile constructs the full daemon and user-management dependencies and the `docker` profile skips user-management dependency/binary checks; verify startup in both profiles with unit tests.
- [x] 1.3 Ensure profile capabilities are available to routes and page layouts, and keep the profile fixed for the process lifetime; verify by testing route/layout behavior under each profile.

## 2. Samba Backend Behavior

- [x] 2.1 Implement the `docker` config-writer save/delete path that shares parsing, planning, `testparm` validation, atomic replacement, and history snapshots with the host path but never reads a PID file or sends signals; verify with unit tests that no PID access or reload occurs and validation failures still leave files unchanged.
- [x] 2.2 Make status/reload behavior profile-aware so the `docker` profile does not report a stopped daemon and the `host` profile retains existing PID/status/SIGHUP behavior; verify existing host backend tests still pass and new Docker-profile tests pass.
- [x] 2.3 Return profile-appropriate save messages so Docker saves say the configuration will be applied by the host rather than claiming an immediate Samba reload; verify with unit tests.
- [x] 2.4 Keep `valid_users` and `write_list` in the share model/parser/form for both profiles, remove host account suggestions in the `docker` profile, and change only the Docker helper text to explain host-managed accounts; verify with unit tests for preserved principals and profile-specific options/helper text.

## 3. Profile-Aware UI

- [x] 3.1 Filter the Users navigation entry and do not register the `/users` route in the `docker` profile while keeping all pages in the `host` profile; verify direct `/users` access and navigation links in both profiles.
- [x] 3.2 Hide the header reload button in the `docker` profile and replace the daemon badge/status with a truthful configuration-writer state; verify both profiles with UI/unit checks.
- [x] 3.3 Update the dashboard so the `docker` profile shows include file path/name and last modification time with a host-apply note instead of daemon status/PID/last reload, including a missing-file case; verify with tests for both profiles.
- [x] 3.4 Add/update UI tests covering profile gating and Docker dashboard/share-editor behavior, and remove assertions tied only to the old Docker host-admin UI; verify targeted UI/profile tests pass.

## 4. Production Docker Assets and Host Reload Contract

- [x] 4.1 Update the production image and Samba tool collection to keep `testparm` while removing `pdbedit`, `smbpasswd`, `useradd`, `groupadd`, and `passwd` tooling; verify by building the image and checking installed binaries.
- [x] 4.2 Set the production image/profile default to `docker`; verify the application starts in Docker with the reduced feature set.
- [x] 4.3 Simplify `docker-compose.yml` to remove `pid: "host"`, `security_opt`, `/var/run/samba`, and all identity mounts while retaining `/etc/samba` and storage mounts; verify the Compose file parses and the running container has no host PID/identity access.
- [x] 4.4 Add example host-side systemd `.path` and one-shot reload service files (or documented equivalents) for `smbcontrol smbd reload-config`, and document installation steps; verify with `systemd-analyze verify` if possible and confirm an atomic include-file replacement triggers reload in documentation/manual check.
- [x] 4.5 Update Docker deployment docs and `.env.example` to describe the reduced feature set, removed mounts/environment, host reload watcher, and migration steps; verify documented commands match the Compose/environment files.

## 5. Test Stack and Local Development

- [x] 5.1 Update `docker-compose.test.yml` and the test entrypoint so the interactive WebUI runs with `SAMBA_DEPLOYMENT_PROFILE=host` against the container's own `smbd`, identity database, and Samba tools; verify `docker compose -f docker-compose.test.yml up --build` exposes the full Host-profile UI and SMB port.
- [x] 5.2 Keep `Dockerfile.test` self-contained with real `smbd`, `smbclient`, `testparm`, `smbpasswd`, `pdbedit`, and user/group tools so integration tests cover the primary Host profile.
- [x] 5.3 Audit and remove test coverage and fixtures that only supported the old Docker host-admin arrangement (shared PID/AppArmor/identity-mount assumptions or obsolete reload guidance); verify no removed feature is still referenced by tests.
- [x] 5.4 Keep/retarget integration tests for share reload and user/group management to the Host profile and ensure the real-`smbd` suite passes inside the test container.

## 6. Installer, Naming, and Primary-Path Documentation

- [x] 6.1 Update installer-generated environment configuration to write and preserve `SAMBA_DEPLOYMENT_PROFILE=host`; verify shell tests cover fresh install and re-run preservation.
- [x] 6.2 Rename user-facing "bare-metal install" wording to "Host install" and present it as the primary, fully featured installation path; verify README and comments in `.env.example` use the new name consistently.
- [x] 6.3 Document Docker as the reduced configuration-writer deployment limited to shares, storage, and history, including how to manage Samba users/groups on the host; verify README has no remaining guidance for Docker identity mounts, shared PID, AppArmor disabling, or in-container user management.
- [x] 6.4 Run the installer shell tests and markdown/docs consistency checks for the updated configuration and naming; verify `uv run pytest tests/shell -v` passes.

## 7. Integration Verification

- [x] 7.1 Run the full unit test suite (`uv run pytest -v`) and confirm profile, UI, backend, installer, and parser tests pass with no obsolete coverage failures.
- [x] 7.2 Build and run the isolated test image (`docker build -f Dockerfile.test -t samba-nice-test .` and `docker run --rm samba-nice-test`) to verify the primary Host-profile integration suite passes.
- [x] 7.3 Build the production image and run a smoke check that `/login` is served, `/users` is unavailable, no user-management binaries are present, and no reload/PID access occurs.
- [x] 7.4 Run `openspec validate host-first-deployment-profiles` after implementation and resolve any spec/artifact issues.
