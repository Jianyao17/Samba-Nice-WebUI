# Spec Delta

## ADDED Requirements

### Requirement: Deployment profile setting

The WebUI SHALL read `SAMBA_DEPLOYMENT_PROFILE` from the environment or `.env`
file. Accepted values SHALL be `host` and `docker`, with `host` as the default
when the setting is absent. A value outside those two options SHALL stop startup
with a configuration error naming the invalid value.

#### Scenario: Default profile

- **WHEN** `SAMBA_DEPLOYMENT_PROFILE` is not configured
- **THEN** the WebUI starts with the `host` profile

#### Scenario: Docker profile selected

- **WHEN** `SAMBA_DEPLOYMENT_PROFILE=docker` is configured
- **THEN** the WebUI starts with the `docker` profile and its reduced feature set

#### Scenario: Invalid profile rejected

- **WHEN** `SAMBA_DEPLOYMENT_PROFILE` contains a value other than `host` or `docker`
- **THEN** startup fails with a configuration error that names the invalid value
