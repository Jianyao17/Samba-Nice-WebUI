# Proposal

## Why

Three capability specs predate later behavior changes and now describe
guarantees the implementation does not provide. The runtime-bundle spec claims
the application writes no state into a read-only installation, the user spec
omits name limits, rollback, and reload behavior, and the group spec claims all
membership operations require Samba-managed users even though only additions
do. Leaving these claims in place makes the specs unreliable as a review
baseline.

## What Changes

- Correct `linux-runtime-bundle`: the installer rejects non-x86_64 hosts, the
  read-only runtime limits successful writes instead of claiming no state
  writes, and the supported host matrix matches the documented releases.
- Correct `samba-user-management`: document verbose listing with fallback,
  name length and pattern limits, stdin password handling, creation rollback,
  password and deletion reloads, and the exact non-managed-account protection.
- Correct `samba-group-management`: document name limits, primary-group
  membership in listings, the difference between adding and removing members,
  and primary-group protection during removal and deletion.
- This is a documentation-only change. No application code, tests, README,
  Dockerfiles, scripts, or packaging files are modified, and no runtime
  behavior changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `linux-runtime-bundle`: correct architecture preflight, read-only write
  behavior, and the supported host matrix.
- `samba-user-management`: correct listing, creation, password, and deletion
  contracts.
- `samba-group-management`: correct listing, creation, membership, and deletion
  contracts.

## Impact

- **Documentation only:** modified files under
  `openspec/changes/sync-legacy-specs/` and, after archive,
  `openspec/specs/linux-runtime-bundle/spec.md`,
  `openspec/specs/samba-user-management/spec.md`, and
  `openspec/specs/samba-group-management/spec.md`.
- **No runtime impact:** no application behavior changes.
