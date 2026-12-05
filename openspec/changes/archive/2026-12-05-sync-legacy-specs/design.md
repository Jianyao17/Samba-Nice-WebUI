# Design

## Context

See `proposal.md` for motivation. The three capabilities were specified before
later changes to the bundle, installer, and user/group backend. The current code
and tests are the implementation of record; this change brings the specs back in
line with them.

Evidence used:

- `scripts/build-bundle.sh`, `scripts/tests/test-bundle.sh`, and
  `.github/workflows/release.yml` for bundle contents, entrypoint, integrity, and
  host baseline.
- `scripts/setup.sh` for the architecture preflight and installed systemd unit.
- `src/samba/linux_user_backend.py` and `tests/unit/test_user_backend.py` for
  user and group behavior.
- `packaging/samba-nice-webui.service` and the NiceGUI storage implementation for
  the read-only runtime boundary.

## Goals / Non-Goals

**Goals:**

- Correct every claim that the current implementation contradicts.
- Keep requirement names and existing scenario names stable so archive merges
  cleanly.
- Record behavior that is currently undocumented but externally observable,
  such as creation rollback and primary-group membership.

**Non-Goals:**

- Changing application code, tests, installer scripts, or packaging.
- Adding new capabilities or reorganizing the existing spec set.
- Resolving the session-storage gap described under open questions.

## Decisions

### Document actual behavior instead of aspirational behavior

Where the implementation and the old text disagree, the text now follows the
implementation. This keeps the specs useful as a review baseline and avoids
silently blessing behavior that does not exist.

### Preserve requirement and scenario names

Every modified requirement keeps its name and every existing scenario keeps its
name. New scenarios are added beside them. This satisfies archive validation and
keeps diffs reviewable.

### Read-only runtime describes successful writes

The packaged service runs with `ProtectSystem=strict`, so `/opt` is read-only.
The application disables bytecode writes, but NiceGUI still attempts to persist
session state in `.nicegui` under its working directory. Those attempts fail
without stopping the service. The spec therefore constrains successful writes
and cache files rather than claiming the application never attempts a state
write.

### Supported host matrix follows the documented releases

The build runs inside Ubuntu 22.04 and the README documents Debian 12/13 and
Ubuntu 22.04/24.04. The spec now names those releases instead of the broader
"or newer" wording.

## Risks / Trade-offs

- **Specs may drift again** -> Keep scenarios tied to tests and review them when
  the corresponding code changes.
- **Documenting a known gap** -> The read-only requirement no longer claims
  session state is written nowhere; the gap is recorded as an open question
  instead of being asserted as desired behavior.
- **Long requirement text** -> Keep descriptions concise to avoid strict
  validation warnings.

## Open Questions

- **NiceGUI session storage path:** `Storage.path` defaults to `.nicegui` in the
  working directory. The systemd unit sets `WorkingDirectory=/opt/samba-nice-webui`
  and makes `/opt` read-only, so session persistence attempts fail on bare metal.
  Should the unit and installer set `NICEGUI_STORAGE_PATH` to a writable path such
  as `/etc/samba-nice-webui` or `/var/lib/samba-nice-webui`? This also affects the
  `webui-authentication` claim that sessions survive a restart.
- **Group membership reload:** adding or removing a user from a group does not
  signal `smbd`. Is a reload required for group-based share ACLs to take effect
  immediately on all Samba versions, or does Samba resolve group membership at
  authentication time? The current spec does not require a reload.

## Migration Plan

No migration is needed because no runtime behavior changes. After review, archive
the change to update the three main specs. Rollback is deleting this change
directory; no system state is touched.
