import logging
import re
import subprocess

import pytest

from src.config import settings
from src.core.models import ShareConfig, ValidationResult
from src.core.security import verify_credentials
from src.samba.linux_backend import LinuxHostSambaBackend


def _section(content: str, name: str) -> str:
    """Return the raw configuration block for one share section."""
    match = re.search(
        rf"(?ims)^\[{re.escape(name)}\].*?(?=^\[|\Z)",
        content,
    )
    assert match, f"Section [{name}] not found in:\n{content}"
    return match.group(0)


# Test Case 01 - Backend CRUD for a New Finance Share Persists, Lists, and Deletes
#
# Precondition:
# 1. The backend is running with the seeded public share.
def test_01_backend_crud_new_finance_share_persists_lists_deletes_succeeds(linux_backend):

    # Arrange
    # Confirm the backend reports the service as running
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

    # Act
    # Save the new finance share
    result = linux_backend.save_share(new_share)

    # Assert
    # The share is persisted with its configured fields
    assert result.is_valid is True
    saved = linux_backend.get_share("finance")
    assert saved is not None
    assert saved.name == "finance"
    assert saved.path == "/storage/finance"
    assert saved.read_only is True

    # Act
    # List all shares and delete the finance share
    shares = linux_backend.list_shares()
    deleted = linux_backend.delete_share("finance")

    # Assert
    # The share appears in the listing and disappears after deletion
    names = [s.name for s in shares]
    assert "finance" in names
    assert deleted is True
    assert linux_backend.get_share("finance") is None


# Test Case 02 - Delete Share for the Public Share Records a History Entry
#
# Precondition:
# 1. The backend has a seeded public share.
# 2. The backup manager tracks existing snapshots.
def test_02_delete_share_public_share_records_history_entry_succeeds(linux_backend, backup_mgr):

    # Arrange
    # Capture existing snapshot identifiers
    previous_ids = {snapshot.snapshot_id for snapshot in backup_mgr.list_snapshots()}

    # Act
    # Delete the public share
    deleted = linux_backend.delete_share("public")

    # Assert
    # A new snapshot describing the deletion is recorded
    assert deleted is True
    snapshots = backup_mgr.list_snapshots()
    new_snapshots = [s for s in snapshots if s.snapshot_id not in previous_ids]
    assert new_snapshots
    assert snapshots[0].description == "Deleted share 'public'"


# Test Case 03 - Undo Delete for the Public Share Restores the Share
#
# Precondition:
# 1. The backend has a seeded public share.
# 2. The deletion creates a history entry.
def test_03_undo_delete_public_share_restores_share_succeeds(linux_backend, backup_mgr):

    # Arrange
    # Delete the public share and capture its history entry
    assert linux_backend.delete_share("public") is True
    deletion_entry = backup_mgr.list_snapshots()[0]
    assert deletion_entry.description == "Deleted share 'public'"
    snapshot_count = len(backup_mgr.list_snapshots())

    # Act
    # Undo the deletion entry
    undone = backup_mgr.undo_change(deletion_entry.snapshot_id)

    # Assert
    # The public share returns and the deletion entry is removed
    assert undone is True
    assert linux_backend.get_share("public") is not None
    assert len(backup_mgr.list_snapshots()) == snapshot_count - 1
    assert deletion_entry.snapshot_id not in {
        snapshot.snapshot_id for snapshot in backup_mgr.list_snapshots()
    }


# Test Case 04 - Create Share With a Duplicate Public Name Is Rejected
#
# Precondition:
# 1. A share named public already exists.
def test_04_create_share_duplicate_public_name_rejected_fails(linux_backend, backup_mgr):

    # Arrange
    # Snapshot the current shares and history count
    before = {share.name: share for share in linux_backend.list_shares()}
    snapshot_count = len(backup_mgr.list_snapshots())

    # Act
    # Attempt to create another share named public
    result = linux_backend.save_share(
        ShareConfig(name="public", path="/storage/other", comment="Duplicate")
    )

    # Assert
    # The save is rejected and nothing changes
    assert result.is_valid is False
    assert "already exists" in result.message
    after = {share.name: share for share in linux_backend.list_shares()}
    assert after["public"].path == before["public"].path
    assert len(backup_mgr.list_snapshots()) == snapshot_count


