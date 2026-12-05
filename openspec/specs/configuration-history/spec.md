# configuration-history Specification

## Purpose

Defines how configuration changes are recorded as snapshot history, compared at
share-field level, and reverted through a linear undo operation.

## Requirements

### Requirement: Snapshot contents and metadata

For every successful configuration change that alters the managed include file,
the system SHALL store a snapshot directory containing a copy of the managed
include file and a `metadata.json` file. The metadata SHALL contain `snapshot_id`, `created_at`, `description`,
`files`, and `file_hash`, where `file_hash` is the SHA-256 digest of the copied
configuration.

#### Scenario: Snapshot is created

- **WHEN** a share change alters the configuration and is applied successfully
- **THEN** a snapshot directory is written with the configuration copy and complete metadata

#### Scenario: Hash matches content

- **WHEN** a snapshot is created
- **THEN** its recorded `file_hash` equals the SHA-256 digest of the stored configuration file

### Requirement: Snapshot identifier format

Snapshot identifiers SHALL use `snapshot_<YYYYMMDD>T<HHMMSS>_<first eight hex
characters of the content hash>`, with a numeric suffix added when a directory
with that identifier already exists. The system SHALL also recognize legacy
identifiers in the form `snapshot_<YYYYMMDD>_<HHMMSS>_<six digits>` when
listing history.

#### Scenario: New snapshot identifier

- **WHEN** a snapshot is created for new content
- **THEN** its identifier follows the timestamp and short-hash format

#### Scenario: Same-second collision

- **WHEN** a second snapshot is created within the same second for different content with a colliding identifier
- **THEN** a numeric suffix distinguishes the new directory

#### Scenario: Legacy snapshot listed

- **WHEN** the history directory contains a snapshot with a legacy identifier
- **THEN** it is listed and can be used as a restore point

### Requirement: Consecutive-identical deduplication

The system SHALL skip creating a snapshot when the current configuration content
is byte-identical to the newest existing snapshot. It SHALL report that no new
entry was created and SHALL NOT add a duplicate history entry.

#### Scenario: Unchanged content

- **WHEN** a snapshot is requested while the active file matches the newest snapshot
- **THEN** no new directory is created and the newest snapshot is returned

#### Scenario: Content changes

- **WHEN** the active file differs from the newest snapshot
- **THEN** a new snapshot is created even if the content matches an older entry

### Requirement: Newest-first history listing

The system SHALL list readable snapshots newest first, ordered by creation time
and then identifier. It SHALL ignore entries whose name does not match a
supported identifier, entries that are not directories or are symlinks, and
entries whose metadata is missing, unreadable, or inconsistent with the
directory name.

#### Scenario: Ordering

- **WHEN** multiple snapshots exist
- **THEN** the most recent snapshot appears first

#### Scenario: Malformed snapshot skipped

- **WHEN** a directory contains invalid metadata or an unsupported name
- **THEN** it is omitted from the list without failing the history page

### Requirement: Linear undo

Undo SHALL restore the configuration state recorded by the snapshot immediately
older than the selected entry, then permanently remove the selected entry and all
newer entries. The oldest entry SHALL NOT be undoable, and an unknown or invalid
snapshot identifier SHALL be rejected without changing configuration or history.

#### Scenario: Undo the newest change

- **WHEN** the administrator undoes the newest entry and an older entry exists
- **THEN** the older state is restored and the newest entry is removed

#### Scenario: Undo an older change

- **WHEN** the administrator undoes an entry that has newer entries
- **THEN** the state before that entry is restored and that entry plus every newer entry are removed

#### Scenario: Undo the oldest entry

- **WHEN** the administrator attempts to undo the oldest recorded entry
- **THEN** the operation reports failure and history is unchanged

#### Scenario: Invalid snapshot identifier

- **WHEN** an undo is requested with a path-like or unsupported identifier
- **THEN** the operation is rejected and no file is read or written

### Requirement: Restore integrity check

Before restoring, the system SHALL verify the stored configuration against the
snapshot's recorded SHA-256 hash when a hash is present. On mismatch or read
failure it SHALL abort the undo, leave the active configuration and history
unchanged, and report failure. Snapshots without a recorded hash SHALL remain
restorable.

#### Scenario: Tampered snapshot

- **WHEN** the stored configuration no longer matches its recorded hash
- **THEN** undo fails, the active file is unchanged, and no history entries are deleted

#### Scenario: Legacy snapshot without a hash

- **WHEN** the snapshot metadata has no `file_hash`
- **THEN** the restore proceeds using the stored configuration file

### Requirement: Unrecorded-change detection

The system SHALL compare the active include file against the newest snapshot and
report drift when their contents differ. It SHALL show a warning that the
configuration may have been edited manually and that the next change will record
a checkpoint.

#### Scenario: Active file diverges

- **WHEN** the active include file differs from the newest snapshot
- **THEN** the history page shows a drift warning

#### Scenario: Active file matches

- **WHEN** the active include file matches the newest snapshot
- **THEN** no drift warning is shown

### Requirement: Field-level configuration diff

The system SHALL compare two configurations and report added shares, removed
shares, and modified fields for shares present in both. Compared fields SHALL
include name, path, comment, read only, browseable, guest ok, valid users, write
list, and each additional option. Booleans SHALL be displayed as `yes` or `no`,
and a raw-content difference SHALL be reported even when no share field changed.

#### Scenario: Added and removed shares

- **WHEN** a share exists only in the newer configuration
- **THEN** it is reported as added, and a share present only in the older configuration is reported as removed

#### Scenario: Modified fields

- **WHEN** a share's path, comment, boolean flags, access lists, or additional options change
- **THEN** each changed field is reported with its before and after values

#### Scenario: Formatting-only change

- **WHEN** only comments or whitespace differ between two configurations
- **THEN** the diff reports a raw file change and no modified share fields

#### Scenario: Initial snapshot diff

- **WHEN** an entry has no older snapshot
- **THEN** all shares in that entry are reported as added

### Requirement: History page and undo confirmation

The WebUI SHALL display history entries with description, timestamp, change
count, hash prefix, and an expandable diff. It SHALL offer undo only when an
older entry exists, SHALL preview the restore diff in a confirmation dialog,
SHALL state how many entries will be removed, SHALL warn when unrecorded changes
would be overwritten, and SHALL reload Samba after a successful undo.

#### Scenario: Inspect an entry

- **WHEN** the administrator expands a history entry
- **THEN** the field-level diff and snapshot metadata are shown

#### Scenario: Undo confirmation

- **WHEN** the administrator chooses undo for an entry
- **THEN** a confirmation dialog previews the restore, shows the target timestamp, and states how many history entries will be removed

#### Scenario: Unrecorded changes warning

- **WHEN** the active configuration differs from the newest snapshot and undo is opened
- **THEN** the dialog warns that unrecorded changes will be overwritten

#### Scenario: Undo succeeds

- **WHEN** the administrator confirms a valid undo
- **THEN** the previous state is restored, history is trimmed, Samba is reloaded, and the page refreshes
