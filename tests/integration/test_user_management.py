"""End-to-end user and group management against a real smbd."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

from src.core.backup import BackupManager
from src.core.models import ShareConfig
from src.samba.linux_backend import LinuxHostSambaBackend
from src.samba.linux_user_backend import LinuxSambaUserBackend


_REQUIRED_BINARIES = ("smbd", "smbclient", "smbpasswd", "pdbedit", "useradd", "groupadd")
_MANAGED_USER_PREFIX = "webui_"
_MANAGED_GROUP_PREFIXES = ("webui_", "webuig_")

pytestmark = pytest.mark.skipif(
    any(shutil.which(binary) is None for binary in _REQUIRED_BINARIES)
    or not hasattr(os, "geteuid")
    or os.geteuid() != 0,
    reason="user management integration tests require root plus the Samba/passwd tools",
)


def _unique(prefix: str) -> str:
    """Return a unique account or share name for one test."""
    return f"{prefix}{uuid.uuid4().hex[:8]}"


def _lines(path: Path) -> list[str]:
    """Read a text file as a list of lines."""
    return path.read_text(encoding="utf-8").splitlines()


@pytest.fixture(autouse=True)
def identity_guard():
    """Snapshot identity files and remove leftovers created by a failed test."""
    passwd = Path("/etc/passwd")
    group = Path("/etc/group")
    passwd_before = _lines(passwd)
    group_before = _lines(group)

    yield

    passwd_after = _lines(passwd)
    group_after = _lines(group)
    for line in passwd_before:
        assert line in passwd_after
    for line in group_before:
        assert line in group_after

    # Remove leftovers by name prefix; test names are unique per run.
    before_users = {line.split(":", 1)[0] for line in passwd_before}
    for line in passwd_after:
        name = line.split(":", 1)[0]
        if name.startswith(_MANAGED_USER_PREFIX) and name not in before_users:
            subprocess.run(["userdel", name], capture_output=True, check=False)

    before_groups = {line.split(":", 1)[0] for line in group_before}
    for line in group_after:
        name = line.split(":", 1)[0]
        if name.startswith(_MANAGED_GROUP_PREFIXES) and name not in before_groups:
            subprocess.run(["groupdel", name], capture_output=True, check=False)


@pytest.fixture
def user_backend(backend, samba_server):
    """Build the Linux user backend against the isolated smbd configuration."""
    return LinuxSambaUserBackend(
        samba_backend=backend,
        samba_conf_path=samba_server.smb_conf,
    )


def _share_for_user(name: str, path: str, principal: str) -> ShareConfig:
    """Build a non-guest share gated to one user or group principal."""
    return ShareConfig(
        name=name,
        path=path,
        comment="User management integration test",
        read_only=False,
        browsable=True,
        guest_ok=False,
        valid_users=principal,
    )


# Test Case 01 - Created User Authenticates to a Gated Share
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. The Linux user backend points at the isolated smbd configuration
def test_01_user_create_new_user_authenticates_to_gated_share_succeeds(
    backend,
    user_backend,
    samba_server,
    smb_client,
):
    # Arrange
    # Prepare unique names, a password, and the gated share configuration
    username = _unique("webui_")
    share_name = _unique("usershare_")
    password = "Passw0rd!x"
    share = _share_for_user(share_name, str(samba_server.storage), username)

    # Act
    # Create the Samba user and save the gated share referencing it
    assert user_backend.create_user(username, password).success
    try:
        assert backend.save_share(share).is_valid

        # Assert
        # The new user is listed and can authenticate to the gated share
        assert username in {
            user.username for user in user_backend.list_users()
        }
        assert smb_client.wait_until(
            lambda: smb_client.auth_succeeds(share_name, username, password)
        ), "new Samba user could not authenticate"
    finally:
        backend.delete_share(share_name)
        assert user_backend.delete_user(username).success

    # Assert
    # The removed user no longer appears in the passwd file
    assert username not in Path("/etc/passwd").read_text(encoding="utf-8")


# Test Case 02 - Deleting a User Is Blocked While Referenced by a Share
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. The Linux user backend points at the isolated smbd configuration
def test_02_user_delete_referenced_by_share_blocked_fails(
    backend,
    user_backend,
    samba_server,
):
    # Arrange
    # Prepare unique names, a password, and the gated share configuration
    username = _unique("webui_")
    share_name = _unique("usershare_")
    password = "Passw0rd!x"
    share = _share_for_user(share_name, str(samba_server.storage), username)

    # Act
    # Create the user and save the share referencing it
    assert user_backend.create_user(username, password).success
    try:
        assert backend.save_share(share).is_valid

        # Act
        # Attempt to delete the referenced user
        result = user_backend.delete_user(username)

        # Assert
        # Deletion is blocked, names the share, and keeps the system account
        assert result.success is False
        assert share_name in result.message
        assert username in Path("/etc/passwd").read_text(encoding="utf-8")
    finally:
        backend.delete_share(share_name)
        user_backend.delete_user(username)


# Test Case 03 - Password Change New Password Accepted and Old Rejected
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. The Linux user backend points at the isolated smbd configuration
def test_03_password_change_new_password_accepted_old_rejected_succeeds(
    backend,
    user_backend,
    samba_server,
    smb_client,
):
    # Arrange
    # Prepare unique names, old and new passwords, and the gated share configuration
    username = _unique("webui_")
    share_name = _unique("usershare_")
    old_password = "OldPassw0rd!"
    new_password = "NewPassw0rd!"
    share = _share_for_user(share_name, str(samba_server.storage), username)

    # Act
    # Create the user, save the share, and change the password
    assert user_backend.create_user(username, old_password).success
    try:
        assert backend.save_share(share).is_valid
        assert user_backend.set_password(username, new_password).success

        # Assert
        # The new password authenticates while the old password is rejected
        assert smb_client.wait_until(
            lambda: smb_client.auth_succeeds(share_name, username, new_password)
            and not smb_client.auth_succeeds(share_name, username, old_password)
        ), "new password was not accepted or old password stayed valid"
    finally:
        backend.delete_share(share_name)
        user_backend.delete_user(username)


# Test Case 04 - Disabled User Cannot Authenticate
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. The Linux user backend points at the isolated smbd configuration
def test_04_user_disable_disabled_user_cannot_authenticate_succeeds(
    backend,
    user_backend,
    samba_server,
    smb_client,
):
    # Arrange
    # Prepare unique names, a password, and the gated share configuration
    username = _unique("webui_")
    share_name = _unique("usershare_")
    password = "Passw0rd!x"
    share = _share_for_user(share_name, str(samba_server.storage), username)

    # Act
    # Create the user, save the share, and disable the user
    assert user_backend.create_user(username, password).success
    try:
        assert backend.save_share(share).is_valid
        assert user_backend.disable_user(username).success

        # Assert
        # The disabled user can no longer authenticate to the share
        assert smb_client.wait_until(
            lambda: not smb_client.auth_succeeds(share_name, username, password)
        ), "disabled user could still authenticate"
    finally:
        backend.delete_share(share_name)
        user_backend.delete_user(username)


# Test Case 05 - Group Principal Grants Access to a Gated Share
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. The Linux user backend points at the isolated smbd configuration
def test_05_group_access_group_principal_grants_share_access_succeeds(
    backend,
    user_backend,
    samba_server,
    smb_client,
):
    # Arrange
    # Prepare unique user, group, and share names and the group-gated share
    username = _unique("webui_")
    group_name = _unique("webuig_")
    share_name = _unique("groupshare_")
    password = "Passw0rd!x"
    share = _share_for_user(
        share_name, str(samba_server.storage), f"@{group_name}"
    )

    # Act
    # Create the user and group, add the user to the group, and save the share
    assert user_backend.create_user(username, password).success
    try:
        assert user_backend.create_group(group_name).success
        assert user_backend.add_user_to_group(username, group_name).success
        assert backend.save_share(share).is_valid

        # Assert
        # The group member can authenticate to the group-gated share
        assert smb_client.wait_until(
            lambda: smb_client.auth_succeeds(share_name, username, password)
        ), "group member could not authenticate"
    finally:
        backend.delete_share(share_name)
        user_backend.remove_user_from_group(username, group_name)
        user_backend.delete_user(username)
        user_backend.delete_group(group_name)


# Test Case 06 - Identity, Password, Share, and History Survive a Restart
#
# Precondition:
# 1. An isolated smbd daemon is running with an empty managed configuration
# 2. The Linux user backend points at the isolated smbd configuration
# 3. A temporary directory provides the backup path and persisted state
def test_06_restart_persisted_state_preserves_identity_share_history_succeeds(
    backend,
    user_backend,
    samba_server,
    smb_client,
    tmp_path,
):
    # Arrange
    # Prepare unique names, a password, and the gated share configuration
    username = _unique("webui_")
    share_name = _unique("usershare_")
    password = "PersistPassw0rd!"
    share = _share_for_user(share_name, str(samba_server.storage), username)

    # Act
    # Create the user and save the gated share
    assert user_backend.create_user(username, password).success
    try:
        assert backend.save_share(share).is_valid

        # Assert
        # Saving the share records a backup snapshot
        assert any((tmp_path / "backups").iterdir())

        # Act
        # Recreate the managers against the same persisted configuration and state
        backup_mgr = BackupManager(
            backup_dir=tmp_path / "backups",
            include_conf_path=samba_server.include_conf,
        )
        recreated_backend = LinuxHostSambaBackend(
            include_conf_path=samba_server.include_conf,
            pid_file=samba_server.pid_file,
            backup_manager=backup_mgr,
        )
        recreated_user_backend = LinuxSambaUserBackend(
            samba_backend=recreated_backend,
            samba_conf_path=samba_server.smb_conf,
        )

        # Assert
        # Identity, password, share, and backup history survive the restart
        assert recreated_backend.get_status().is_running is True
        assert recreated_backend.get_share(share_name).valid_users == username
        assert username in {
            user.username for user in recreated_user_backend.list_users()
        }
        assert backup_mgr.list_snapshots()
        assert smb_client.auth_succeeds(share_name, username, password)
    finally:
        backend.delete_share(share_name)
        user_backend.delete_user(username)