# Test Case 05 - Create Share With a Case-Variant Duplicate Name Is Rejected
#
# Precondition:
# 1. A share named public already exists.
def test_05_create_share_case_variant_duplicate_name_rejected_fails(linux_backend):

    # Arrange
    # Prepare a share whose name differs only by case
    duplicate = ShareConfig(name="Public", path="/storage/other")

    # Act
    # Attempt to save the differently cased duplicate
    result = linux_backend.save_share(duplicate)

    # Assert
    # The duplicate is rejected and the original share remains unchanged
    assert result.is_valid is False
    assert linux_backend.get_share("public") is not None
    assert [share.name for share in linux_backend.list_shares()].count("Public") == 0


# Test Case 06 - Update Share With the Same Original Name Keeps a Single Entry
#
# Precondition:
# 1. A share named finance exists with an old comment.
def test_06_update_share_same_original_name_keeps_single_entry_succeeds(linux_backend):

    # Arrange
    # Create the finance share before updating it
    assert linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance", comment="Old")
    ).is_valid

    # Act
    # Save an update keeping the same name
    result = linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance", comment="Updated"),
        original_name="finance",
    )

    # Assert
    # A single finance share is stored with the updated comment
    assert result.is_valid is True
    shares = [share for share in linux_backend.list_shares() if share.name == "finance"]
    assert len(shares) == 1
    assert shares[0].comment == "Updated"


# Test Case 07 - Rename Configured Finance Share Preserves Configuration
#
# Precondition:
# 1. A finance share exists with a configured path and valid users.
# 2. The seeded public share also exists.
def test_07_rename_share_configured_finance_share_preserves_configuration_succeeds(linux_backend):

    # Arrange
    # Create the original finance share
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

    # Act
    # Rename the share using its original name
    result = linux_backend.save_share(renamed, original_name="finance")

    # Assert
    # The old name is gone and the new share keeps the configuration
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


# Test Case 08 - Rename Finance Share Records a Rename History Entry
#
# Precondition:
# 1. A share named finance exists.
def test_08_rename_share_finance_share_records_history_entry_succeeds(linux_backend, backup_mgr):

    # Arrange
    # Create finance and rename it to finance_2026
    assert linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance")
    ).is_valid

    # Act
    # Perform the rename
    renamed = linux_backend.save_share(
        ShareConfig(name="finance_2026", path="/storage/finance"),
        original_name="finance",
    )

    # Assert
    # The latest snapshot describes the rename
    assert renamed.is_valid is True
    assert backup_mgr.list_snapshots()[0].description == (
        "Renamed share 'finance' to 'finance_2026'"
    )


# Test Case 09 - Rename Share With a Colliding Existing Name Is Rejected
#
# Precondition:
# 1. Shares named alpha and beta exist.
def test_09_rename_share_colliding_existing_name_rejected_fails(linux_backend):

    # Arrange
    # Create the alpha and beta shares
    assert linux_backend.save_share(
        ShareConfig(name="alpha", path="/storage/alpha")
    ).is_valid
    assert linux_backend.save_share(
        ShareConfig(name="beta", path="/storage/beta")
    ).is_valid

    # Act
    # Attempt to rename alpha to the existing beta name
    result = linux_backend.save_share(
        ShareConfig(name="beta", path="/storage/alpha"),
        original_name="alpha",
    )

    # Assert
    # The rename is rejected and both shares remain
    assert result.is_valid is False
    assert "already exists" in result.message
    assert linux_backend.get_share("alpha") is not None
    assert linux_backend.get_share("beta") is not None


# Test Case 10 - Update Share With an Unknown Original Name Is Rejected
#
# Precondition:
# 1. No share named missing exists.
def test_10_update_share_unknown_original_name_rejected_fails(linux_backend):

    # Arrange
    # Prepare a save referencing a nonexistent original name
    share = ShareConfig(name="ghost", path="/storage/ghost")

    # Act
    # Attempt the update against the missing original share
    result = linux_backend.save_share(share, original_name="missing")

    # Assert
    # The save fails and the ghost share is not created
    assert result.is_valid is False
    assert "no longer exists" in result.message
    assert linux_backend.get_share("ghost") is None


