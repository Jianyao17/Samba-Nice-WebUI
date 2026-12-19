"""Integration tests against a real smbd daemon.

Every change made through LinuxHostSambaBackend is verified from the SMB client
side (smbclient), not only from the configuration file.
"""

import os

from src.core.models import ShareConfig


def make_share(storage, name: str) -> ShareConfig:
    """Create a share directory and return a guest-writable ShareConfig."""
    path = storage / name
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o777)
    return ShareConfig(name=name, path=str(path), guest_ok=True, read_only=False)


# Test Case 01 - Samba Status Reports Running Daemon With Matching PID
#
# Precondition:
# 1. An isolated smbd daemon is running for the test session
def test_01_samba_status_running_daemon_pid_matches_succeeds(backend, samba_server):

    # Arrange
    # Use the running smbd daemon and empty managed configuration from fixtures

    # Act
    # Read the Samba backend status
    status = backend.get_status()

    # Assert
    # Status reports running and matches the daemon PID file
    assert status.is_running is True
    assert status.pid == int(samba_server.pid_file.read_text().strip())


# Test Case 02 - New Share Is Saved, Served by Smbd, and Accepts Uploads
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. A temporary directory provides a local payload file
def test_02_share_save_new_share_served_and_accepts_uploads_succeeds(backend, samba_server, smb_client, tmp_path):

    # Arrange
    # Create a guest-writable share directory and a local payload file
    share = make_share(samba_server.storage, "docs")
    payload = tmp_path / "hello.txt"
    payload.write_text("hello samba")

    # Act
    # Save the share through the backend
    result = backend.save_share(share)

    # Assert
    # The saved configuration is valid and the share becomes visible to SMB clients
    assert result.is_valid, result.message
    assert smb_client.wait_until(lambda: "docs" in smb_client.visible_shares())

    # Act
    # Upload the payload file to the new share
    uploaded = smb_client.upload("docs", payload, "hello.txt")

    # Assert
    # The upload succeeds and lands on disk owned by root with force user configured
    assert uploaded
    assert (samba_server.storage / "docs" / "hello.txt").read_text() == "hello samba"
    assert (samba_server.storage / "docs" / "hello.txt").stat().st_uid == 0
    assert "force user = root" in samba_server.include_conf.read_text(encoding="utf-8")


# Test Case 03 - Manual Reload Applies a Direct Configuration Change
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
def test_03_manual_reload_direct_config_change_applied_succeeds(backend, samba_server, smb_client):

    # Arrange
    # Prepare a share directory and write its config directly to the include file
    share = make_share(samba_server.storage, "docs")
    samba_server.include_conf.write_text(
        f"[docs]\n"
        f"    path = {share.path}\n"
        f"    guest ok = yes\n"
        f"    read only = no\n"
        f"    force user = root\n",
        encoding="utf-8",
    )

    # Act
    # Reload the Samba service manually
    reloaded = backend.reload_service()

    # Assert
    # Reload succeeds, records the timestamp, and exposes the share
    assert reloaded is True
    assert backend.last_reloaded_at is not None
    assert smb_client.wait_until(lambda: "docs" in smb_client.visible_shares())


# Test Case 04 - Updating a Share to Read-Only Is Enforced After Reload
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. A temporary directory provides a local payload file
def test_04_share_update_read_only_enforced_after_reload_succeeds(
    backend,
    samba_server,
    smb_client,
    tmp_path,
):
    # Arrange
    # Create a share directory and a local payload file
    share = make_share(samba_server.storage, "docs")
    payload = tmp_path / "file.txt"
    payload.write_text("data")

    # Act
    # Save the share and upload a file while it is still writable
    saved = backend.save_share(share)

    # Assert
    # The share is saved and visible, and the pre-update upload succeeds
    assert saved.is_valid
    assert smb_client.wait_until(lambda: "docs" in smb_client.visible_shares())
    assert smb_client.upload("docs", payload, "before.txt")

    # Act
    # Save the share as read-only under its existing name
    updated = share.model_copy(update={"read_only": True})
    updated_result = backend.save_share(updated, original_name="docs")

    # Assert
    # The update succeeds and new uploads are rejected after reload
    assert updated_result.is_valid
    assert smb_client.wait_until(lambda: not smb_client.upload("docs", payload, "after.txt"))
    assert not (samba_server.storage / "docs" / "after.txt").exists()


# Test Case 05 - Renaming a Share Changes What Clients See
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
def test_05_share_rename_renamed_share_visible_to_clients_succeeds(backend, samba_server, smb_client):

    # Arrange
    # Create a share directory and the renamed variant
    share = make_share(samba_server.storage, "docs")
    renamed = share.model_copy(update={"name": "archive"})

    # Act
    # Save the original share
    saved = backend.save_share(share)

    # Assert
    # The original share is accepted and visible
    assert saved.is_valid
    assert smb_client.wait_until(lambda: smb_client.visible_shares() == {"docs"})

    # Act
    # Rename the share by saving the renamed variant under the original name
    renamed_result = backend.save_share(renamed, original_name="docs")

    # Assert
    # Clients only see the new share name
    assert renamed_result.is_valid
    assert smb_client.wait_until(lambda: smb_client.visible_shares() == {"archive"})


# Test Case 06 - Deleting a Share Removes It From Smbd and Repeats Return False
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
def test_06_share_delete_existing_share_removed_and_repeat_returns_false_succeeds(backend, samba_server, smb_client):

    # Arrange
    # Create a share directory
    share = make_share(samba_server.storage, "docs")

    # Act
    # Save the share
    saved = backend.save_share(share)

    # Assert
    # The share is accepted and visible
    assert saved.is_valid
    assert smb_client.wait_until(lambda: "docs" in smb_client.visible_shares())

    # Act
    # Delete the share through the backend
    deleted = backend.delete_share("docs")

    # Assert
    # The first delete succeeds and removes the share from smbd
    assert deleted is True
    assert smb_client.wait_until(lambda: "docs" not in smb_client.visible_shares())

    # Act
    # Delete the same share again
    deleted_again = backend.delete_share("docs")

    # Assert
    # Deleting a missing share returns False
    assert deleted_again is False


# Test Case 07 - Duplicate Share Is Rejected and Smbd Is Untouched
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
def test_07_share_save_duplicate_share_rejected_and_smbd_untouched_fails(backend, samba_server, smb_client):

    # Arrange
    # Prepare a saved "docs" share and a conflicting "docs" share from another path
    share = make_share(samba_server.storage, "docs")
    other = make_share(samba_server.storage, "other")
    duplicate = other.model_copy(update={"name": "docs"})

    # Act
    # Save the original share
    saved = backend.save_share(share)

    # Assert
    # The original share is accepted and visible
    assert saved.is_valid
    assert smb_client.wait_until(lambda: "docs" in smb_client.visible_shares())

    # Act
    # Attempt to save the duplicate share
    duplicate_result = backend.save_share(duplicate)

    # Assert
    # The duplicate is rejected and the original share remains untouched
    assert duplicate_result.is_valid is False
    assert backend.get_share("docs").path == str(share.path)
    assert smb_client.visible_shares() == {"docs"}
