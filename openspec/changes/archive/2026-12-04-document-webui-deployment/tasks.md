# Tasks

## 1. Baseline audit

- [x] 1.1 Confirm the capability inventory and exact delta paths by running `openspec list --specs` and `openspec status --change document-webui-deployment --json`; every path in the proposal has a matching spec file
- [x] 1.2 Read `openspec/specs/linux-installer/spec.md` in full and confirm the delta preserves every existing requirement and scenario name; `openspec validate` reports no omitted-scenario error
- [x] 1.3 Confirm the change contains only documentation artifacts and no edits to application code, tests, README, Dockerfiles, shell scripts, packaging files, or `openspec/specs/`; `git status --short` shows only files under the change directory plus the separately authorized `openspec/config.yaml` update

## 2. Storage explorer audit

- [x] 2.1 Verify the allowed-roots requirements against `src/storage/dir_manager.py` and `tests/unit/test_storage.py`: blank entries ignored, paths resolved, duplicates collapsed, missing roots created, and an empty root list rejected
- [x] 2.2 Verify path confinement against `src/core/security.py` and `tests/unit/test_security.py`: traversal and outside-root paths raise, valid descendants pass, and symlink targets are resolved before the check
- [x] 2.3 Verify browsing and views against `src/ui/storage/storage_page.py` and `src/ui/storage/storage_components.py`: one browser per root, independent state, list and icon modes, parent navigation stopping at the root, and empty-state behavior
- [x] 2.4 Verify create, rename, and delete rules against `src/storage/dir_manager.py`, `src/ui/storage/storage_dialogs.py`, and `tests/unit/test_storage.py`: invalid names, collisions, root protection, shared-folder and ancestor protection, and recursive file protection
- [x] 2.5 Verify stale and not-found behavior against `list_directory`, `rename_directory`, and `delete_directory`; missing items fail without fallback to another root
- [x] 2.6 Verify shared-folder awareness against the share map built in `src/ui/storage/storage_page.py`; listed share paths are marked and unresolvable share paths are ignored

## 3. Authentication audit

- [x] 3.1 Verify the environment credential requirements against `src/config.py`, `src/core/security.py`, and `tests/unit/test_security.py`: configured values accepted, wrong username or password rejected, whitespace trimmed, and comparison constant-time
- [x] 3.2 Verify session and login behavior against `src/ui/auth_page.py` and `src/main.py`: `/login` is public, successful login sets the session flag and navigates to the dashboard, failure shows a generic message, and `storage_secret` comes from `WEBUI_SECRET_KEY`
- [x] 3.3 Verify the guard and logout against `src/ui/layout.py`: every management page redirects unauthenticated clients to `/login`, protected content is not rendered, and logout clears the flag

## 4. Dashboard and SMB address audit

- [x] 4.1 Verify daemon status requirements against `src/samba/linux_backend.py` and `src/ui/dashboard_page.py`: missing PID file, unreadable PID, dead process, and live process each produce the documented state
- [x] 4.2 Verify the share summary and table against `src/ui/dashboard_page.py`: count, empty state, name, path, access, guest, valid users, write list, and sorting
- [x] 4.3 Verify storage-root and last-reload summaries against `src/config.py` and `src/samba/linux_backend.py`; `last_reloaded_at` is set only after a successful `SIGHUP`
- [x] 4.4 Verify SMB address formatting against `src/core/smb_address.py`, `src/ui/shares/shares_page.py`, and `tests/unit/test_smb_address.py`: standard port omission, custom port, encoding, IPv6 brackets, UNC limits, host fallback order, and invalid-port fallback

## 5. Runtime configuration audit

