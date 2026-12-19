import ast
from pathlib import Path
import tomllib
from types import SimpleNamespace

import pytest

from src.config import Settings
import src.main as main_module


def _settings_from_env(monkeypatch, value: str | None = None) -> Settings:
    """Build isolated settings without reading a local .env file."""
    monkeypatch.delenv("SAMBA_DEPLOYMENT_PROFILE", raising=False)
    if value is not None:
        monkeypatch.setenv("SAMBA_DEPLOYMENT_PROFILE", value)
    return Settings(_env_file=None)


# Test Case 01 - Settings Without a Profile Env Has No Deployment Profile Field
#
# Precondition:
# 1. Settings are built from explicit values without a local .env file.
def test_01_settings_unset_profile_env_has_no_deployment_profile_field_succeeds(monkeypatch):

    # Arrange
    # Build settings with the deployment profile environment variable unset
    loaded = _settings_from_env(monkeypatch)

    # Act
    # Inspect the declared model fields and loaded attributes
    field_names = Settings.model_fields

    # Assert
    # No deployment profile field or attribute exists
    assert "deployment_profile" not in field_names
    assert not hasattr(loaded, "deployment_profile")


# Test Case 02 - Settings With a Legacy Deployment Profile Env Value Is Ignored
#
# Precondition:
# 1. SAMBA_DEPLOYMENT_PROFILE is set to the parameterized value.
@pytest.mark.parametrize("value", ["docker", "invalid-profile"])
def test_02_settings_legacy_profile_env_value_ignored_succeeds(
    monkeypatch, value
):
    # Arrange
    # Build settings with the legacy environment variable set
    loaded = _settings_from_env(monkeypatch, value)

    # Act
    # Read the default webui port from the loaded settings
    port = loaded.webui_port

    # Assert
    # The legacy variable is ignored and no profile attribute exists
    assert port == 8080
    assert not hasattr(loaded, "deployment_profile")


# Test Case 03 - Parsed Storage Roots Parses CSV and JSON Values
#
# Precondition:
# 1. Settings are built from explicit values without a local .env file.
def test_03_parsed_storage_roots_csv_and_json_values_parsed_succeeds():

    # Arrange
    # Build two settings instances with CSV and JSON list values
    csv_settings = Settings(
        _env_file=None,
        allowed_storage_roots="/mnt/a, /mnt/b",
    )
    json_settings = Settings(
        _env_file=None,
        allowed_storage_roots='["/mnt/a", "/mnt/b"]',
    )

    # Act
    # Parse the configured storage roots for both formats
    csv_roots = csv_settings.parsed_storage_roots
    json_roots = json_settings.parsed_storage_roots

    # Assert
    # Both formats produce the same clean list of roots
    assert csv_roots == ["/mnt/a", "/mnt/b"]
    assert json_roots == ["/mnt/a", "/mnt/b"]


# Test Case 04 - Reject Non-POSIX Runtime
#
# Precondition:
# 1. The host reports a non-POSIX operating system name.
def test_04_ensure_supported_runtime_non_posix_os_rejected_fails(monkeypatch):

    # Arrange
    # Force the runtime OS name check to see a non-POSIX value
    monkeypatch.setattr("src.main.os.name", "nt")

    # Act
    # Run the runtime check and capture the raised error
    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    # Assert
    # The message points to Linux host installation and Docker deployment
    message = str(exc_info.value)
    assert "Linux host" in message
    assert "Docker" in message
    assert "Host install" in message


# Test Case 05 - Report All Missing Runtime Commands
#
# Precondition:
# 1. The host reports a POSIX operating system name.
# 2. None of the required Samba or account commands can be found.
def test_05_ensure_supported_runtime_missing_commands_all_reported_fails(monkeypatch):

    # Arrange
    # Simulate a POSIX host where every required binary lookup fails
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr("src.main.shutil.which", lambda _binary: None)

    # Act
    # Run the runtime check and capture the raised error
    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    # Assert
    # Every required command is listed in the missing-tool error message
    message = str(exc_info.value)
    for command in (
        "smbd",
        "testparm",
        "smbpasswd",
        "pdbedit",
        "useradd",
        "groupadd",
        "usermod",
        "gpasswd",
        "userdel",
        "groupdel",
    ):
        assert command in message


