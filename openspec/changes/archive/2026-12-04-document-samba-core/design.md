# Design

## Context

See `proposal.md` for motivation. The behavior being documented already exists in
`src/samba/share_ops.py`, `src/samba/parser.py`, `src/samba/linux_backend.py`,
`src/core/backup.py`, `src/core/config_diff.py`, and the shares/history UI pages.
The unit tests in `tests/unit/test_backend.py`, `test_parser.py`, `test_backup.py`,
`test_config_diff.py`, and `test_workflow.py` define the intended contracts at the
process boundaries, but many of those boundaries are stubbed: `testparm`,
`os.kill`, and daemon reload are replaced in unit tests. The real-Samba
integration suite exercises a live daemon when Samba binaries are present.

Existing specs cover installation, runtime bundling, and user/group management.
This change adds the missing core share, parsing, daemon, and history contracts
without modifying the existing specs. The managed include file is selected by
`SAMBA_INCLUDE_CONF_PATH` (default `/etc/samba/smb.webui.conf`), snapshots are
stored under `SAMBA_BACKUP_DIR` (default `/etc/samba/.backups`), daemon status
uses `SAMBA_PID_FILE` (default `/var/run/samba/smbd.pid`), and allowed share paths
come from `ALLOWED_STORAGE_ROOTS`.

## Goals / Non-Goals

**Goals:**

- Produce a durable, reviewable behavior contract for the existing Samba core.
- Describe observable behavior in terms of external contracts: file paths,
  commands, environment variables, file formats, and administrator-visible
  outcomes.
- Record asymmetries and edge cases that are easy to break, such as delete
  skipping `testparm`, reload failures not rolling back a write, and history
  deduplication applying only to the newest snapshot.
- Keep the four capabilities cohesive so future changes can update one contract
  without rewriting a catch-all spec.

**Non-Goals:**

- Changing application code, tests, README, deployment files, or existing main
  specs.
- Re-documenting user/group management, installation, the release bundle, or
  authentication; those belong to other capabilities or changes.
- Specifying internal class, function, or module names, or NiceGUI styling.
- Defining new runtime behavior, fixing suspected gaps, or archiving this change.
- Covering filesystem browsing beyond the share target-path contract.

## Decisions

### Use code and tests as the source of truth

The specs describe what the implementation does today, not an idealized design.
Where code and tests imply different emphasis, the code defines the behavior and
the tests confirm intent. This keeps the baseline honest and makes later
behavioral changes explicit rather than silently rewriting history.

Alternative considered: document only the intended behavior and mark deviations
as bugs. Rejected because it would produce specs that fail against the current
system and blur the line between documentation and redesign.

### Split the core into four capabilities

The contracts are separated by responsibility: share lifecycle
(`samba-share-management`), file format (`samba-configuration-parsing`), daemon
interaction (`samba-daemon-control`), and change history
(`configuration-history`). A single `samba-core` capability would be a catch-all
that forces unrelated future changes to touch the same spec.

Alternative considered: one capability per module. Rejected because modules such
as the Linux backend mix share operations and daemon signaling, while the parser
and diff are independently meaningful.

### Describe the system contract, including UI-enforced rules

Some rules are enforced in the WebUI rather than in the backend. Share names and
paths are validated in the share dialog, and target directories are created
through the storage manager; the backend itself only requires a non-empty path.
The spec states the end-to-end administrator contract, and this design records
where enforcement lives so future backend-only callers are not assumed to be
protected.

Alternative considered: document only backend guarantees. Rejected because it
would omit the rules administrators actually experience and could imply the
backend enforces allowed storage roots when it does not.

### Treat history as a linear timeline

Each successful change appends a snapshot of the resulting configuration, and the
save/delete paths also snapshot the state before the change. Undo restores the
immediately older snapshot and removes the selected entry plus every newer entry,
which keeps the timeline linear and makes the next undo predictable. This is the
documented model even though snapshots are stored as independent directories.

Alternative considered: a branching or per-entry revert model. Rejected because
the implementation and tests only support linear undo.

### Document observed asymmetries rather than normalize them

The specs intentionally capture current behavior:

- Create, update, and rename validate the temporary file with `testparm`;
  deletion rewrites the file atomically but does not run `testparm`.
- A failed reload does not roll back a validated write; the save or delete still
  reports success and the failure is logged.
- `last_reloaded_at` is in-memory for the current application process and resets
  on restart.
- Deduplication compares only against the newest snapshot, so returning to an
  older state creates a new entry.

Changing any of these is a behavioral change that should update the relevant
spec, not a documentation correction.

## Risks / Trade-offs

- **Documentation drift** → The tasks require reading code and tests, validating
  the change, and reviewing the result. Future behavioral changes must update the
  affected capability spec.
- **Stubbed test boundaries hide real failures** → The design and specs call out
  the untested reload, permission, and container-namespace cases; the integration
  suite covers the live path when Samba is available.
- **UI-only path enforcement can be bypassed by non-UI callers** → The spec
  describes the administrator-facing contract, and the design records that the
  backend does not independently verify allowed roots.
- **Deletion without `testparm` can apply an invalid configuration** → This is
  documented as current behavior and listed as an open question rather than
  silently changed.
- **Legacy snapshots without a hash weaken integrity checks** → They remain
  restorable by design; the spec limits the integrity guarantee to snapshots that
  record a hash.
- **Atomic replacement may not preserve file mode or ownership** → The restore
  and save paths write a temporary file and replace the target; no explicit
  `chmod` or `chown` is performed. This is noted as an operational open question.

## Behavior Inferred or Not Covered by Tests

The following points are supported by code reading but are not directly asserted
by the unit suite:

- Reload success updates the in-memory timestamp only; it is not persisted and is
  reported as "never" after a process restart.
- A permission failure during status inspection is reported as "stopped", which
  can be indistinguishable from an actually stopped daemon.
- Save and delete ignore the boolean result of the reload call; only the manual
  reload action surfaces that failure to the administrator.
- Delete rewrites the include file without `testparm` validation and without a
  try/except around the replacement; an unexpected filesystem failure propagates.
- Snapshot restore writes bytes through a temporary file, so the restored file's
  mode and ownership follow process defaults rather than the previous file.
- The backend operations are not guarded by a shared lock; only snapshot creation
  and undo are serialized. Concurrent saves are not covered by tests.
- The real-Samba integration suite covers reload and share visibility only when
  `smbd` and `smbclient` are installed.

## Migration Plan

No migration is required. This change only adds planning artifacts under
`openspec/changes/document-samba-core/`; no runtime files, data, or services are
touched. Rollback is deleting the change directory.

## Open Questions

- Should deletion validate the rewritten file with `testparm`, matching create,
  update, and rename?
- Should a failed automatic reload be shown to the administrator instead of only
  logged, and should the save or delete result reflect it?
- Should the last reload time persist across application restarts?
- Should the backend enforce allowed storage roots independently of the WebUI?
- Should atomic save and restore preserve the previous file mode and ownership?
- Should deduplication compare against the full history rather than only the
  newest snapshot?