# Test Case 11 - Save Share With Invalid or Reserved Names Is Rejected
#
# Precondition:
# 1. The backend is running with existing snapshots.
@pytest.mark.parametrize("invalid_name", ["global", "homes", "printers", "   "])
def test_11_save_share_invalid_or_reserved_names_rejected_fails(
    linux_backend, backup_mgr, invalid_name
):
    # Arrange
    # Capture the current snapshot count
    snapshot_count = len(backup_mgr.list_snapshots())

    # Act
    # Attempt to save a share with the invalid name
    result = linux_backend.save_share(
        ShareConfig(name=invalid_name, path="/storage/invalid")
    )

    # Assert
    # The name is rejected and no snapshot is recorded
    assert result.is_valid is False
    assert len(backup_mgr.list_snapshots()) == snapshot_count


# Test Case 12 - Validate Config With testparm Success Reports Valid
#
# Precondition:
# 1. A temporary workspace and backup manager exist.
# 2. testparm is stubbed to succeed.
def test_12_validate_config_testparm_success_reports_valid_succeeds(
    monkeypatch, temp_workspace, backup_mgr
):
    # Arrange
    # Stub subprocess.run to return a successful testparm result
    def fake_run(args, **kwargs):
        assert args[0] == "testparm"
        return subprocess.CompletedProcess(args, 0, "Loaded services file OK.", "")

    monkeypatch.setattr("src.samba.linux_backend.subprocess.run", fake_run)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    # Act
    # Validate the temporary include configuration
    result = backend.validate_config(temp_workspace["include_conf_path"])

    # Assert
    # The validation succeeds and reports the testparm output
    assert result.is_valid is True
    assert "Loaded services file OK" in result.message


# Test Case 13 - Validate Config With testparm Failure Reports Error
#
# Precondition:
# 1. A temporary workspace and backup manager exist.
# 2. testparm is stubbed to fail with a parse error.
def test_13_validate_config_testparm_failure_reports_error_fails(
    monkeypatch, temp_workspace, backup_mgr
):
    # Arrange
    # Stub subprocess.run to return a failing testparm result
    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "Error parsing parameter")

    monkeypatch.setattr("src.samba.linux_backend.subprocess.run", fake_run)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    # Act
    # Validate the temporary include configuration
    result = backend.validate_config(temp_workspace["include_conf_path"])

    # Assert
    # The validation fails with the testparm error message
    assert result.is_valid is False
    assert result.message == "Error parsing parameter"


# Test Case 14 - Validate Config With Missing testparm Reports Not Found
#
# Precondition:
# 1. A temporary workspace and backup manager exist.
# 2. subprocess.run raises FileNotFoundError.
def test_14_validate_config_missing_testparm_reports_not_found_fails(
    monkeypatch, temp_workspace, backup_mgr
):
    # Arrange
    # Stub subprocess.run to simulate a missing testparm binary
    def fake_run(args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr("src.samba.linux_backend.subprocess.run", fake_run)
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    # Act
    # Validate the temporary include configuration
    result = backend.validate_config(temp_workspace["include_conf_path"])

    # Assert
    # The validation fails and reports that testparm is missing
    assert result.is_valid is False
    assert "not found" in result.message


# Test Case 15 - Get Status Without a PID File Reports Stopped
#
# Precondition:
# 1. The configured PID file does not exist.
def test_15_get_status_missing_pid_file_reports_stopped_succeeds(
    temp_workspace, backup_mgr
):
    # Arrange
    # Build a backend pointing at a missing PID file
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["root"] / "missing.pid",
        backup_manager=backup_mgr,
    )

    # Act
    # Query the service status
    status = backend.get_status()

    # Assert
    # The service is reported as stopped with no PID
    assert status.is_running is False
    assert status.pid is None


