import os
from pathlib import Path
import pytest

from src.core.backup import BackupManager
from src.core.models import ShareConfig, ValidationResult
from src.samba.linux_backend import LinuxHostSambaBackend
from src.samba.parser import serialize_all_shares
from src.storage.dir_manager import StorageDirectoryManager


INTEGRATION_ENV = "SAMBA_NICE_INTEGRATION"
_TEST_SUITES = ("unit", "shell", "integration")


def _integration_enabled() -> bool:
    """
    Integration tests require the Docker test image, not a Linux host.
    """
    return os.environ.get(INTEGRATION_ENV) == "1" and Path("/.dockerenv").exists()


def pytest_collection_modifyitems(items):
    tests_root = Path(__file__).resolve().parent
    for item in items:
        try:
            relative = Path(str(item.path)).resolve().relative_to(tests_root)
        except ValueError:
            continue
        suite = relative.parts[0] if relative.parts else ""
        if suite not in _TEST_SUITES:
            continue
        item.add_marker(getattr(pytest.mark, suite))
        if suite == "integration" and not _integration_enabled():
            item.add_marker(
                pytest.mark.skip(
                    reason=(
                        "integration tests run only inside the Docker test image "
                        f"({INTEGRATION_ENV}=1); build it with "
                        "docker build --target test -t samba-nice-test . and run "
                        "docker run --rm samba-nice-test pytest -m integration -v"
                    )
                )
            )


@pytest.fixture
def temp_workspace(tmp_path):
    """Provide an isolated include file, backup directory, storage root, and PID file."""
    conf_dir = tmp_path / "etc_samba"
    include_conf = conf_dir / "smb.webui.conf"
    backups = conf_dir / ".backups"
    storage = tmp_path / "storage"
    pid_file = tmp_path / "smbd.pid"

    conf_dir.mkdir(parents=True, exist_ok=True)
    backups.mkdir(parents=True, exist_ok=True)
    storage.mkdir(parents=True, exist_ok=True)

    # Point the PID file at the test process so status checks see a live daemon
    pid_file.write_text(f"{os.getpid()}\n", encoding="utf-8")

    return {
        "root": tmp_path,
        "include_conf_path": include_conf,
        "backup_dir": backups,
        "storage_root": storage,
        "pid_file": pid_file,
    }


@pytest.fixture
def backup_mgr(temp_workspace):
    """Build a BackupManager rooted in the isolated test workspace."""
    return BackupManager(
        backup_dir=temp_workspace["backup_dir"],
        include_conf_path=temp_workspace["include_conf_path"],
    )


@pytest.fixture
def linux_backend(temp_workspace, backup_mgr, monkeypatch):
    """Build a Linux backend with process boundaries stubbed and a seeded public share."""
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    # 1. Stub external process boundaries: no SIGHUP, no Samba binary in unit CI
    monkeypatch.setattr("src.samba.linux_backend.os.kill", lambda _pid, _sig: None)
    monkeypatch.setattr(
        backend,
        "validate_config",
        lambda _path: ValidationResult(is_valid=True, message="Validation stubbed."),
    )
    monkeypatch.setattr(backend, "reload_service", lambda: True)

    # 2. Seed the share that the removed mock backend used to create on first run
    public_share = ShareConfig(
        name="public",
        path="/storage/public",
        comment="Public Storage",
        read_only=False,
        browsable=True,
        guest_ok=True,
        conf_file=temp_workspace["include_conf_path"].name,
    )
    temp_workspace["include_conf_path"].write_text(
        serialize_all_shares([public_share]),
        encoding="utf-8",
    )

    return backend


@pytest.fixture
def storage_mgr(temp_workspace):
    """Build a StorageDirectoryManager limited to the test storage root."""
    return StorageDirectoryManager([str(temp_workspace["storage_root"])])