- [x] 5.1 Verify the environment contract and defaults against `src/config.py`, `.env.example`, and the README table: `WEBUI_HOST`, `WEBUI_PORT`, `WEBUI_ADMIN_USER`, `WEBUI_ADMIN_PASSWORD`, `WEBUI_SECRET_KEY`, `WEBUI_AUTO_RELOAD`, `SAMBA_INCLUDE_CONF_PATH`, `SAMBA_BACKUP_DIR`, `SAMBA_PID_FILE`, `SAMBA_SMB_HOST`, `SAMBA_SMB_PORT`, and `ALLOWED_STORAGE_ROOTS`
- [x] 5.2 Verify `.env` precedence and unknown-key handling against the Pydantic settings configuration; environment values override the file and extra keys are ignored
- [x] 5.3 Verify storage-root parsing against `parsed_storage_roots`: comma-separated strings, JSON arrays, blank entries, and the `/storage` default
- [x] 5.4 Verify startup preflight against `src/main.py`: non-Linux and missing-`testparm` hosts refuse to start with the documented messages, and supported hosts proceed

## 6. Docker deployment audit

- [x] 6.1 Verify host requirements and the include contract against the README Docker section and `docker-compose.yml`; the container manages an existing host Samba daemon and never edits the primary `smb.conf`
- [x] 6.2 Verify production image contents and port exposure against `Dockerfile` and `scripts/collect-samba-tools.sh`: Python runtime, `testparm`, `pdbedit`, `smbpasswd`, `useradd`, `groupadd`, no `uv`, no compiler, and port `8080`
- [x] 6.3 Verify mounts, shared PID namespace, and security-module guidance against `docker-compose.yml` and the README: `/etc/samba`, `/var/run/samba`, storage, identity database, `pid: host`, AppArmor, and SELinux
- [x] 6.4 Verify the isolated test stack against `Dockerfile.test`, `docker-compose.test.yml`, and `scripts/docker-entrypoint.sh`: default pytest, `PYTEST_ONLY=0` startup, ports `8080`/`1445`/`139`, named volumes, and reset by removing volumes
- [x] 6.5 Verify published image tags in the README: `latest` follows the newest release and a version tag pins an exact release

## 7. Installer delta audit

- [x] 7.1 Verify option handling against `scripts/setup.sh` and `tests/shell/test_installer.py`: `--help` exits zero and lists every flag, `--version` selects a release for update or rollback, and `SAMBA_NICE_ADMIN_PASSWORD` is accepted when `--admin-password` is absent
- [x] 7.2 Verify environment-file updates against `setup_env_file` and its tests: `--admin-user`, `--admin-password`, and `--allowed-roots` each replace only their own key after a backup, and omitted flags preserve existing values
- [x] 7.3 Verify credential reporting against `prompt_credentials_and_roots` and `main`: credentials are printed after first install or reinstall, and an in-place update reports them as unchanged
- [x] 7.4 Verify rollback behavior against `install_bundle`: a service that does not become active during the health check restores the previous installation, restarts it, prints journal entries, and exits non-zero
- [x] 7.5 Verify the systemd requirements against `packaging/samba-nice-webui.service`: hardening options, `ReadWritePaths` for `/etc/samba`, `/etc/passwd`, `/etc/shadow`, `/etc/group`, and `/var/lib/samba/private`, plus the storage-roots drop-in
- [x] 7.6 Confirm the `/etc/gshadow` discrepancy is recorded only as an open question in `design.md` and is not asserted as a requirement in the delta

## 8. Validation

- [x] 8.1 Run `openspec validate document-webui-deployment --strict` and record any remaining warnings; no errors remain
- [x] 8.2 Run `openspec status --change document-webui-deployment --json` and confirm all four planning artifacts are done
- [x] 8.3 Re-read `proposal.md`, the six delta specs, `design.md`, and `tasks.md` together and confirm capability names, paths, and behavior stay consistent; report any mismatch instead of editing code
- [x] 8.4 Confirm the separate `document-samba-core` change is untouched and that only the authorized `openspec/config.yaml` update exists outside this change; `git status --short` reflects both

## Workflow follow-up

- Archive the change after review confirms the documented behavior matches the implementation.
- Verify the archived specs and the updated `linux-installer` spec after archive.