# Test Case 16 - Get Status With a Malformed PID File Reports Stopped
#
# Precondition:
# 1. The PID file contains a non-numeric value.
def test_16_get_status_malformed_pid_file_reports_stopped_succeeds(
    temp_workspace, backup_mgr
):
    # Arrange
    # Write a malformed PID value to the PID file
    pid_file = temp_workspace["root"] / "broken.pid"
    pid_file.write_text("not-a-pid", encoding="utf-8")
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=pid_file,
        backup_manager=backup_mgr,
    )

    # Act
    # Query the service status
    status = backend.get_status()

    # Assert
    # The service is reported as stopped with no PID
    assert status.is_running is False
    assert status.pid is None


# Test Case 17 - Get Status for a Dead Process Reports Stopped
#
# Precondition:
# 1. The PID file contains a valid PID.
# 2. os.kill raises ProcessLookupError to simulate a dead process.
def test_17_get_status_dead_process_reports_stopped_succeeds(
    temp_workspace,
    backup_mgr,
    monkeypatch,
):
    # Arrange
    # Stub os.kill to raise ProcessLookupError
    monkeypatch.setattr(
        "src.samba.linux_backend.os.kill",
        lambda _pid, _signal: (_ for _ in ()).throw(ProcessLookupError()),
    )
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["pid_file"],
        backup_manager=backup_mgr,
    )

    # Act
    # Query the service status
    status = backend.get_status()

    # Assert
    # The service is reported as stopped with no PID
    assert status.is_running is False
    assert status.pid is None


# Test Case 18 - Save Share With Validation Failure Keeps Configuration
#
# Precondition:
# 1. The backend is running with a temporary workspace.
# 2. validate_config is stubbed to fail.
def test_18_save_share_validation_failure_keeps_configuration_fails(
    linux_backend,
    backup_mgr,
    temp_workspace,
    monkeypatch,
):
    # Arrange
    # Capture the current include content and snapshot count
    include_conf = temp_workspace["include_conf_path"]
    before_content = include_conf.read_text(encoding="utf-8")
    snapshot_count = len(backup_mgr.list_snapshots())
    monkeypatch.setattr(
        linux_backend,
        "validate_config",
        lambda _path: ValidationResult(is_valid=False, message="Error parsing parameter"),
    )

    # Act
    # Attempt to save a share while validation fails
    result = linux_backend.save_share(
        ShareConfig(name="broken", path="/storage/broken")
    )

    # Assert
    # The save fails and the configuration stays untouched
    assert result.is_valid is False
    assert result.message == "Error parsing parameter"
    assert include_conf.read_text(encoding="utf-8") == before_content
    assert linux_backend.get_share("broken") is None
    assert len(backup_mgr.list_snapshots()) == snapshot_count
    assert not include_conf.with_name(f".tmp_{include_conf.name}").exists()


# Test Case 19 - Delete Share With Validation Failure Keeps Configuration
#
# Precondition:
# 1. The backend has a seeded public share and a temporary workspace.
# 2. validate_config is stubbed to fail.
def test_19_delete_share_validation_failure_keeps_configuration_fails(
    linux_backend,
    backup_mgr,
    temp_workspace,
    monkeypatch,
):
    # Arrange
    # Capture the current include content and snapshot count
    include_conf = temp_workspace["include_conf_path"]
    before_content = include_conf.read_text(encoding="utf-8")
    snapshot_count = len(backup_mgr.list_snapshots())
    monkeypatch.setattr(
        linux_backend,
        "validate_config",
        lambda _path: ValidationResult(is_valid=False, message="Error parsing parameter"),
    )

    # Act
    # Attempt to delete the public share while validation fails
    deleted = linux_backend.delete_share("public")

    # Assert
    # The delete fails and the configuration stays untouched
    assert deleted is False
    assert include_conf.read_text(encoding="utf-8") == before_content
    assert linux_backend.get_share("public") is not None
    assert len(backup_mgr.list_snapshots()) == snapshot_count
    assert not include_conf.with_name(f".tmp_{include_conf.name}").exists()


# Test Case 20 - Save New Finance Share Serializes force user = root
#
# Precondition:
# 1. The backend is running with a temporary workspace.
def test_20_save_share_new_finance_share_serializes_force_user_root_succeeds(linux_backend, temp_workspace):

    # Arrange
    # Prepare a new share to save
    share = ShareConfig(name="finance", path="/storage/finance")

    # Act
    # Save the share and read the include file
    assert linux_backend.save_share(share).is_valid
    content = temp_workspace["include_conf_path"].read_text(encoding="utf-8")
    section = _section(content, "finance")

    # Assert
    # The share section contains force user = root exactly once
    assert "force user = root" in section
    assert section.lower().count("force user") == 1


