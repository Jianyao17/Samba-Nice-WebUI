# webui-authentication Specification

## Purpose

Protect every management page behind a single administrator login whose credentials come from the runtime configuration.

## Requirements

### Requirement: Environment-backed administrator credentials

The WebUI SHALL authenticate exactly one administrator account. The username and password SHALL come from `WEBUI_ADMIN_USER` and `WEBUI_ADMIN_PASSWORD`, and a change SHALL take effect only after the service restarts. There SHALL be no user database, registration, or additional accounts.

#### Scenario: Configured credentials are accepted

- **WHEN** the user submits the configured username and password
- **THEN** the login succeeds

#### Scenario: Credential change requires restart

- **WHEN** the environment file changes while the service is running
- **THEN** the running process keeps accepting the credentials loaded at startup until it restarts

#### Scenario: No alternate account

- **WHEN** the user submits any username other than the configured administrator
- **THEN** the login fails even if the password is correct

### Requirement: Constant-time credential verification

The WebUI SHALL compare the submitted username and password with the configured values using a constant-time comparison after trimming surrounding whitespace. Both fields SHALL be compared even when the username is already wrong.

#### Scenario: Correct credentials match

- **WHEN** the submitted username and password equal the configured values
- **THEN** verification succeeds

#### Scenario: Either field is wrong

- **WHEN** the username or the password differs from the configured value
- **THEN** verification fails

### Requirement: Login page

The WebUI SHALL serve a login page at `/login` that is reachable without an authenticated session. The form SHALL accept a username and password and SHALL allow submission with the button or the Enter key. A failed attempt SHALL show a generic invalid-credentials message without revealing which field was wrong.

#### Scenario: Login page is public

- **WHEN** an unauthenticated client opens `/login`
- **THEN** the login form is rendered instead of a redirect

#### Scenario: Failed login

- **WHEN** the submitted credentials do not match
- **THEN** the page shows a generic invalid-credentials message and no session is created

#### Scenario: Successful login

- **WHEN** the submitted credentials match
- **THEN** the client is sent to the dashboard and the session is marked authenticated

### Requirement: Session state

A successful login SHALL set an authenticated flag in the signed per-user session. The server SHALL be started with a configured session secret so the session survives application restarts and cannot be forged by a client.

#### Scenario: Session persists across pages

- **WHEN** an authenticated user opens another management page
- **THEN** the session remains authenticated without a second login

#### Scenario: Session survives restart

- **WHEN** the service restarts with the same session secret
- **THEN** an existing authenticated session is still accepted

#### Scenario: Session is signed

- **WHEN** a client tampers with its stored session data
- **THEN** the server rejects the session and requires a new login

### Requirement: Authentication guard

Every management page SHALL require an authenticated session. An unauthenticated request to any page other than `/login` SHALL be redirected to `/login`, and the protected page content SHALL NOT be rendered.

#### Scenario: Unauthenticated page request

- **WHEN** an unauthenticated client opens the dashboard, shares, storage, users, or history page
- **THEN** the client is redirected to `/login` and the management content is not shown

#### Scenario: Guard covers new pages

- **WHEN** a management page is added to the application
- **THEN** it uses the shared page layout so the same authentication check applies

### Requirement: Logout

The WebUI SHALL provide a logout action on authenticated pages. Logout SHALL clear the authenticated session flag and send the client to `/login`.

#### Scenario: Logout ends the session

- **WHEN** an authenticated user activates logout
- **THEN** the session is no longer authenticated and the login page is shown

#### Scenario: Back navigation after logout

- **WHEN** a logged-out user returns to a management page
- **THEN** the authentication guard redirects to `/login`

### Requirement: Unauthenticated access has no side effects

Requests without a valid session SHALL NOT read or change Samba configuration, storage, users, groups, or backups. The login page SHALL be the only page that renders without authentication.

#### Scenario: Unauthenticated request changes nothing

- **WHEN** an unauthenticated client requests a management page
- **THEN** no share, storage, user, group, or backup operation is performed
