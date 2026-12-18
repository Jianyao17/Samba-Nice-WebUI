from types import SimpleNamespace

import pytest

import src.main as main_module
from src.core.deployment import DeploymentProfile, capabilities_for


def test_ensure_supported_runtime_requires_posix(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "nt")

    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    assert "Linux host" in str(exc_info.value)


def test_ensure_supported_runtime_requires_testparm(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr("src.main.shutil.which", lambda _binary: None)

    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    assert "testparm" in str(exc_info.value)


def test_ensure_supported_runtime_accepts_linux_with_testparm(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr("src.main.shutil.which", lambda _binary: "/usr/bin/testparm")

    assert main_module.ensure_supported_runtime() is None


def test_host_profile_wires_user_backend_and_binary_checks(monkeypatch):
    created = {}
    which_calls = []

    class FakeBackupManager:
        def __init__(self, **kwargs):
            created["backup_manager"] = kwargs

    class FakeBackend:
        def __init__(self, **kwargs):
            created["backend"] = kwargs
            self.capabilities = kwargs.get("capabilities")

    class FakeStorageDirectoryManager:
        def __init__(self, roots, backend=None):
            created["dir_manager"] = {"roots": roots, "backend": backend}

    class FakeUserBackend:
        def __init__(self, samba_backend=None):
            created["user_backend"] = {"samba_backend": samba_backend}

    def fake_which(binary):
        which_calls.append(binary)
        return f"/usr/bin/{binary}"

    monkeypatch.setattr(main_module, "BackupManager", FakeBackupManager)
    monkeypatch.setattr(main_module, "LinuxHostSambaBackend", FakeBackend)
    monkeypatch.setattr(
        main_module,
        "StorageDirectoryManager",
        FakeStorageDirectoryManager,
    )
    monkeypatch.setattr(main_module, "LinuxSambaUserBackend", FakeUserBackend)
    monkeypatch.setattr(main_module.shutil, "which", fake_which)

    capabilities = capabilities_for(DeploymentProfile.HOST)
    backup_manager, backend, dir_manager, user_backend = main_module.build_runtime(
        capabilities
    )

    assert isinstance(backup_manager, FakeBackupManager)
    assert isinstance(backend, FakeBackend)
    assert created["backend"]["capabilities"] is capabilities
    assert created["dir_manager"]["backend"] is backend
    assert isinstance(user_backend, FakeUserBackend)
    assert created["user_backend"]["samba_backend"] is backend
    assert which_calls == ["smbpasswd", "pdbedit", "useradd", "groupadd"]


def test_docker_profile_skips_user_backend_and_binary_checks(monkeypatch):
    created = {}

    class FakeBackupManager:
        def __init__(self, **kwargs):
            pass

    class FakeBackend:
        def __init__(self, **kwargs):
            created["backend"] = kwargs
            self.capabilities = kwargs.get("capabilities")

    class FakeStorageDirectoryManager:
        def __init__(self, roots, backend=None):
            pass

    def forbidden_which(binary):
        raise AssertionError(f"shutil.which must not be called for {binary}")

    def forbidden_user_backend(*args, **kwargs):
        raise AssertionError("user backend must not be constructed")

    monkeypatch.setattr(main_module, "BackupManager", FakeBackupManager)
    monkeypatch.setattr(main_module, "LinuxHostSambaBackend", FakeBackend)
    monkeypatch.setattr(
        main_module,
        "StorageDirectoryManager",
        FakeStorageDirectoryManager,
    )
    monkeypatch.setattr(main_module, "LinuxSambaUserBackend", forbidden_user_backend)
    monkeypatch.setattr(main_module.shutil, "which", forbidden_which)

    capabilities = capabilities_for(DeploymentProfile.DOCKER)
    _, backend, _, user_backend = main_module.build_runtime(capabilities)

    assert created["backend"]["capabilities"] is capabilities
    assert user_backend is None


def test_host_routes_register_users_and_pass_capabilities(monkeypatch):
    registered = {}
    factory_calls = {}

    def fake_page(path):
        def decorator(fn):
            registered[path] = fn
            return fn

        return decorator

    def fake_dashboard(*args):
        factory_calls.setdefault("dashboard", []).append(args)

    def fake_shares(*args):
        factory_calls.setdefault("shares", []).append(args)

    def fake_users(*args):
        factory_calls.setdefault("users", []).append(args)

    monkeypatch.setattr(main_module.ui, "page", fake_page)
    monkeypatch.setattr(main_module, "create_dashboard_page", fake_dashboard)
    monkeypatch.setattr(main_module, "create_shares_page", fake_shares)
    monkeypatch.setattr(main_module, "create_users_page", fake_users)

    backend = object()
    dir_manager = object()
    user_backend = object()
    backup_manager = object()
    capabilities = capabilities_for(DeploymentProfile.HOST)

    main_module.register_routes(
        backend,
        dir_manager,
        user_backend,
        backup_manager,
        capabilities,
    )

    assert set(registered) == {
        "/login",
        "/",
        "/shares",
        "/storage",
        "/users",
        "/backups",
    }

    registered["/"]()
    registered["/shares"]()
    registered["/users"]()

    assert factory_calls["dashboard"] == [(backend, capabilities)]
    assert factory_calls["shares"] == [
        (backend, dir_manager, user_backend, capabilities)
    ]
    assert factory_calls["users"] == [(user_backend, backend)]


def test_docker_routes_omit_users_and_pass_capabilities(monkeypatch):
    registered = {}
    factory_calls = {}

    def fake_page(path):
        def decorator(fn):
            registered[path] = fn
            return fn

        return decorator

    def fake_dashboard(*args):
        factory_calls.setdefault("dashboard", []).append(args)

    def fake_shares(*args):
        factory_calls.setdefault("shares", []).append(args)

    monkeypatch.setattr(main_module.ui, "page", fake_page)
    monkeypatch.setattr(main_module, "create_dashboard_page", fake_dashboard)
    monkeypatch.setattr(main_module, "create_shares_page", fake_shares)

    backend = object()
    dir_manager = object()
    backup_manager = object()
    capabilities = capabilities_for(DeploymentProfile.DOCKER)

    main_module.register_routes(
        backend,
        dir_manager,
        None,
        backup_manager,
        capabilities,
    )

    assert set(registered) == {"/login", "/", "/shares", "/storage", "/backups"}
    assert "/users" not in registered

    registered["/"]()
    registered["/shares"]()

    assert factory_calls["dashboard"] == [(backend, capabilities)]
    assert factory_calls["shares"] == [(backend, dir_manager, None, capabilities)]


def test_main_resolves_profile_once_and_wires_server(monkeypatch):
    events = []
    capabilities = capabilities_for(DeploymentProfile.DOCKER)
    settings_stub = SimpleNamespace(
        deployment_profile=DeploymentProfile.DOCKER,
        webui_host="127.0.0.1",
        webui_port=9090,
        webui_secret_key="test-secret",
        webui_auto_reload=False,
    )

    def fake_ensure_supported_runtime():
        events.append(("runtime",))

    def fake_capabilities_for(profile):
        events.append(("capabilities", profile))
        return capabilities

    def fake_build_runtime(passed_capabilities):
        events.append(("build", passed_capabilities))
        return ("backup", "backend", "dir", "user")

    def fake_register_routes(*args):
        events.append(("routes", args))

    def fake_configure_shared_css():
        events.append(("css",))

    def fake_run(**kwargs):
        events.append(("run", kwargs))

    monkeypatch.setattr(main_module, "settings", settings_stub)
    monkeypatch.setattr(
        main_module,
        "ensure_supported_runtime",
        fake_ensure_supported_runtime,
    )
    monkeypatch.setattr(main_module, "capabilities_for", fake_capabilities_for)
    monkeypatch.setattr(main_module, "build_runtime", fake_build_runtime)
    monkeypatch.setattr(main_module, "register_routes", fake_register_routes)
    monkeypatch.setattr(
        main_module,
        "_configure_shared_css",
        fake_configure_shared_css,
    )
    monkeypatch.setattr(main_module.ui, "run", fake_run)

    main_module.main()

    capability_events = [event for event in events if event[0] == "capabilities"]
    assert capability_events == [("capabilities", DeploymentProfile.DOCKER)]
    assert ("runtime",) in events
    assert ("build", capabilities) in events
    assert (
        "routes",
        ("backend", "dir", "user", "backup", capabilities),
    ) in events
    run_event = next(event for event in events if event[0] == "run")
    assert run_event[1]["host"] == "127.0.0.1"
    assert run_event[1]["port"] == 9090
    assert run_event[1]["storage_secret"] == "test-secret"
    assert run_event[1]["reload"] is False
