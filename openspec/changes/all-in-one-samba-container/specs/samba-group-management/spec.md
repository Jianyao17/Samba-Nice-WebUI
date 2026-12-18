# Spec Delta

## MODIFIED Requirements

### Requirement: List groups

The system SHALL list every Unix group in the local environment whose GID is 1000
or above, showing the group name normalized to lowercase, GID, and member list.
Membership SHALL include explicit group members and Samba users whose primary
GID is that group. Groups with a GID below 1000 SHALL always be hidden, even when
they contain Samba users.

#### Scenario: Groups exist

- **WHEN** the administrator opens the Groups section of the Users page
- **THEN** every group with GID 1000 or above is listed with its name and members

#### Scenario: Newly created group without members

- **WHEN** a group was created through the WebUI and has no members yet
- **THEN** the group is still listed so members can be assigned to it

#### Scenario: System groups are hidden

- **WHEN** the local environment has distribution-managed groups such as `sudo`, `users`, or `www-data` with a GID below 1000
- **THEN** those groups do not appear in the Groups section

#### Scenario: No groups exist

- **WHEN** no groups with GID 1000 or above exist
- **THEN** an empty state with a prompt to add the first group is shown

#### Scenario: Primary group members are included

- **WHEN** a Samba user's primary GID matches a listed group
- **THEN** the user appears in that group's member list even without an explicit entry

## ADDED Requirements

### Requirement: Group management in every deployment

Samba group management SHALL be available in every supported installation. The
WebUI SHALL expose group operations and SHALL invoke Unix group commands against
the local group database.

#### Scenario: Host install manages groups

- **WHEN** the WebUI runs as a Host install
- **THEN** administrators can list, create, update membership of, and delete eligible groups through the WebUI

#### Scenario: Docker container manages groups

- **WHEN** the WebUI runs in the all-in-one Docker container
- **THEN** administrators can manage groups against the container's own group database

## REMOVED Requirements

### Requirement: Group management is host profile only

**Reason**: Deployment profiles are removed and the all-in-one container now owns
its own Unix account and group databases.

**Migration**: No action; manage groups through the WebUI in either supported
installation.
