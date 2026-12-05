# Proposal

## Why

The core Samba behavior of the WebUI — share lifecycle, include-file parsing,
daemon reload, and configuration history — is currently defined only by code and
tests. Without a written behavior contract, regressions are easy to introduce and
hard to review, and the existing specs cover only installation and user/group
management.

## What Changes

- Add four new capability specs that reverse-document the behavior already
  implemented by the Samba share backend, parser, daemon control, and backup
  history.
- Capture externally observable contracts: share name and path rules, canonical
  configuration serialization, PID-based status and SIGHUP reload, snapshot
  format and linear undo, and the field-level configuration diff.
- Explicitly record behavior that is inferred from code or not covered by tests
  in the design document.
- This is a documentation-only change. No application code, tests, README,
  runtime configuration, or existing main specs are modified, and no runtime
  behavior changes.

## Capabilities

### New Capabilities

- `samba-share-management`: create, edit, rename, list, and delete Samba shares
  in the managed include file, including name/path validation, atomic apply,
  validation, and reload behavior.
- `samba-configuration-parsing`: case-insensitive parsing, option aliases,
  duplicate-section merging, reserved-section skipping, and canonical
  serialization of the managed include file.
- `samba-daemon-control`: Samba daemon status from the PID file, PID and
  last-reload reporting, SIGHUP reload, and failure handling.
- `configuration-history`: snapshot storage, hashing and deduplication,
  newest-first listing, drift detection, field-level diffs, and linear undo of
  recorded configuration changes.

### Modified Capabilities

None.

## Impact

- Affected area: `openspec/changes/document-samba-core/` only.
- Describes existing behavior in `src/samba/`, `src/core/backup.py`,
  `src/core/config_diff.py`, and the shares/history UI pages.
- No APIs, dependencies, deployment artifacts, or runtime configuration are
  changed.
- Future changes to these behaviors must update the corresponding capability
  specs rather than only the code.
