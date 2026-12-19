from src.config import Settings


def _settings_from_env(monkeypatch, value: str | None = None) -> Settings:
    """
    Build isolated settings without reading a local .env file.
    """
    monkeypatch.delenv("SAMBA_DEPLOYMENT_PROFILE", raising=False)
    if value is not None:
        monkeypatch.setenv("SAMBA_DEPLOYMENT_PROFILE", value)
    return Settings(_env_file=None)


def test_settings_has_no_deployment_profile_field(monkeypatch):
    loaded = _settings_from_env(monkeypatch)

    assert "deployment_profile" not in Settings.model_fields
    assert not hasattr(loaded, "deployment_profile")


def test_legacy_deployment_profile_environment_value_is_ignored(monkeypatch):
    loaded = _settings_from_env(monkeypatch, "docker")

    assert loaded.webui_port == 8080
    assert not hasattr(loaded, "deployment_profile")


def test_legacy_invalid_deployment_profile_environment_value_is_ignored(monkeypatch):
    loaded = _settings_from_env(monkeypatch, "invalid-profile")

    assert loaded.webui_port == 8080
    assert not hasattr(loaded, "deployment_profile")
