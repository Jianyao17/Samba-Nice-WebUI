# Spec Delta

## MODIFIED Requirements

### Requirement: List Samba users

The system SHALL list all Samba users known to the local Samba installation by
reading `pdbedit -L -v`, falling back to `pdbedit -L` when verbose output is
unavailable. It SHALL show each username normalized to lowercase, account status
(enabled or disabled), and group memberships, including membership through the
user's primary group.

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

## ADDED Requirements

### Requirement: User management in every deployment

Samba user management SHALL be available in every supported installation. The
WebUI SHALL always expose the Users route and SHALL invoke Samba and Unix account
commands for user operations against the local Samba instance and account
database.

#### Scenario: Host install manages users

- **WHEN** the WebUI runs as a Host install
- **THEN** administrators can list, create, update, enable, disable, and delete Samba users through the WebUI

#### Scenario: Docker container manages users

- **WHEN** the WebUI runs in the all-in-one Docker container
- **THEN** administrators can manage Samba users against the container's own identity database and password store

#### Scenario: Users route is available

- **WHEN** the WebUI renders navigation
- **THEN** the Users entry is present in every supported deployment

## REMOVED Requirements

### Requirement: User management is host profile only

**Reason**: Deployment profiles are removed and the all-in-one container now owns
its own Samba daemon and Unix account database.

**Migration**: No action; manage users through the WebUI in either supported
installation.
