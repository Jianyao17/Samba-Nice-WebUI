# Design

## Context

See `proposal.md` for motivation. The repository already implements the WebUI, Docker image, and bare-metal installer, and tests exercise most of the behavior. Only `linux-installer`, `linux-runtime-bundle`, `samba-user-management`, and `samba-group-management` exist under `openspec/specs/`; storage, authentication, dashboard, runtime configuration, and Docker deployment are undocumented as capabilities. The `linux-installer` spec also predates recent installer and systemd changes.

This change is a reverse specification: it reads the current code and tests, then writes down the externally observable behavior. The code remains the implementation of record, but the specs become the review baseline.

## Goals / Non-Goals

**Goals:**

- Capture the current behavior of storage, authentication, dashboard, runtime configuration, and Docker deployment as testable contracts.
- Bring the `linux-installer` delta in line with `scripts/setup.sh` and `packaging/samba-nice-webui.service`.
- Keep capability boundaries stable so later changes can extend a spec without renaming it.
- Separate deployment requirements from operational troubleshooting advice.
- Leave a clear record of the one known unit-file gap instead of encoding it as required behavior.

**Non-Goals:**

- Changing application code, tests, README, Dockerfiles, shell scripts, or packaging files.
- Changing `openspec/specs/` directly or archiving the change.
- Editing the separate `document-samba-core` change or `openspec/config.yaml`.
- Specifying internal class, function, or framework details.
- Resolving the `/etc/gshadow` discrepancy; it is recorded as an open question.
- Documenting the Samba share, backup, user, or group behavior already owned by other capabilities.

## Decisions

### Reverse-specify behavior that already exists

The specs describe what the current code does, not what it should do after a redesign. This keeps the change honest and makes every scenario traceable to code or a test. Alternative considered: write an aspirational spec and fix the code later. Rejected because it would mix a documentation change with behavior changes and make review ambiguous.

### Five new capabilities, one modified capability

The boundaries follow the user-facing surfaces and the modules that own them:

- `storage-explorer` owns allowed roots, path confinement, browsing, and folder mutations.
- `webui-authentication` owns credentials, sessions, login/logout, and the guard.
- `webui-dashboard` owns daemon status, summaries, the share table, and client-facing address presentation.
- `runtime-configuration` owns the environment contract, `.env` loading, parsing, and startup preflight.
- `docker-deployment` owns the container/host contract, mounts, namespaces, ports, and test stack.

Alternative considered: one broad `webui` capability. Rejected because it would become a catch-all and force unrelated requirements into one delta. The existing specs are already flat and behavior-oriented, so this matches the project's organization.

### Keep the dashboard capability presentation-focused

SMB URI and UNC formatting is implemented as a small helper and surfaced on the share page, not on the dashboard itself. It is grouped with `webui-dashboard` because it is client-facing presentation with no persistence or mutation behavior. The alternative was to put it under `runtime-configuration`, but that capability is about reading and validating settings, not formatting addresses.

### Document the installer with whole MODIFIED blocks

`linux-installer` is an existing capability, so its delta uses `## MODIFIED Requirements` and copies each changed requirement block in full, including every existing scenario. Scenario names that already exist are preserved so archive does not reject the delta. New scenarios are added beside them. This is verbose but prevents silent loss of detail at archive time.

Alternative considered: split the long requirements into several smaller ones. Rejected for this change because splitting would rewrite the capability's contract while the goal is to correct drift, and the user explicitly preferred keeping existing blocks whole.

### Requirements versus operational advice

Specs state externally visible obligations: required mounts, port exposure, PID namespace, and permission to signal the daemon. Troubleshooting steps, such as comparing the PID file with the process table or recreating a container after changing security options, belong in design and tasks. This keeps the specs stable when the README wording changes.

### Treat identity mounts as optional for share management

The Docker deployment requires Samba configuration, runtime, and storage mounts for its core function. The identity database mounts are required only for the Users page. The spec states both consequences explicitly so an operator can choose a share-only deployment without the spec implying that it is broken.

### Record the `/etc/gshadow` gap as an open question

The systemd unit grants write access to `/etc/passwd`, `/etc/shadow`, `/etc/group`, and `/var/lib/samba/private`, but not `/etc/gshadow`. The README says the unit may write `/etc/gshadow`, and `gpasswd -d` may update it. Under `ProtectSystem=strict` this could make group membership removal fail on some hosts. Because resolving it requires a code or packaging decision, it is not written into the spec as required behavior.

## Risks / Trade-offs

- **Specs drift again** → Keep scenarios traceable to code and tests; review the specs whenever a capability's code changes.
- **Documenting behavior that is arguably a bug** → Record known gaps as open questions instead of blessing them as requirements.
- **Long MODIFIED requirements trigger strict warnings** → Keep the blocks whole to avoid losing detail, and report the warnings rather than trimming the contract.
- **Security-sensitive detail in specs** → Document only external contracts (paths, environment variables, ports). Do not include secrets, generated values, or credential examples.
- **Capability overlap** → Keep authentication requirements about access control and runtime-configuration requirements about parsing and defaults; avoid duplicating the same scenario in both.
- **Docker guidance becomes stale** → State requirements at the contract level and leave version-specific commands to the README and design notes.

## Migration Plan

No migration is needed because no runtime behavior changes. After review, archive the change to create the five new specs and update `linux-installer`. Rollback is deleting this change directory; no system state is touched.

## Open Questions

- **`/etc/gshadow` write access:** `packaging/samba-nice-webui.service` does not list `/etc/gshadow` in `ReadWritePaths`, while the README says the unit may write it and Docker mounts it. Does removing a user from a group via `gpasswd -d` fail under `ProtectSystem=strict` on hosts where `/etc/gshadow` is a real file? If so, should the unit add `/etc/gshadow` or should the README and Docker guidance be narrowed? This needs a code or packaging decision and is intentionally not specified as required behavior.
- **Default PID path spelling:** the application default is `/var/run/samba/smbd.pid` while the installer writes `/run/samba/smbd.pid`. These normally resolve to the same location through the `/var/run` symlink. No behavior change is proposed here, but a future cleanup could standardize the spelling.
