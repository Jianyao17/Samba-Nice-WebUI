# Tasks

## 1. Evidence Audit

- [x] 1.1 Read `scripts/build-bundle.sh`, `scripts/tests/test-bundle.sh`, and `.github/workflows/release.yml`; confirm bundle contents, entrypoint, checksum, architecture, and host-baseline claims
- [x] 1.2 Read `scripts/setup.sh` and `packaging/samba-nice-webui.service`; confirm the architecture preflight and the read-only runtime boundary
- [x] 1.3 Read `src/samba/linux_user_backend.py` and `tests/unit/test_user_backend.py`; confirm user listing, creation rollback, password and deletion reloads, and non-managed-account protection
- [x] 1.4 Read `src/ui/users/users_page.py` and `src/ui/users/users_dialogs.py`; confirm empty states, member selection, and user-visible validation
- [x] 1.5 Record any behavior that remains inferred or untested in `design.md`

## 2. Spec Deltas

- [x] 2.1 Update `linux-runtime-bundle` for architecture preflight, successful-write boundary, and the documented host matrix
- [x] 2.2 Update `samba-user-management` for listing fallback, name limits, stdin passwords, creation rollback, reloads, and deletion protection
- [x] 2.3 Update `samba-group-management` for name limits, primary-group membership, add-versus-remove rules, and primary-group protection
- [x] 2.4 Confirm every modified requirement keeps its name and every existing scenario name

## 3. Validation

- [x] 3.1 Run `openspec validate sync-legacy-specs --strict` and fix every error or warning
- [x] 3.2 Run `git status --short` and confirm only documentation files under `openspec/changes/sync-legacy-specs/` changed
- [x] 3.3 Re-read the three deltas and `design.md` together; confirm no requirement contradicts the implementation or another spec

## Workflow Follow-up

- Archive the change after review so the three main specs are updated.
- Do not modify application code or tests as part of this change.
