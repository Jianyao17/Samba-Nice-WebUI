# storage-explorer Specification

## Purpose

Define how the WebUI confines filesystem browsing and folder management to administrator-approved storage roots.

## Requirements

### Requirement: Allowed storage roots

The WebUI SHALL operate on storage only inside configured allowed roots. Each root SHALL be trimmed, expanded, resolved to a canonical absolute path, deduplicated in order, and created when missing. A configuration with no usable root SHALL be rejected at startup.

#### Scenario: Roots are normalized and deduplicated

- **WHEN** the configured roots contain blank entries, repeated paths, and paths with surrounding whitespace
- **THEN** blank entries are ignored and each distinct root appears once in its canonical absolute form

#### Scenario: Missing root is created

- **WHEN** a configured root does not exist
- **THEN** the WebUI creates it before serving the Storage page

#### Scenario: No usable root

- **WHEN** every configured root is blank or the list is empty
- **THEN** startup fails with a clear configuration error instead of running without a storage boundary

### Requirement: Path confinement

Every storage request SHALL resolve to a canonical path and SHALL be rejected when the result is outside all allowed roots. Traversal sequences and symbolic links that resolve outside the roots SHALL NOT be used to read or modify anything.

#### Scenario: Traversal is rejected

- **WHEN** a request targets a path containing `..` that resolves outside the allowed roots
- **THEN** the request fails with a permission error and no filesystem change occurs

#### Scenario: Symlink escape is rejected

- **WHEN** a path inside a root is a symbolic link whose target is outside every allowed root
- **THEN** browsing or modifying that target is denied

#### Scenario: Valid descendant is accepted

- **WHEN** a request targets a root itself or a path below it that resolves inside the same root
- **THEN** the request is allowed

### Requirement: Independent root browsers

The Storage page SHALL render one independent browser per allowed root. Each browser SHALL keep its own current directory and view mode, and navigation in one browser SHALL NOT affect another. A browser SHALL NOT navigate above its own root.

#### Scenario: Separate roots stay independent

- **WHEN** the user navigates into a subfolder of one root
- **THEN** every other root browser keeps its own current directory

#### Scenario: Parent navigation stops at the root

- **WHEN** a browser is showing its root
- **THEN** it offers no action that navigates to the parent of that root

### Requirement: Directory browsing

A browser SHALL list folders and files with name, type, and size, SHALL identify folders, and SHALL offer an up-to-parent action while the parent remains inside the root. An unreadable or missing directory SHALL produce an empty listing or a visible error instead of exposing another path.

#### Scenario: Directory contents are shown

- **WHEN** a browser opens a readable directory
- **THEN** it lists the direct children with folders distinguished from files and files showing their size

#### Scenario: Unreadable entry is skipped

- **WHEN** an entry inside a readable directory cannot be inspected because of permissions or a filesystem error
- **THEN** that entry is omitted while the remaining entries are still listed

#### Scenario: Missing directory

- **WHEN** the current directory no longer exists
- **THEN** the browser shows an empty listing or an error and does not fall back to a different root

### Requirement: List and icon views

Each browser SHALL offer list and icon views over the same directory and SHALL preserve the current directory when the view changes. An empty directory SHALL be visibly indicated in both views, and the list view SHALL show an empty-state message even when an up-to-parent row is present.

#### Scenario: Switching views preserves location

- **WHEN** the user switches between list and icon views
- **THEN** the browser stays in the same directory and shows the same entries

#### Scenario: Empty root

- **WHEN** the current directory is the root and has no entries
- **THEN** both views show an empty-state message

#### Scenario: Empty subdirectory

- **WHEN** a non-root directory has no entries
- **THEN** the list view shows an empty-state message and the icon view shows only the up-to-parent tile

### Requirement: Folder creation

The explorer SHALL create a folder inside the current directory after validating the resulting path against the allowed roots. Creation outside the roots SHALL be rejected with a visible error and SHALL leave the filesystem unchanged.

#### Scenario: Folder is created

- **WHEN** the user submits a non-empty name for a new folder inside the current directory
- **THEN** the folder is created and the browser refreshes to show it

#### Scenario: Creation escapes the root

- **WHEN** the submitted name produces a path outside the allowed roots
- **THEN** creation is rejected with a visible error and nothing is written

### Requirement: Rename

The explorer SHALL rename a file or folder within its current parent after validating both source and destination. It SHALL reject an empty name, a name containing `/`, `\`, or `..`, an existing destination, a root directory, and an actively shared folder.

#### Scenario: Item is renamed

- **WHEN** the user renames an item to a valid unused name inside the same root
- **THEN** the item is renamed and the browser refreshes

#### Scenario: Invalid name is rejected

- **WHEN** the new name is blank or contains a path separator or `..`
- **THEN** the rename is rejected with a visible error and the item keeps its name

#### Scenario: Destination already exists

- **WHEN** an item with the requested name already exists in the same directory
- **THEN** the rename is rejected and neither item changes

#### Scenario: Protected item cannot be renamed

- **WHEN** the target is an allowed root or an actively shared folder
- **THEN** the rename is rejected and the item remains in place

### Requirement: Delete protection

The explorer SHALL delete a file or folder only when the target is inside an allowed root, is not a root itself, is not an actively shared folder or an ancestor of one, and, for a folder, contains no regular file at any depth. A protected target SHALL remain unchanged and the user SHALL see the reason.

#### Scenario: Root cannot be deleted

- **WHEN** the user attempts to delete an allowed root
- **THEN** the deletion is rejected and the root remains

#### Scenario: Shared folder and its ancestors are protected

- **WHEN** a folder is the target of an active share, or contains a folder that is the target of one
- **THEN** deleting either the shared folder or its ancestor is rejected

#### Scenario: Folder with files at any depth is protected

- **WHEN** a folder contains a regular file directly or inside a nested subfolder
- **THEN** deletion is rejected and the folder tree remains

#### Scenario: Empty folder tree is deleted

- **WHEN** a folder contains only empty subfolders and no regular file at any depth
- **THEN** the folder and its empty subfolders are deleted

#### Scenario: File is deleted

- **WHEN** the target is a file inside an allowed root that is not protected by a share
- **THEN** the file is deleted

### Requirement: Shared folder awareness

The explorer SHALL mark folders that are the target of an active Samba share so the user can see why rename and delete are blocked. Share paths that cannot be resolved SHALL be ignored.

#### Scenario: Shared folder is marked

- **WHEN** a listed folder is the target path of an active share
- **THEN** the folder is marked with that share name in both views

#### Scenario: Unresolvable share path is ignored

- **WHEN** a configured share path cannot be resolved
- **THEN** it does not mark any folder and does not block unrelated operations

### Requirement: Stale paths

When a requested item no longer exists, rename and delete SHALL fail without modifying the filesystem, and browsing a missing directory SHALL show no entries or an error rather than falling back to another root.

#### Scenario: Rename of a missing item

- **WHEN** the user attempts to rename an item that has already been removed
- **THEN** the operation fails with a not-found error and nothing is created

#### Scenario: Delete of a missing item

- **WHEN** the user attempts to delete an item that has already been removed
- **THEN** the operation fails with a not-found error and nothing else is removed
