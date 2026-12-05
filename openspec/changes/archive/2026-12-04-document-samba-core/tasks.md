# Tasks

## 1. Evidence Audit

- [x] 1.1 Read `src/samba/share_ops.py`, `src/samba/linux_backend.py`, and `tests/unit/test_backend.py`; confirm the documented name, path, duplicate, rename, delete, validation, and history rules match the code and tests
- [x] 1.2 Read `src/samba/parser.py` and `tests/unit/test_parser.py`; confirm case folding, whitespace collapse, aliases, reserved-section skipping, boolean handling, canonical order, and additional-option preservation match the code and tests
- [x] 1.3 Read the status and reload paths in `src/samba/linux_backend.py`, `src/ui/layout.py`, `src/ui/dashboard_page.py`, and `tests/unit/test_backend.py`; confirm PID lookup, SIGHUP behavior, timestamp handling, and failure cases match the implementation
- [x] 1.4 Read `src/core/backup.py`, `src/core/config_diff.py`, the history UI files, and the backup/diff/workflow tests; confirm snapshot format, deduplication, listing, undo, integrity, drift, and diff behavior match the implementation
- [x] 1.5 Record any behavior that is inferred or untested in `design.md` and verify each note is supported by code reading rather than assumption

## 2. Capability Specs

- [x] 2.1 Confirm `proposal.md` states the change is documentation-only, lists the four exact capability paths, and declares no modified capabilities
- [x] 2.2 Review `specs/samba-share-management/spec.md` against the share lifecycle evidence and correct any scenario that is not observable in the code or UI
- [x] 2.3 Review `specs/samba-configuration-parsing/spec.md` against the parser and serializer evidence and correct any alias, ordering, or preservation claim
- [x] 2.4 Review `specs/samba-daemon-control/spec.md` against the status, reload, and UI evidence and correct any failure-path claim
- [x] 2.5 Review `specs/configuration-history/spec.md` against the backup, diff, and history UI evidence and correct any identifier, undo, integrity, or diff claim
- [x] 2.6 Review `design.md` for rationale, boundaries, risks, open questions, and the list of inferred or untested behavior; verify every open question is deferrable without changing the specs

## 3. Contract Checks

- [x] 3.1 Verify every new capability spec starts with `## Purpose` of at least 50 characters followed by `## ADDED Requirements`, and that no spec contains `## MODIFIED`, `## REMOVED`, or `## RENAMED` sections
- [x] 3.2 Verify every requirement uses `### Requirement:` with a description of at most 500 characters and at least one `#### Scenario:` using a WHEN or GIVEN trigger and a THEN outcome
- [x] 3.3 Verify the specs avoid internal class, function, and module names plus NiceGUI styling, while retaining external paths, commands, environment variables, and file formats
- [x] 3.4 Verify the four capability directories exactly match `samba-share-management`, `samba-configuration-parsing`, `samba-daemon-control`, and `configuration-history`

## 4. Validation and Review

- [x] 4.1 Run `openspec validate document-samba-core --strict` and fix every error or warning until it passes with no remaining warnings
- [x] 4.2 Run `git status --short` and confirm only files under `openspec/changes/document-samba-core/` were added, with no changes to application code, tests, README, `openspec/specs/`, or the other in-flight change
- [x] 4.3 Re-read the proposal, specs, and design together and confirm the four capabilities cover the stated scope without overlap or contradiction
- [x] 4.4 Confirm each documented asymmetry (delete without `testparm`, reload failure not rolling back, in-memory reload time, newest-only deduplication) is stated consistently in the spec and design
- [x] 4.5 Review the scenarios against the named unit tests and confirm the behavior that is only inferred or stubbed is called out in `design.md`

## Workflow follow-up

- Do not archive this change as part of authoring the artifacts; archive only after review is complete.
- Do not modify or archive the separate `document-webui-deployment` change.
