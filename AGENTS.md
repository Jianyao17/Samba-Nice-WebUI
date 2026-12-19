# AGENTS.md

Samba-Nice-WebUI is a NiceGUI + Pydantic web UI for managing Samba shares on Linux. The app is the `src` package (`src.*` imports); run commands from the repository root.

## Commands

- Install: `uv sync --extra dev` (Python >= 3.11; CI/Docker use Python 3.12 and uv 0.5.26).
- Unit tests (fast): `uv run pytest -m unit -q` (single: `uv run pytest tests/unit/test_share_config.py -v`; filter: `-k rename`).
- Shell tests (Linux): `uv run pytest -m shell -v`; skipped quickly on Windows.
- Integration tests (Docker test image only): `docker build --target test -t samba-nice-test .` then `docker run --rm samba-nice-test pytest -m integration -v`. `docker run --rm samba-nice-test` runs the full suite inside the container.
- Dev stack: `docker compose -f docker-compose.test.yml up --build --watch` (UI 8080, SMB 1445). Reset: `docker compose -f docker-compose.test.yml down -v`.
- Production image: `docker build -t samba-nice-prod .`.
- Linux bundle: `bash scripts/build-bundle.sh`; test with `bash scripts/tests/test-bundle.sh`.
- No linter, formatter, or typechecker is configured. Do not invent commands.

## Architecture and invariants

- Host install and Docker container are both full-featured; no deployment profiles. `SAMBA_DEPLOYMENT_PROFILE` is ignored if present.
- `src/main.py` constructs `BackupManager` -> `LinuxHostSambaBackend` -> `StorageDirectoryManager` and `LinuxSambaUserBackend`, registers routes, and calls `ensure_supported_runtime()` (Linux + `smbd`, `testparm`, `smbpasswd`, `pdbedit`, `useradd`, `groupadd`, `usermod`, `gpasswd`, `userdel`, `groupdel`).
- WebUI reads/writes only `SAMBA_INCLUDE_CONF_PATH`; never edits `smb.conf`. Host installer and container startup insert the include as the last `[global]` directive. The include must be the last line of `[global]`, otherwise following options fall into the included share. Parsing is case-insensitive; serialization rewrites the include canonically (comments/formatting are not preserved; unknown options survive as `extra_options`).
- Backend validates with `testparm`, atomically replaces the include, then SIGHUP-reloads `smbd` from `SAMBA_PID_FILE`. Save/delete write before/after snapshots in `SAMBA_BACKUP_DIR` (SHA-256 dedupe; undo deletes the selected and newer entries).
- All managed shares serialize `force user = root`; conflicting case-insensitive `force user` options are dropped while other options are preserved. Samba `valid users`, `write list`, and guest settings are the authorization boundary. Share planning lives in `src/samba/share_ops.py` (names sanitized `\w-_.`, max 64 chars, case-insensitively unique; `global`/`homes`/`printers` reserved).
- Storage operations go through `StorageDirectoryManager` and `ensure_safe_storage_path`; resolved paths must stay under `ALLOWED_STORAGE_ROOTS`.
- Auth compares env credentials and stores sessions in `app.storage.user`; `ui.run(storage_secret=...)` is required. Pages use `page_layout` from `src/ui/layout.py`.
- User/group management uses local `useradd`, `groupadd`, etc.; referenced principals and system groups (GID < 1000) are protected. See `src/samba/linux_user_backend.py`.

## Code style

- 4 spaces, double quotes, two blank lines between top-level definitions, one blank line between methods; keep lines around 100 chars. Match the surrounding file.
- Imports: stdlib, third-party, `src.*`, separated by blank lines.
- Annotate signatures; newer code uses `list[str]` / `str | None`; older files use `Optional` / `Union`.
- Multi-line docstrings with opening and closing `"""` on their own lines. Comments explain intent, plain text, no numbered steps.
- Use `pathlib.Path` and argument-list subprocess calls. Share errors return `ValidationResult`.
- UI uses `create_*_page`, `render_*`, and `_private` helpers; repeated Tailwind strings live in module constants. New comments/docstrings are in English; do not translate legacy Indonesian comments.

## Commit messages

Conventional Commits: `<type>(<scope>): <lowercase imperative summary>`, max 72 chars, no trailing period. Types: `feat`, `fix`, `docs`, `refactor`, `test`, `build`, `ci`, `chore`, `perf`, `style`, `revert`. One logical change per commit; no AI attribution, `Co-authored-by`, emojis, or generated-by text. Never stage or commit unless asked. When asked for a message, inspect `git diff --staged` (or `git diff`) and `git status --short`; return only the message unless asked to explain.

## Testing gotchas

- pytest uses `pythonpath = ["."]` and `asyncio_mode = "auto"`; markers are `unit`, `shell`, and `integration`. Run from the repo root.
- `tests/conftest.py` assigns the suite markers and uses temporary directories, never real `/etc/samba`; the `linux_backend` fixture stubs process boundaries and seeds the `public` share.
- Integration tests are gated to the Docker test image by `SAMBA_NICE_INTEGRATION=1` plus `/.dockerenv`; never run them on a Linux host because they create real Unix accounts inside the container.
- `tests/integration/conftest.py` starts a real `smbd` as root on an ephemeral port under `/tmp` when enabled. Do not use `tmp_path_factory` for Samba roots (`0700` blocks guest access).

## Deployment

- One `Dockerfile`: default `runtime` target has Debian Samba, `passwd`, supervisor, and the app venv; `test` target adds pytest, `smbclient`, and `procps`. The image snapshots `/etc` to `/opt/etc-default`; `scripts/docker-entrypoint.sh` runs `scripts/container-init.sh` then the command unless `PYTEST_ONLY=1`.
- Production compose uses host networking, a stable `hostname` (Samba SID persistence), and bind mounts `/etc/samba`, `/var/lib/samba`, `/etc`, `/storage`; `/etc/samba` nests over `/etc`. `packaging/supervisor.conf` runs `smbd` and WebUI; Host install uses `packaging/samba-nice-webui.service`.
- CI (`.github/workflows/ci.yml`): unit tests (`-m unit`), Docker test image integration tests (`-m integration`), production image build/entrypoint check, and installer/shell/systemd checks (`-m shell`). `release.yml` runs on `v*` tags, smoke-tests the bundle, and publishes the image and Linux bundle with `SHA256SUMS`; `pages.yml` deploys `setup.sh` to `https://jianyao17.github.io/Samba-Nice-WebUI/setup.sh`. Keep `uv.lock` in sync (`--locked`).
- Default paths in `src/config.py` are Linux paths; direct `python -m src.main` refuses to start outside Linux. Host installer writes `/etc/samba-nice-webui/webui.env`; the container uses compose/environment settings.
