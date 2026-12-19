# Spec Delta

## ADDED Requirements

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
