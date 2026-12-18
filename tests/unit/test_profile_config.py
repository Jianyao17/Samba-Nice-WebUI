import pytest
from pydantic import ValidationError

from src.config import Settings
from src.core.deployment import (
    DeploymentProfile,
    ProfileCapabilities,
    capabilities_for,
)


def _settings_from_env(monkeypatch, value: str | None = None) -> Settings:
    """
    Build isolated settings without reading a local .env file.
    """
    monkeypatch.delenv("SAMBA_DEPLOYMENT_PROFILE", raising=False)
    if value is not None:
        monkeypatch.setenv("SAMBA_DEPLOYMENT_PROFILE", value)
    return Settings(_env_file=None)


def test_deployment_profile_defaults_to_host(monkeypatch):
    loaded = _settings_from_env(monkeypatch)

    assert loaded.deployment_profile is DeploymentProfile.HOST


def test_deployment_profile_accepts_docker(monkeypatch):
    loaded = _settings_from_env(monkeypatch, "docker")

    assert loaded.deployment_profile is DeploymentProfile.DOCKER


def test_deployment_profile_rejects_invalid_value(monkeypatch):
    with pytest.raises(ValidationError) as exc_info:
        _settings_from_env(monkeypatch, "invalid-profile")

    assert "invalid-profile" in str(exc_info.value)


def test_profile_capabilities_match_profile():
    host = capabilities_for(DeploymentProfile.HOST)
    docker = capabilities_for(DeploymentProfile.DOCKER)

    assert isinstance(host, ProfileCapabilities)
    assert host.user_management is True
    assert host.daemon_control is True
    assert host.config_writer_only is False

    assert docker.user_management is False
    assert docker.daemon_control is False
    assert docker.config_writer_only is True
