# Spec Delta

## ADDED Requirements

### Requirement: Group management is host profile only

Samba group management SHALL be available only when the WebUI runs with the `host` deployment profile. In the `docker` profile, group management SHALL NOT be exposed in the UI or routes, and the WebUI SHALL NOT run group management commands.

#### Scenario: Host profile manages groups

- **WHEN** the WebUI runs with the `host` profile and the required system tools are available
- **THEN** administrators can list, create, update membership of, and delete eligible groups through the WebUI

#### Scenario: Docker profile has no group management

- **WHEN** the WebUI runs with the `docker` profile
- **THEN** group management is unavailable and no group management command is executed

#### Scenario: Docker profile does not require group tooling

- **WHEN** the WebUI starts with the `docker` profile
- **THEN** group management features remain unavailable without requiring `groupadd` or identity files to be present
