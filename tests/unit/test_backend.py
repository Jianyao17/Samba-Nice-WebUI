import logging
import re
import subprocess

import pytest

from src.core.models import ShareConfig, ValidationResult
from src.samba.linux_backend import LinuxHostSambaBackend


def _section(content: str, name: str) -> str:
    """
    Return the raw configuration block for one share section.
    """
    match = re.search(
        rf"(?ims)^\[{re.escape(name)}\].*?(?=^\[|\Z)",
        content,
    )
    assert match, f"Section [{name}] not found in:\n{content}"
    return match.group(0)


def test_backend_crud_lifecycle(linux_backend):
    status = linux_backend.get_status()
    assert status.is_running is True

    new_share = ShareConfig(
        name="finance",
        path="/storage/finance",
        comment="Finance records",
        read_only=True,
        browsable=True,
        guest_ok=False,
    )
    result = linux_backend.save_share(new_share)
    assert result.is_valid is True

    saved = linux_backend.get_share("finance")
    assert saved is not None
    assert saved.name == "finance"
    assert saved.path == "/storage/finance"
    assert saved.read_only is True

    shares = linux_backend.list_shares()
    names = [s.name for s in shares]
    assert "finance" in names

    deleted = linux_backend.delete_share("finance")
    assert deleted is True

    assert linux_backend.get_share("finance") is None


def test_delete_records_history_entry(linux_backend, backup_mgr):
    previous_ids = {snapshot.snapshot_id for snapshot in backup_mgr.list_snapshots()}
    assert linux_backend.delete_share("public") is True

    snapshots = backup_mgr.list_snapshots()
    new_snapshots = [s for s in snapshots if s.snapshot_id not in previous_ids]

    assert new_snapshots
    assert snapshots[0].description == "Deleted share 'public'"


def test_undo_deleted_share_restores_it(linux_backend, backup_mgr):
    assert linux_backend.delete_share("public") is True
    deletion_entry = backup_mgr.list_snapshots()[0]
    assert deletion_entry.description == "Deleted share 'public'"

    snapshot_count = len(backup_mgr.list_snapshots())
    assert backup_mgr.undo_change(deletion_entry.snapshot_id) is True
    assert linux_backend.get_share("public") is not None
    assert len(backup_mgr.list_snapshots()) == snapshot_count - 1
    assert deletion_entry.snapshot_id not in {
        snapshot.snapshot_id for snapshot in backup_mgr.list_snapshots()
    }


def test_create_rejects_duplicate_name(linux_backend, backup_mgr):
    before = {share.name: share for share in linux_backend.list_shares()}
    snapshot_count = len(backup_mgr.list_snapshots())

    result = linux_backend.save_share(
        ShareConfig(name="public", path="/storage/other", comment="Duplicate")
    )

    assert result.is_valid is False
    assert "already exists" in result.message
    after = {share.name: share for share in linux_backend.list_shares()}
    assert after["public"].path == before["public"].path
    assert len(backup_mgr.list_snapshots()) == snapshot_count


def test_create_rejects_duplicate_name_case_insensitive(linux_backend):
    result = linux_backend.save_share(
        ShareConfig(name="Public", path="/storage/other")
    )

    assert result.is_valid is False
    assert linux_backend.get_share("public") is not None
    assert [share.name for share in linux_backend.list_shares()].count("Public") == 0


def test_update_with_original_name_keeps_single_entry(linux_backend):
    assert linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance", comment="Old")
    ).is_valid

    result = linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance", comment="Updated"),
        original_name="finance",
    )

    assert result.is_valid is True
    shares = [share for share in linux_backend.list_shares() if share.name == "finance"]
    assert len(shares) == 1
    assert shares[0].comment == "Updated"


def test_rename_share_preserves_configuration(linux_backend):
    original = ShareConfig(
        name="finance",
        path="/storage/finance",
        comment="Finance records",
        read_only=True,
        valid_users="alice",
    )
    assert linux_backend.save_share(original).is_valid

    renamed = ShareConfig(
        name="finance_2026",
        path="/storage/finance",
        comment="Finance records 2026",
        read_only=True,
        valid_users="alice",
        extra_options={"veto files": "/tmp/*"},
    )
    result = linux_backend.save_share(renamed, original_name="finance")

    assert result.is_valid is True
    assert linux_backend.get_share("finance") is None
    saved = linux_backend.get_share("finance_2026")
    assert saved is not None
    assert saved.path == "/storage/finance"
    assert saved.comment == "Finance records 2026"
    assert saved.read_only is True
    assert saved.valid_users == "alice"
    assert saved.extra_options == {
        "force user": "root",
        "veto files": "/tmp/*",
    }
    assert linux_backend.get_share("public") is not None


def test_rename_records_rename_history_entry(linux_backend, backup_mgr):
    assert linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance")
    ).is_valid
    assert linux_backend.save_share(
        ShareConfig(name="finance_2026", path="/storage/finance"),
        original_name="finance",
    ).is_valid

    assert backup_mgr.list_snapshots()[0].description == (
        "Renamed share 'finance' to 'finance_2026'"
    )


