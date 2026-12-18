# samba-user-management Specification

## Purpose

Enables administrators to manage Samba user accounts through the WebUI without
shell access, covering account creation, password management, and account lifecycle.

## Requirements

### Requirement: List Samba users

The system SHALL list all Samba users known to the host by reading `pdbedit -L -v`, falling back to `pdbedit -L` when verbose output is unavailable. It SHALL show each username normalized to lowercase, account status (enabled or disabled), and group memberships, including membership through the user's primary group.

#### Scenario: Users exist

- **WHEN** the administrator opens the Users page
- **THEN** all Samba users are listed with their usernames and account status

#### Scenario: No users exist

- **WHEN** no Samba users have been created
- **THEN** the Users page shows an empty state with a prompt to add the first user

#### Scenario: Verbose output is unavailable

- **WHEN** `pdbedit -L -v` fails or returns no accounts
- **THEN** the system falls back to `pdbedit -L` and lists the accounts as enabled

#### Scenario: Primary group membership

- **WHEN** a Samba user's primary GID matches a known group
- **THEN** that group appears in the user's membership list even without an explicit group entry

### Requirement: Create Samba user

The system SHALL create a Samba user by normalizing the username to lowercase, validating it against `[a-z_][a-z0-9_.-]*` with a maximum of 32 characters, adding a no-login Unix account (`useradd -M -s /sbin/nologin`), and registering it with Samba (`smbpasswd -a -s`). Passwords SHALL be passed via stdin. The system SHALL reject conflicts with existing Unix or Samba accounts, and SHALL remove the new Unix account if Samba registration fails.

#### Scenario: Valid new user

- **WHEN** the administrator submits a new username and password
- **THEN** a nologin Unix account is created with lowercase username and the user is registered with Samba
- **AND** the user appears in the user list as enabled

#### Scenario: Username normalization

- **WHEN** the administrator submits an uppercase or mixed-case username (e.g. `Alice`)
- **THEN** the username is automatically normalized to lowercase (`alice`) before validation and creation

#### Scenario: Username already exists in /etc/passwd

- **WHEN** the submitted username matches a pre-existing Unix account
- **THEN** the system rejects the request and reports a conflict error
- **AND** no modification is made to any user account

#### Scenario: Username contains invalid characters

- **WHEN** the submitted username contains characters outside `[a-z0-9_.-]`, starts with a digit, dot, or hyphen, or exceeds 32 characters
- **THEN** the system rejects the request with a validation error before invoking any system command

#### Scenario: Samba registration fails

- **WHEN** `smbpasswd` fails after the Unix account is created
- **THEN** the system removes the new Unix account and reports the failure

#### Scenario: Password is required

- **WHEN** the administrator submits a blank password
- **THEN** the system rejects the request before invoking any system command

### Requirement: Change Samba password

The system SHALL update the Samba password for an existing user via `smbpasswd -s`, feeding the password via stdin with UTF-8 encoding. It SHALL NOT modify the Unix account password in `/etc/shadow`, and SHALL reload Samba after a successful change.

#### Scenario: Successful password change

- **WHEN** the administrator submits a new password for an existing user
- **THEN** the Samba password is updated
- **AND** the user can authenticate to Samba shares with the new password

#### Scenario: Password with special characters

- **WHEN** the administrator submits a password containing spaces, non-ASCII UTF-8 characters, or shell symbols
- **THEN** the password is transmitted securely via stdin and applied without shell-escaping errors

#### Scenario: User does not exist

- **WHEN** the target username is not a known Samba user
- **THEN** the system returns an error without modifying any account

### Requirement: Enable and disable Samba user

The system SHALL enable or disable a Samba user's ability to authenticate via SMB using `smbpasswd -e` (enable) and `smbpasswd -d` (disable), followed by signaling the Samba daemon to reload so updated state takes effect. It SHALL NOT alter the underlying Unix account.

#### Scenario: Disable active user

- **WHEN** the administrator disables an enabled user
- **THEN** the user can no longer authenticate to Samba shares
- **AND** the Unix account and Samba user record remain intact

#### Scenario: Enable disabled user

- **WHEN** the administrator enables a previously disabled user
- **THEN** the user can again authenticate to Samba shares using the existing password

### Requirement: Delete Samba user

The system SHALL remove a Samba user by checking share references, requiring a Samba account whose Unix shell is a nologin shell, removing the Samba account (`smbpasswd -x`), and removing the Unix account (`userdel`). It SHALL NOT delete any storage data and SHALL reload Samba after success. It SHALL refuse deletion if the user is referenced in any active share's `valid users` or `write list`.

#### Scenario: Delete unreferenced user

- **WHEN** the administrator confirms deletion of a user not referenced in any active share
- **THEN** the Samba account and nologin Unix account are removed
- **AND** the user no longer appears in the user list

#### Scenario: Refuse to delete user referenced in active shares

- **WHEN** the administrator attempts to delete a user that is listed in `valid users` or `write list` of one or more active shares (matching comma- or space-separated tokens case-insensitively)
- **THEN** the system rejects deletion, reports the conflicting share names, and makes no change to any account

#### Scenario: Refuse to delete non-Samba-managed user

- **WHEN** the target is a Samba account whose Unix shell is not a nologin shell (for example, an account created outside the WebUI)
- **THEN** the system refuses deletion and reports a protection error

#### Scenario: Target is not a Samba account

- **WHEN** the target username is not a Samba account
- **THEN** the system reports that the user no longer exists and changes nothing

### Requirement: Safe user operations under concurrency

The system SHALL validate that a target username exists (for update/delete) or is absent (for create) immediately before invoking any system command, and SHALL report a race-condition error if the state has changed since the page was loaded.

#### Scenario: User removed between list and delete

- **WHEN** another process deletes a user between the list fetch and the delete action
- **THEN** the system reports that the user no longer exists without crashing

### Requirement: User management is host profile only

Samba user management SHALL be available only when the WebUI runs with the `host` deployment profile. In the `docker` profile, user management SHALL NOT be exposed in the UI or routes, and the WebUI SHALL NOT run Samba user management commands.

#### Scenario: Host profile manages users

- **WHEN** the WebUI runs with the `host` profile and the required Samba tools are available
- **THEN** administrators can list, create, update, enable, disable, and delete Samba users through the WebUI

#### Scenario: Docker profile has no user management

- **WHEN** the WebUI runs with the `docker` profile
- **THEN** user management is unavailable and no user management command is executed

#### Scenario: Docker profile does not require identity tooling

- **WHEN** the WebUI starts with the `docker` profile
- **THEN** user management features remain unavailable without requiring `pdbedit`, `smbpasswd`, or `useradd` to be present
