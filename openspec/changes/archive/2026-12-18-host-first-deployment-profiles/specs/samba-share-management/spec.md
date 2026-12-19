# Spec Delta

## MODIFIED Requirements

### Requirement: Validated atomic apply

Creating, updating, or renaming a share SHALL write the complete include file to a temporary file, validate it with `testparm -s`, and atomically replace the managed include file only after validation succeeds. A validation failure SHALL leave the active file, history, and temporary artifacts unchanged. In the `host` profile a successful write SHALL be followed by a Samba reload; in the `docker` profile the host is responsible for reloading.

#### Scenario: Validation succeeds

- **WHEN** `testparm` accepts the temporary configuration
- **THEN** the managed include file is replaced atomically and, in the `host` profile, Samba is reloaded

#### Scenario: Validation fails

- **WHEN** `testparm` rejects the temporary configuration
- **THEN** the previous include file remains active, no history entry is added, and the temporary file is removed

#### Scenario: `testparm` is unavailable

- **WHEN** the `testparm` binary cannot be found
- **THEN** the save fails with an explicit validation error and no configuration is replaced

#### Scenario: Docker profile leaves reload to host

- **WHEN** `testparm` accepts the temporary configuration in the `docker` profile
- **THEN** the managed include file is replaced atomically and no Samba PID file or signal is used by the WebUI

## ADDED Requirements

### Requirement: Share access lists in every profile

The system SHALL keep Valid Users and Write List fields available in the share editor in both deployment profiles. In the `host` profile, the editor SHALL offer existing Samba users and groups as suggestions. In the `docker` profile, the editor SHALL accept free-text usernames and `@group` entries without enumerating host accounts, and its helper text SHALL explain that Samba accounts are managed on the host.

#### Scenario: Host profile offers account suggestions

- **WHEN** the share editor opens in the `host` profile
- **THEN** Valid Users and Write List offer the host's Samba users and groups as selectable suggestions while still accepting typed entries

#### Scenario: Docker profile keeps fields without host account list

- **WHEN** the share editor opens in the `docker` profile
- **THEN** Valid Users and Write List remain editable as free-text chip inputs without host account suggestions

#### Scenario: Docker helper explains host-managed accounts

- **WHEN** the share editor renders in the `docker` profile
- **THEN** helper text explains that Samba accounts are managed on the host rather than through the WebUI

#### Scenario: Existing access lists remain editable

- **WHEN** an existing share with valid users or a write list is edited in the `docker` profile
- **THEN** its stored principals are preserved and can be modified or removed in the form