# Test Case 21 - Save Share Normalizes Legacy and Conflicting Sections
#
# Precondition:
# 1. The include file contains legacy and conflicting share sections.
def test_21_save_share_legacy_and_conflicting_sections_normalized_succeeds(linux_backend, temp_workspace):

    # Arrange
    # Write legacy and conflicting share sections to the include file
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

    # Act
    # Save a new share, which should normalize all sections
    saved = linux_backend.save_share(
        ShareConfig(name="finance", path="/storage/finance")
    )

    # Assert
    # Every section gets force user = root and other options survive
    assert saved.is_valid is True
    content = include_conf.read_text(encoding="utf-8")
    for name in ("legacy", "conflict", "finance"):
        assert "force user = root" in _section(content, name)
    assert "alice" not in content
    assert "veto files = /tmp/*" in _section(content, "legacy")
    assert "create mask = 0644" in _section(content, "conflict")


# Test Case 22 - Delete Share Normalizes the Remaining Section
#
# Precondition:
# 1. The include file contains keep and drop share sections.
def test_22_delete_share_remaining_keep_section_normalized_succeeds(linux_backend, temp_workspace):

    # Arrange
    # Write the keep and drop sections to the include file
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

    # Act
    # Delete the drop share
    deleted = linux_backend.delete_share("drop")

    # Assert
    # The remaining share is normalized to force user = root
    assert deleted is True
    content = include_conf.read_text(encoding="utf-8")
    keep = _section(content, "keep")
    assert "force user = root" in keep
    assert keep.lower().count("force user") == 1
    assert "alice" not in content
    assert "create mask = 0644" in keep


# Test Case 23 - Get Share With Varied Case and Whitespace Resolves the Share
#
# Precondition:
# 1. A share named public exists.
def test_23_get_share_varied_case_and_whitespace_resolves_share_succeeds(linux_backend):

    # Arrange
    # The linux_backend fixture already seeds the public share
    # Act
    # Look up the share with various casing and whitespace
    upper = linux_backend.get_share("PUBLIC")
    padded = linux_backend.get_share("  public  ")
    missing = linux_backend.get_share("unknown")

    # Assert
    # Matching is case-insensitive and trims whitespace
    assert upper is not None
    assert upper.name == "public"
    assert padded is not None
    assert padded.name == "public"
    assert missing is None


# Test Case 24 - Delete Unknown Share Returns False
#
# Precondition:
# 1. No share named missing exists.
def test_24_delete_share_unknown_name_returns_false_fails(linux_backend, backup_mgr):

    # Arrange
    # Capture the current snapshot count
    snapshot_count = len(backup_mgr.list_snapshots())

    # Act
    # Attempt to delete a nonexistent share
    deleted = linux_backend.delete_share("missing")

    # Assert
    # The delete returns false and records no snapshot
    assert deleted is False
    assert len(backup_mgr.list_snapshots()) == snapshot_count


# Test Case 25 - Reload Service Without a PID File Returns False
#
# Precondition:
# 1. The configured PID file does not exist.
def test_25_reload_service_missing_pid_file_returns_false_fails(
    temp_workspace, backup_mgr
):
    # Arrange
    # Build a backend pointing at a missing PID file
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=temp_workspace["root"] / "missing.pid",
        backup_manager=backup_mgr,
    )

    # Act
    # Attempt to reload the service
    reloaded = backend.reload_service()

    # Assert
    # The reload fails and no reload time is recorded
    assert reloaded is False
    assert backend.last_reloaded_at is None


# Test Case 26 - Reload Service With an Invalid PID File Returns False
#
# Precondition:
# 1. The PID file contains a non-numeric value.
def test_26_reload_service_invalid_pid_file_returns_false_fails(
    temp_workspace, backup_mgr
):
    # Arrange
    # Write a malformed PID value to the PID file
    pid_file = temp_workspace["root"] / "broken.pid"
    pid_file.write_text("not-a-pid", encoding="utf-8")
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=pid_file,
        backup_manager=backup_mgr,
    )

    # Act
    # Attempt to reload the service
    reloaded = backend.reload_service()

    # Assert
    # The reload fails and no reload time is recorded
    assert reloaded is False
    assert backend.last_reloaded_at is None