# Test Case 06 - Require the testparm Command
#
# Precondition:
# 1. The host reports a POSIX operating system name.
# 2. Every required command resolves except testparm.
def test_06_ensure_supported_runtime_missing_testparm_rejected_fails(monkeypatch):

    # Arrange
    # Resolve all binaries except testparm
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr(
        "src.main.shutil.which",
        lambda binary: None if binary == "testparm" else f"/usr/bin/{binary}",
    )

    # Act
    # Run the runtime check and capture the raised error
    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    # Assert
    # The error names testparm without reporting smbd as missing
    message = str(exc_info.value)
    assert "testparm" in message
    assert "smbd" not in message


# Test Case 07 - Require Account Management Tools
#
# Precondition:
# 1. The host reports a POSIX operating system name.
# 2. Every required command resolves except groupdel.
def test_07_ensure_supported_runtime_missing_account_tools_rejected_fails(monkeypatch):

    # Arrange
    # Resolve all binaries except groupdel
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr(
        "src.main.shutil.which",
        lambda binary: None if binary == "groupdel" else f"/usr/bin/{binary}",
    )

    # Act
    # Run the runtime check and capture the raised error
    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    # Assert
    # The error message identifies the missing groupdel tool
    assert "groupdel" in str(exc_info.value)


# Test Case 08 - Accept a Complete Runtime Toolset
#
# Precondition:
# 1. The host reports a POSIX operating system name.
# 2. Every required command resolves to an executable path.
def test_08_ensure_supported_runtime_full_toolset_accepted_succeeds(monkeypatch):

    # Arrange
    # Resolve every required binary on a POSIX host
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr("src.main.shutil.which", lambda binary: f"/usr/bin/{binary}")

    # Act
    # Run the runtime check with the full toolset available
    result = main_module.ensure_supported_runtime()

    # Assert
    # The successful check returns no value
    assert result is None


# Test Case 09 - Build Runtime Wires the Full Feature Set
#
# Precondition:
# 1. Runtime dependency classes are replaced with recording fakes.
def test_09_build_runtime_full_feature_set_wired_succeeds(monkeypatch):

    # Arrange
    # Provide fake runtime classes that record their constructor arguments
    created = {}

    class FakeBackupManager:
        """Record BackupManager constructor arguments."""

        def __init__(self, **kwargs):
            created["backup_manager"] = kwargs

    class FakeBackend:
        """Record LinuxHostSambaBackend constructor arguments."""

        def __init__(self, **kwargs):
            created["backend"] = kwargs

    class FakeStorageDirectoryManager:
        """Record StorageDirectoryManager constructor arguments."""

        def __init__(self, roots, backend=None):
            created["dir_manager"] = {"roots": roots, "backend": backend}

    class FakeUserBackend:
        """Record LinuxSambaUserBackend constructor arguments."""

        def __init__(self, samba_backend=None):
            created["user_backend"] = {"samba_backend": samba_backend}

    monkeypatch.setattr(main_module, "BackupManager", FakeBackupManager)
    monkeypatch.setattr(main_module, "LinuxHostSambaBackend", FakeBackend)
    monkeypatch.setattr(
        main_module,
        "StorageDirectoryManager",
        FakeStorageDirectoryManager,
    )
    monkeypatch.setattr(main_module, "LinuxSambaUserBackend", FakeUserBackend)

    # Act
    # Build the runtime with the fake dependency classes
    backup_manager, backend, dir_manager, user_backend = main_module.build_runtime()

    # Assert
    # All runtime components are constructed and wired to one backend
    assert isinstance(backup_manager, FakeBackupManager)
    assert isinstance(backend, FakeBackend)
    assert set(created["backend"]) == {
        "include_conf_path",
        "pid_file",
        "backup_manager",
    }
    assert created["dir_manager"]["backend"] is backend
    assert isinstance(user_backend, FakeUserBackend)
    assert created["user_backend"]["samba_backend"] is backend