def test_rename_rejects_collision_with_another_share(linux_backend):
    assert linux_backend.save_share(
        ShareConfig(name="alpha", path="/storage/alpha")
    ).is_valid
    assert linux_backend.save_share(
        ShareConfig(name="beta", path="/storage/beta")
    ).is_valid

    result = linux_backend.save_share(
        ShareConfig(name="beta", path="/storage/alpha"),
        original_name="alpha",
    )

    assert result.is_valid is False
    assert "already exists" in result.message
    assert linux_backend.get_share("alpha") is not None
    assert linux_backend.get_share("beta") is not None


def test_update_unknown_original_name_fails(linux_backend):
    result = linux_backend.save_share(
        ShareConfig(name="ghost", path="/storage/ghost"),
        original_name="missing",
    )

    assert result.is_valid is False
    assert "no longer exists" in result.message
    assert linux_backend.get_share("ghost") is None


@pytest.mark.parametrize("invalid_name", ["global", "homes", "printers", "   "])
def test_rejects_invalid_or_reserved_share_names(linux_backend, backup_mgr, invalid_name):
    snapshot_count = len(backup_mgr.list_snapshots())
    result = linux_backend.save_share(
        ShareConfig(name=invalid_name, path="/storage/invalid")
    )

    assert result.is_valid is False
    assert len(backup_mgr.list_snapshots()) == snapshot_count


def test_validate_config_accepts_testparm_success(monkeypatch, temp_workspace, backup_mgr):
    def fake_run(args, **kwargs):
        assert args[0] == "testparm"
        return subprocess.CompletedProcess(args, 0, "Loaded services file OK.", "")

    monkeypatch.setattr("src.samba.linux_backend.subprocess.run", fake_run)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    result = backend.validate_config(temp_workspace["include_conf_path"])

    assert result.is_valid is True
    assert "Loaded services file OK" in result.message


def test_validate_config_reports_testparm_failure(monkeypatch, temp_workspace, backup_mgr):
    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "Error parsing parameter")

    monkeypatch.setattr("src.samba.linux_backend.subprocess.run", fake_run)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    result = backend.validate_config(temp_workspace["include_conf_path"])

    assert result.is_valid is False
    assert result.message == "Error parsing parameter"


def test_validate_config_reports_missing_testparm(monkeypatch, temp_workspace, backup_mgr):
    def fake_run(args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr("src.samba.linux_backend.subprocess.run", fake_run)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    result = backend.validate_config(temp_workspace["include_conf_path"])

    assert result.is_valid is False
    assert "not found" in result.message


def test_get_status_reports_stopped_without_pid_file(temp_workspace, backup_mgr):
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["root"] / "missing.pid",
        backup_manager=backup_mgr,
    )

    status = backend.get_status()

    assert status.is_running is False
    assert status.pid is None


def test_get_status_reports_stopped_for_malformed_pid(temp_workspace, backup_mgr):
    pid_file = temp_workspace["root"] / "broken.pid"
    pid_file.write_text("not-a-pid", encoding="utf-8")
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=pid_file,
        backup_manager=backup_mgr,
    )

    status = backend.get_status()

    assert status.is_running is False
    assert status.pid is None


def test_get_status_reports_stopped_for_dead_process(
    temp_workspace,
    backup_mgr,
    monkeypatch,
):
    monkeypatch.setattr(
        "src.samba.linux_backend.os.kill",
        lambda _pid, _signal: (_ for _ in ()).throw(ProcessLookupError()),
    )
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    status = backend.get_status()

    assert status.is_running is False
    assert status.pid is None


def test_save_keeps_configuration_when_validation_fails(
    linux_backend,
    backup_mgr,
    temp_workspace,
    monkeypatch,
):
    include_conf = temp_workspace["include_conf_path"]
    before_content = include_conf.read_text(encoding="utf-8")
    snapshot_count = len(backup_mgr.list_snapshots())

    monkeypatch.setattr(
        linux_backend,
        "validate_config",
        lambda _path: ValidationResult(is_valid=False, message="Error parsing parameter"),
    )

    result = linux_backend.save_share(
        ShareConfig(name="broken", path="/storage/broken")
    )

    assert result.is_valid is False
    assert result.message == "Error parsing parameter"
    assert include_conf.read_text(encoding="utf-8") == before_content
    assert linux_backend.get_share("broken") is None
    assert len(backup_mgr.list_snapshots()) == snapshot_count
    assert not include_conf.with_name(f".tmp_{include_conf.name}").exists()


