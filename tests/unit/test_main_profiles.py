from types import SimpleNamespace

import pytest

import src.main as main_module


def test_ensure_supported_runtime_requires_posix(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "nt")

    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    message = str(exc_info.value)
    assert "Linux host" in message
    assert "Docker" in message
    assert "Host install" in message


def test_ensure_supported_runtime_reports_all_missing_commands(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr("src.main.shutil.which", lambda _binary: None)

    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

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


def test_ensure_supported_runtime_requires_testparm(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr(
        "src.main.shutil.which",
        lambda binary: None if binary == "testparm" else f"/usr/bin/{binary}",
    )

    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    message = str(exc_info.value)
    assert "testparm" in message
    assert "smbd" not in message


def test_ensure_supported_runtime_requires_account_tools(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr(
        "src.main.shutil.which",
        lambda binary: None if binary == "groupdel" else f"/usr/bin/{binary}",
    )

    with pytest.raises(RuntimeError) as exc_info:
        main_module.ensure_supported_runtime()

    assert "groupdel" in str(exc_info.value)


def test_ensure_supported_runtime_accepts_full_toolset(monkeypatch):
    monkeypatch.setattr("src.main.os.name", "posix")
    monkeypatch.setattr("src.main.shutil.which", lambda binary: f"/usr/bin/{binary}")

    assert main_module.ensure_supported_runtime() is None


def test_build_runtime_always_wires_full_feature_set(monkeypatch):
    created = {}

    class FakeBackupManager:
        def __init__(self, **kwargs):
            created["backup_manager"] = kwargs

    class FakeBackend:
        def __init__(self, **kwargs):
            created["backend"] = kwargs

    class FakeStorageDirectoryManager:
        def __init__(self, roots, backend=None):
            created["dir_manager"] = {"roots": roots, "backend": backend}

    class FakeUserBackend:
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

    backup_manager, backend, dir_manager, user_backend = main_module.build_runtime()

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


def test_register_routes_always_registers_all_pages(monkeypatch):
    registered = {}
    factory_calls = {}

    def fake_page(path):
        def decorator(fn):
            registered[path] = fn
            return fn

        return decorator

    def record(name):
        def fake_factory(*args):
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

    main_module.register_routes(backend, dir_manager, user_backend, backup_manager)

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

    assert factory_calls["dashboard"] == [(backend,)]
    assert factory_calls["shares"] == [(backend, dir_manager, user_backend)]
    assert factory_calls["users"] == [(user_backend, backend)]


def test_main_wires_server_without_profile(monkeypatch):
    events = []
    settings_stub = SimpleNamespace(
        webui_host="127.0.0.1",
        webui_port=9090,
        webui_secret_key="test-secret",
        webui_auto_reload=False,
    )

    def fake_ensure_supported_runtime():
        events.append(("runtime",))

    def fake_build_runtime():
        events.append(("build",))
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
    monkeypatch.setattr(main_module, "build_runtime", fake_build_runtime)
    monkeypatch.setattr(main_module, "register_routes", fake_register_routes)
    monkeypatch.setattr(
        main_module,
        "_configure_shared_css",
        fake_configure_shared_css,
    )
    monkeypatch.setattr(main_module.ui, "run", fake_run)

    main_module.main()

    assert ("runtime",) in events
    assert ("build",) in events
    assert ("routes", ("backend", "dir", "user", "backup")) in events
    run_event = next(event for event in events if event[0] == "run")
    assert run_event[1]["host"] == "127.0.0.1"
    assert run_event[1]["port"] == 9090
    assert run_event[1]["storage_secret"] == "test-secret"
    assert run_event[1]["reload"] is False