# Test Case 27 - Save Share Create, Update, and Rename Report Applied
#
# Precondition:
# 1. The backend is running with no finance share.
def test_27_save_share_create_update_rename_reports_applied_succeeds(linux_backend):

    # Arrange
    # Prepare the share configurations for create, update, and rename
    create_share = ShareConfig(name="finance", path="/storage/finance")
    update_share = ShareConfig(
        name="finance", path="/storage/finance", comment="Updated"
    )
    rename_share = ShareConfig(name="finance_2026", path="/storage/finance")

    # Act
    # Perform create, update, and rename saves
    created = linux_backend.save_share(create_share)
    updated = linux_backend.save_share(update_share, original_name="finance")
    renamed = linux_backend.save_share(rename_share, original_name="finance")

    # Assert
    # Each save returns its applied message
    assert created.message == "Share 'finance' created and applied."
    assert updated.message == "Share 'finance' updated and applied."
    assert renamed.message == "Share 'finance' renamed to 'finance_2026' and applied."


# Test Case 28 - Reload Service With a Valid PID Sends SIGHUP and Records Time
#
# Precondition:
# 1. The PID file contains a valid PID.
# 2. os.kill is replaced with a spy.
def test_28_reload_service_valid_pid_sends_sighup_and_records_time_succeeds(
    temp_workspace,
    backup_mgr,
    monkeypatch,
):
    # Arrange
    # Stub SIGHUP and record any signals sent via os.kill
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

    # Act
    # Reload the service
    reloaded = backend.reload_service()

    # Assert
    # SIGHUP is sent to the PID and the reload time is recorded
    assert reloaded is True
    assert received == [
        (int(temp_workspace["pid_file"].read_text().strip()), fake_sighup)
    ]
    assert backend.last_reloaded_at is not None


# Test Case 29 - Reload Service With a Permission Error Logs Guidance
#
# Precondition:
# 1. The PID file contains a valid PID.
# 2. os.kill raises PermissionError.
def test_29_reload_service_permission_error_logs_guidance_fails(
    temp_workspace,
    backup_mgr,
    monkeypatch,
    caplog,
):
    # Arrange
    # Stub SIGHUP and make os.kill raise PermissionError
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

    # Act
    # Attempt to reload the service while capturing warnings
    with caplog.at_level(logging.WARNING, logger="src.samba.linux_backend"):
        reloaded = backend.reload_service()

    # Assert
    # The reload fails and guidance mentioning root is logged
    assert reloaded is False
    assert backend.last_reloaded_at is None
    assert "root" in caplog.text


# Test Case 30 - Reload Service With a Non-Positive PID Is Rejected
#
# Precondition:
# 1. The PID file contains the value 0.
# 2. os.kill is replaced with a spy.
def test_30_reload_service_nonpositive_pid_rejected_fails(
    temp_workspace,
    backup_mgr,
    monkeypatch,
    caplog,
):
    # Arrange
    # Write a non-positive PID and record any signal attempts
    pid_file = temp_workspace["root"] / "zero.pid"
    pid_file.write_text("0\n", encoding="utf-8")
    signals: list[tuple[int, int]] = []
    monkeypatch.setattr(
        "src.samba.linux_backend.os.kill",
        lambda pid, sig: signals.append((pid, sig)),
    )
    backend = LinuxHostSambaBackend(
        include_conf_path=temp_workspace["include_conf_path"],
        pid_file=pid_file,
        backup_manager=backup_mgr,
    )

    # Act
    # Try to reload the service with the invalid PID
    with caplog.at_level(logging.WARNING, logger="src.samba.linux_backend"):
        reloaded = backend.reload_service()

    # Assert
    # No signal is sent and the invalid PID is logged
    assert reloaded is False
    assert backend.last_reloaded_at is None
    assert signals == []
    assert "invalid PID 0" in caplog.text


