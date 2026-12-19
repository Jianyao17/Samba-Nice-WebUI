# Spec Delta

## ADDED Requirements

### Requirement: Validated atomic apply in every deployment

Creating, updating, or renaming a share SHALL write the complete include file to
a temporary file, validate it with `testparm -s`, and atomically replace the
managed include file only after validation succeeds. A validation failure SHALL
leave the active file, history, and temporary artifacts unchanged. In every
deployment, a successful write SHALL be followed by a Samba reload attempt.

#### Scenario: Validation succeeds

- **WHEN** `testparm` accepts the temporary configuration
- **THEN** the managed include file is replaced atomically and Samba is reloaded

#### Scenario: Validation fails

- **WHEN** `testparm` rejects the temporary configuration
- **THEN** the previous include file remains active, no history entry is added, and the temporary file is removed

#### Scenario: `testparm` is unavailable

- **WHEN** the `testparm` binary cannot be found
- **THEN** the save fails with an explicit validation error and no configuration is replaced

### Requirement: Share access lists in every deployment

The system SHALL keep Valid Users and Write List fields available in the share
editor in every deployment. The editor SHALL offer existing Samba users and
groups as suggestions and SHALL accept typed usernames and `@group` entries.
Helper text SHALL describe Samba accounts without claiming management is
unavailable or host-only.

#### Scenario: Host install offers account suggestions

- **WHEN** the share editor opens in a Host install
- **THEN** Valid Users and Write List offer the local Samba users and groups as selectable suggestions while still accepting typed entries

#### Scenario: Docker container offers account suggestions

- **WHEN** the share editor opens in the all-in-one Docker container
- **THEN** Valid Users and Write List offer the container's Samba users and groups as selectable suggestions while still accepting typed entries

#### Scenario: Existing access lists remain editable

- **WHEN** an existing share with valid users or a write list is edited
- **THEN** its stored principals are preserved and can be modified or removed in the form

### Requirement: Root file ownership for managed shares

The system SHALL serialize `force user = root` in every managed share section
whenever it writes the include file. This SHALL apply to Host and Docker
installations and to all existing shares rewritten by any save or delete,
replacing any conflicting `force user` value while preserving other additional
options.

#### Scenario: New share is written with forced root ownership

- **WHEN** the administrator creates or updates a share
- **THEN** its written section contains `force user = root`

#### Scenario: Existing shares are normalized on rewrite

- **WHEN** the include file contains a share without `force user` or with another forced user and any share change rewrites the file
- **THEN** every remaining managed share section contains `force user = root`

#### Scenario: Conflicting forced user is replaced

- **WHEN** an existing share has an additional option `force user = alice`
- **THEN** the next rewrite stores `force user = root` instead of `alice`

#### Scenario: Other additional options are preserved

- **WHEN** a share has additional Samba options other than `force user`
- **THEN** those options remain present after the rewrite

#### Scenario: Files are created as root

- **WHEN** a Samba client writes a file through a managed share
- **THEN** the file is owned by root on the host filesystem

## REMOVED Requirements

### Requirement: Validated atomic apply

**Reason**: Replaced by the same validation and atomic apply behavior applied to
every deployment instead of profile-dependent reload handling.

**Migration**: No action; every successful write now triggers a Samba reload
attempt.

### Requirement: Share access lists in every profile

**Reason**: Deployment profiles are removed; account suggestions are available in
every deployment.

**Migration**: No action; the share editor always offers local Samba accounts.