# Test Case 10 - Register Routes Registers All Pages
#
# Precondition:
# 1. Page registration and page factories are replaced with recording stubs.
def test_10_register_routes_all_pages_registered_succeeds(monkeypatch):

    # Arrange
    # Install UI page and factory recorders plus opaque runtime objects
    registered = {}
    factory_calls = {}

    def fake_page(path):
        """Register a page handler under the given route path."""

        def decorator(fn):
            """Record the route handler and return it unchanged."""
            registered[path] = fn
            return fn

        return decorator

    def record(name):
        """Build a page factory stub that records its call arguments."""

        def fake_factory(*args):
            """Record one page factory invocation."""
            factory_calls.setdefault(name, []).append(args)

        return fake_factory

    monkeypatch.setattr(main_module.ui, "page", fake_page)
    monkeypatch.setattr(main_module, "create_dashboard_page", record("dashboard"))
    monkeypatch.setattr(main_module, "create_shares_page", record("shares"))
    monkeypatch.setattr(main_module, "create_users_page", record("users"))

    backend = object()
    dir_manager = object()
    user_backend = object()
    backup_manager = object()

    # Act
    # Register all routes for the application
    main_module.register_routes(backend, dir_manager, user_backend, backup_manager)

    # Assert
    # The expected page paths are registered
    assert set(registered) == {
        "/login",
        "/",
        "/shares",
        "/storage",
        "/users",
        "/backups",
    }

    # Act
    # Invoke the dashboard, shares, and users page handlers
    registered["/"]()
    registered["/shares"]()
    registered["/users"]()

    # Assert
    # Each page factory receives the wired runtime dependencies
    assert factory_calls["dashboard"] == [(backend,)]
    assert factory_calls["shares"] == [(backend, dir_manager, user_backend)]
    assert factory_calls["users"] == [(user_backend, backend)]


# Test Case 11 - Main Wires Server Without a Deployment Profile
#
# Precondition:
# 1. Settings and startup steps are replaced with event recorders.
def test_11_main_server_without_profile_started_succeeds(monkeypatch):

    # Arrange
    # Replace settings and startup steps with event recorders
    events = []
    settings_stub = SimpleNamespace(
        webui_host="127.0.0.1",
        webui_port=9090,
        webui_secret_key="test-secret",
        webui_auto_reload=False,
    )

    def fake_ensure_supported_runtime():
        """Record the runtime support check."""
        events.append(("runtime",))

    def fake_build_runtime():
        """Record runtime construction and return placeholder components."""
        events.append(("build",))
        return ("backup", "backend", "dir", "user")

    def fake_register_routes(*args):
        """Record the route registration arguments."""
        events.append(("routes", args))

    def fake_configure_shared_css():
        """Record shared CSS configuration."""
        events.append(("css",))

    def fake_run(**kwargs):
        """Record the UI server options."""
        events.append(("run", kwargs))

    monkeypatch.setattr(main_module, "settings", settings_stub)
    monkeypatch.setattr(
        main_module,
        "ensure_supported_runtime",
        fake_ensure_supported_runtime,
    )
    monkeypatch.setattr(main_module, "build_runtime", fake_build_runtime)
    monkeypatch.setattr(main_module, "register_routes", fake_register_routes)
    monkeypatch.setattr(
        main_module,
        "_configure_shared_css",
        fake_configure_shared_css,
    )
    monkeypatch.setattr(main_module.ui, "run", fake_run)

    # Act
    # Start the application entry point
    main_module.main()

    # Assert
    # Startup runs the checks, wiring, routes, CSS, and configured UI server
    assert ("runtime",) in events
    assert ("build",) in events
    assert ("routes", ("backend", "dir", "user", "backup")) in events
    run_event = next(event for event in events if event[0] == "run")
    assert run_event[1]["host"] == "127.0.0.1"
    assert run_event[1]["port"] == 9090
    assert run_event[1]["storage_secret"] == "test-secret"
    assert run_event[1]["reload"] is False


# Test Case 12 - Console Script Entrypoint Resolves to Main
#
# Precondition:
# 1. pyproject.toml declares the samba-nice-webui console script.
# 2. src/main.py defines a top-level main function.
def test_12_console_script_entrypoint_pyproject_target_resolves_to_main_succeeds() -> None:

    # Arrange
    # Locate the repository root and read the pyproject data
    repo_root = Path(__file__).resolve().parents[2]
    pyproject_path = repo_root / "pyproject.toml"
    with pyproject_path.open("rb") as f:
        pyproject_data = tomllib.load(f)

    # Act
    # Read the declared console script target
    scripts = pyproject_data.get("project", {}).get("scripts", {})

    # Assert
    # The console script exists and points at src.main:main
    assert "samba-nice-webui" in scripts
    entrypoint = scripts["samba-nice-webui"]
    assert entrypoint == "src.main:main"
    module_name, func_name = entrypoint.split(":")
    assert module_name == "src.main"
    assert func_name == "main"

    # Act
    # Parse src/main.py and collect top-level function definitions
    main_py_path = repo_root / "src" / "main.py"
    tree = ast.parse(main_py_path.read_text(encoding="utf-8"))
    top_level_functions = [
        node.name for node in tree.body if isinstance(node, ast.FunctionDef)
    ]

    # Assert
    # The entrypoint function exists at the top level of the module
    assert func_name in top_level_functions
