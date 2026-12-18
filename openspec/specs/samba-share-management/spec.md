# samba-share-management Specification

## Purpose

Defines how administrators create, inspect, update, rename, and delete Samba
share definitions in the managed include file, including validation and apply
semantics.

## Requirements

### Requirement: List managed shares

The system SHALL list every share section stored in the managed include file,
showing the section name, target path, comment, access flags, and access-control
lists. It SHALL show an empty state when no share sections exist.

#### Scenario: Shares exist

- **WHEN** the administrator opens the shares page and the include file contains share sections
- **THEN** each share is listed with its name, target path, and access settings

#### Scenario: No shares exist

- **WHEN** the include file is missing or contains no share sections
- **THEN** the shares page shows an empty state with an action to add the first share

### Requirement: Share name rules

The system SHALL accept only share names made of letters, digits, underscore,
hyphen, and dot, and SHALL reject names that are empty, longer than 64
characters, or equal to `global`, `homes`, or `printers`. Name uniqueness SHALL
be evaluated case-insensitively.

#### Scenario: Valid name

- **WHEN** the administrator submits a name such as `Data-2026` or `my_share`
- **THEN** the name is accepted unchanged

#### Scenario: Invalid characters

- **WHEN** the submitted name contains spaces, slashes, or other characters outside the allowed set
- **THEN** the system rejects the request with a validation message and saves nothing

#### Scenario: Reserved or empty name

- **WHEN** the submitted name is `global`, `homes`, `printers`, blank, or only invalid characters
- **THEN** the system rejects the request and reports that the name is reserved or invalid

#### Scenario: Name too long

- **WHEN** the submitted name exceeds 64 characters
- **THEN** the system rejects the request before writing the include file

#### Scenario: Case-insensitive duplicate

- **WHEN** a share named `public` already exists and the administrator tries to create `Public`
- **THEN** the system rejects the new share and leaves the existing share unchanged

### Requirement: Create share

The system SHALL create a share only when a name and target path are supplied.
The target path MUST resolve inside a configured allowed storage root, and the
system SHALL create the target directory when it does not exist. The new section
SHALL be appended to the managed include file.

#### Scenario: Create a valid share

- **WHEN** the administrator submits a unique name and a path inside an allowed storage root
- **THEN** the share section is added, validated, applied, and listed

#### Scenario: Missing name or path

- **WHEN** the administrator submits a blank share name or blank target path
- **THEN** the system rejects the request with a validation message and writes nothing

#### Scenario: Path outside allowed roots

- **WHEN** the submitted target path resolves outside every configured allowed storage root
- **THEN** the system rejects the request before creating a directory or writing configuration

#### Scenario: Target directory is missing

- **WHEN** the submitted target path is inside an allowed root but does not exist
- **THEN** the system creates the directory and then applies the share

#### Scenario: Target path is a file

- **WHEN** the submitted target path exists but is not a directory
- **THEN** the system rejects the request and does not modify the include file

### Requirement: Update share

The system SHALL update an existing share in place when the original section name
is supplied, replacing its stored settings while keeping exactly one section for
that share. An update against a section that no longer exists MUST be rejected
instead of creating a new share.

#### Scenario: Update existing share

- **WHEN** the administrator edits a share's comment, path, or access settings and saves
- **THEN** the existing section is replaced, the share count is unchanged, and the new values are applied

#### Scenario: Stale edit

- **WHEN** the administrator saves an edit whose original share was removed in the meantime
- **THEN** the system reports that the share no longer exists and creates no replacement share

### Requirement: Rename share

The system SHALL rename a share by changing only its SMB section name while
leaving the target folder and its contents untouched. The new name MUST pass the
same name rules and MUST NOT collide with a different existing share.

#### Scenario: Rename a share

- **WHEN** the administrator changes a share's name and saves
- **THEN** the section is renamed, the target path and folder contents are unchanged, and the old name no longer resolves

#### Scenario: Rename collision

- **WHEN** the administrator renames a share to a name already used by another share
- **THEN** the system rejects the request and both shares remain unchanged

### Requirement: Delete share

The system SHALL delete a share by removing its section from the managed include
file and reloading Samba. Deletion SHALL NOT delete the target folder or any
files inside it. Deleting a share that does not exist SHALL report failure
without rewriting configuration or recording history.

#### Scenario: Delete a share

- **WHEN** the administrator confirms deletion of an existing share
- **THEN** the section is removed and Samba is reloaded

#### Scenario: Files are preserved

- **WHEN** a share is deleted
- **THEN** the target folder and all files inside it remain on disk

#### Scenario: Delete unknown share

- **WHEN** the requested share name is not present in the include file
- **THEN** the system reports failure and leaves the file and history unchanged

### Requirement: Share access settings

The system SHALL persist a share's comment, read-only flag, browseable flag,
guest-access flag, valid-user list, write list, and any additional Samba options.
Boolean settings SHALL be written as `yes` or `no`, and optional lists SHALL be
omitted when empty.

#### Scenario: Access settings round-trip

- **WHEN** a share is saved with read-only enabled, browsing disabled, guest access enabled, and named users and groups
- **THEN** reloading the share shows the same settings and the include file contains the corresponding directives

#### Scenario: Additional options preserved

- **WHEN** an existing share with additional Samba options is edited and saved
- **THEN** those additional options are written back with the share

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

### Requirement: Share changes are recorded

Every successful share creation, update, rename, or deletion that changes the
managed include file SHALL record the configuration state before and after the
change in the configuration history, so the change can later be reviewed or
undone.

#### Scenario: Successful change records history

- **WHEN** a share is created, updated, renamed, or deleted successfully and the resulting file differs from the newest snapshot
- **THEN** a new history entry describing the change becomes the newest entry

#### Scenario: Rejected change records nothing

- **WHEN** a share change is rejected by validation, a duplicate name, or a stale edit
- **THEN** no history entry is added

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