def test_delete_keeps_configuration_when_validation_fails(
    linux_backend,
    backup_mgr,
    temp_workspace,
    monkeypatch,
):
    include_conf = temp_workspace["include_conf_path"]
    before_content = include_conf.read_text(encoding="utf-8")
    snapshot_count = len(backup_mgr.list_snapshots())

    monkeypatch.setattr(
        linux_backend,
        "validate_config",
        lambda _path: ValidationResult(is_valid=False, message="Error parsing parameter"),
    )

    assert linux_backend.delete_share("public") is False
    assert include_conf.read_text(encoding="utf-8") == before_content
    assert linux_backend.get_share("public") is not None
    assert len(backup_mgr.list_snapshots()) == snapshot_count
    assert not include_conf.with_name(f".tmp_{include_conf.name}").exists()


def test_save_serializes_force_user_root(linux_backend, temp_workspace):
    assert linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance")
    ).is_valid

    content = temp_workspace["include_conf_path"].read_text(encoding="utf-8")
    section = _section(content, "finance")

    assert "force user = root" in section
    assert section.lower().count("force user") == 1


def test_save_normalizes_existing_shares(linux_backend, temp_workspace):
    include_conf = temp_workspace["include_conf_path"]
    include_conf.write_text(
        """
[legacy]
    path = /storage/legacy
    veto files = /tmp/*

[conflict]
    path = /storage/conflict
    Force  User = alice
    create mask = 0644
""",
        encoding="utf-8",
    )

    assert linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance")
    ).is_valid

    content = include_conf.read_text(encoding="utf-8")
    for name in ("legacy", "conflict", "finance"):
        assert "force user = root" in _section(content, name)
    assert "alice" not in content
    assert "veto files = /tmp/*" in _section(content, "legacy")
    assert "create mask = 0644" in _section(content, "conflict")


def test_delete_normalizes_remaining_shares(linux_backend, temp_workspace):
    include_conf = temp_workspace["include_conf_path"]
    include_conf.write_text(
        """
[keep]
    path = /storage/keep
    force user = alice
    create mask = 0644

[drop]
    path = /storage/drop
""",
        encoding="utf-8",
    )

    assert linux_backend.delete_share("drop") is True

    content = include_conf.read_text(encoding="utf-8")
    keep = _section(content, "keep")
    assert "force user = root" in keep
    assert keep.lower().count("force user") == 1
    assert "alice" not in content
    assert "create mask = 0644" in keep


def test_get_share_is_case_insensitive(linux_backend):
    assert linux_backend.get_share("PUBLIC") is not None
    assert linux_backend.get_share("PUBLIC").name == "public"
    assert linux_backend.get_share("  public  ").name == "public"
    assert linux_backend.get_share("unknown") is None


def test_delete_unknown_share_returns_false(linux_backend, backup_mgr):
    snapshot_count = len(backup_mgr.list_snapshots())

    assert linux_backend.delete_share("missing") is False
    assert len(backup_mgr.list_snapshots()) == snapshot_count


def test_reload_service_without_pid_file_returns_false(temp_workspace, backup_mgr):
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["root"] / "missing.pid",
        backup_manager=backup_mgr,
    )

    assert backend.reload_service() is False
    assert backend.last_reloaded_at is None


def test_reload_service_with_invalid_pid_returns_false(temp_workspace, backup_mgr):
    pid_file = temp_workspace["root"] / "broken.pid"
    pid_file.write_text("not-a-pid", encoding="utf-8")
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=pid_file,
        backup_manager=backup_mgr,
    )

    assert backend.reload_service() is False
    assert backend.last_reloaded_at is None


def test_save_messages_report_applied(linux_backend):
    created = linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance")
    )
    updated = linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance", comment="Updated"),
        original_name="finance",
    )
    renamed = linux_backend.save_share(
        ShareConfig(name="finance_2026", path="/storage/finance"),
        original_name="finance",
    )

    assert created.message == "Share 'finance' created and applied."
    assert updated.message == "Share 'finance' updated and applied."
    assert renamed.message == "Share 'finance' renamed to 'finance_2026' and applied."


def test_reload_sends_sighup_and_records_time(
    temp_workspace,
    backup_mgr,
    monkeypatch,
):
    fake_sighup = 111
    received = []
    monkeypatch.setattr(
        "src.samba.linux_backend.signal.SIGHUP",
        fake_sighup,
        raising=False,
    )
    monkeypatch.setattr(
        "src.samba.linux_backend.os.kill",
        lambda pid, sig: received.append((pid, sig)),
    )
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    assert backend.reload_service() is True
    assert received == [(int(temp_workspace["pid_file"].read_text().strip()), fake_sighup)]
    assert backend.last_reloaded_at is not None


def test_reload_permission_error_logs_guidance(
    temp_workspace,
    backup_mgr,
    monkeypatch,
    caplog,
):
    monkeypatch.setattr(
        "src.samba.linux_backend.signal.SIGHUP",
        111,
        raising=False,
    )

    def denied(_pid, _sig):
        raise PermissionError("operation not permitted")

    monkeypatch.setattr("src.samba.linux_backend.os.kill", denied)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    with caplog.at_level(logging.WARNING, logger="src.samba.linux_backend"):
        assert backend.reload_service() is False

    assert backend.last_reloaded_at is None
    assert "root" in caplog.text