# Test Case 31 - Full Application Workflow
#
# Precondition:
# 1. A Linux backend runs with process boundaries stubbed and a seeded public share.
# 2. Storage and backup managers are rooted in the same temporary workspace.
def test_31_full_application_workflow_end_to_end_succeeds(linux_backend, storage_mgr, backup_mgr, temp_workspace):

    # Arrange
    # Resolve the storage root shared by the fixture setup
    storage_root = str(temp_workspace["storage_root"])

    # Act
    # Verify the configured administrator credentials
    authenticated = verify_credentials(
        settings.webui_admin_user,
        settings.webui_admin_password,
    )

    # Assert
    # The configured administrator credentials are accepted
    assert authenticated is True

    # Act
    # Check the initial Samba server status
    status = linux_backend.get_status()

    # Assert
    # The seeded service reports as running
    assert status.is_running is True

    # Act
    # Create the project_docs storage subfolder
    subfolder = storage_mgr.create_directory(f"{storage_root}/project_docs")

    # Assert
    # The target storage subfolder exists
    assert subfolder.exists()

    # Act
    # Build the project_docs share and save it to the backend
    new_share = ShareConfig(
        name="project_docs",
        path=str(subfolder),
        comment="Engineering Project Documentation",
        read_only=False,
        browsable=True,
        guest_ok=True,
        conf_file="project_docs.conf",
    )
    val_result = linux_backend.save_share(new_share)

    # Assert
    # The share is accepted and every managed share is written with forced root ownership
    assert val_result.is_valid is True
    include_text = temp_workspace["include_conf_path"].read_text(encoding="utf-8")
    assert include_text.lower().count("force user = root") == 2

    # Act
    # List the active shares
    shares = linux_backend.list_shares()
    share_names = [s.name for s in shares]

    # Assert
    # The saved project_docs share appears in the active list
    assert "project_docs" in share_names

    # Act
    # List backup snapshots after the save
    snapshots = backup_mgr.list_snapshots()

    # Assert
    # Saving the share created at least one automatic snapshot
    assert len(snapshots) >= 1

    # Act
    # Update the existing share once
    update_result = linux_backend.save_share(new_share, original_name="project_docs")

    # Assert
    # The first update is accepted
    assert update_result.is_valid is True

    # Act
    # Record the snapshot count and update the same share again
    snapshot_count = len(backup_mgr.list_snapshots())
    second_update = linux_backend.save_share(new_share, original_name="project_docs")

    # Assert
    # Repeated updates neither add snapshots nor duplicate the share entry
    assert second_update.is_valid is True
    assert len(backup_mgr.list_snapshots()) == snapshot_count
    assert [share.name for share in linux_backend.list_shares()].count("project_docs") == 1

    # Act
    # Attempt to create a new share with the existing project_docs name
    duplicate_result = linux_backend.save_share(
        ShareConfig(name="project_docs", path="/storage/duplicate")
    )

    # Assert
    # The duplicate name is rejected and the existing share keeps its path
    assert duplicate_result.is_valid is False
    assert linux_backend.get_share("project_docs").path == str(subfolder)

    # Act
    # Record the snapshot count and delete the project_docs share
    snapshot_count = len(backup_mgr.list_snapshots())
    deleted = linux_backend.delete_share("project_docs")

    # Assert
    # Deletion succeeds, removes the share, and records a new history entry
    assert deleted is True
    assert linux_backend.get_share("project_docs") is None
    assert len(backup_mgr.list_snapshots()) == snapshot_count + 1
    deletion_entry = backup_mgr.list_snapshots()[0]
    assert deletion_entry.description == "Deleted share 'project_docs'"

    # Act
    # Record the snapshot count and undo the deletion entry
    count_before_undo = len(backup_mgr.list_snapshots())
    undone = backup_mgr.undo_change(deletion_entry.snapshot_id)

    # Assert
    # Undo succeeds and removes the selected deletion entry
    assert undone is True
    assert len(backup_mgr.list_snapshots()) == count_before_undo - 1

    # Act
    # Reload the service and read the restored share
    linux_backend.reload_service()
    restored_share = linux_backend.get_share("project_docs")

    # Assert
    # The project_docs share is restored after undo
    assert restored_share is not None
    assert restored_share.name == "project_docs"
