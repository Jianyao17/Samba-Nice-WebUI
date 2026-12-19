import subprocess
from pathlib import Path

import pytest

from src.core.models import ShareConfig
from src.samba.linux_user_backend import (
    LinuxSambaUserBackend,
    find_share_references,
)


class _FakeSambaBackend:
    """Minimal Samba backend double exposing shares and reload counting."""

    def __init__(self, shares=None):
        """Store shares and initialize the reload counter."""
        self.shares = shares or []
        self.reloads = 0

    def list_shares(self):
        """Return the configured shares."""
        return self.shares

    def reload_service(self):
        """Record and acknowledge a service reload."""
        self.reloads += 1
        return True


class _Runner:
    """Stub subprocess runner that records calls and fakes Samba command output."""

    def __init__(self, samba_users=None, failing_commands=None):
        """Store recorded calls, configured Samba users, and failing commands."""
        self.calls = []
        self.samba_users = samba_users or []
        self.failing_commands = set(failing_commands or [])

    def _pdbedit_output(self, verbose):
        """Build pdbedit output for short or verbose account listings."""
        if not verbose:
            return "".join(f"{user}:1000:{user}\n" for user in self.samba_users)

        blocks = []
        for user in self.samba_users:
            flags = "[U          ]" if user != "disabled" else "[DU         ]"
            blocks.append(
                "---------------\n"
                f"Unix username:        {user}\n"
                f"Account Flags:        {flags}\n"
            )
        return "".join(blocks)

    def __call__(self, args, **kwargs):
        """Record a subprocess call and return a completed process result."""
        self.calls.append((list(args), kwargs))

        if args[0] in self.failing_commands:
            return subprocess.CompletedProcess(args, 1, "", "command failed")

        if args[0] == "pdbedit":
            verbose = "-v" in args
            return subprocess.CompletedProcess(
                args, 0, self._pdbedit_output(verbose), ""
            )

        return subprocess.CompletedProcess(args, 0, "", "")

    def names(self):
        """Return the command names invoked so far in call order."""
        return [call[0][0] for call in self.calls]


def _write_identity(passwd_file: Path, group_file: Path, passwd="", group=""):
    """Write passwd and group identity file contents."""
    passwd_file.write_text(passwd, encoding="utf-8")
    group_file.write_text(group, encoding="utf-8")


@pytest.fixture
def backend(tmp_path):
    """Create a Linux user backend backed by temporary identity files."""
    fake = _FakeSambaBackend()
    instance = LinuxSambaUserBackend(
        samba_backend=fake,
        reload_callback=fake.reload_service,
        passwd_file=tmp_path / "passwd",
        group_file=tmp_path / "group",
    )
    _write_identity(instance.passwd_file, instance.group_file)
    return instance


@pytest.fixture
def runner(monkeypatch):
    """Replace subprocess.run with a recording command runner."""
    stub = _Runner()
    monkeypatch.setattr("src.samba.linux_user_backend.subprocess.run", stub)
    return stub


# Test Case 01 - Create User with Mixed-Case Username Normalizes and Pipes Password
#
# Precondition:
# 1. The passwd file contains only the root account.
# 2. The subprocess runner records commands and returns success by default.
def test_01_create_user_mixed_case_username_normalizes_and_pipes_password_succeeds(backend, runner):

    # Arrange
    # Seed the passwd file with the root account only
    backend.passwd_file.write_text(
        "root:x:0:0:root:/root:/bin/bash\n", encoding="utf-8"
    )

    # Act
    # Create user "Alice" with a Unicode password containing spaces
    result = backend.create_user("Alice", "sëcret pass")

    # Assert
    # Username is normalized and the password is piped twice to smbpasswd
    assert result.success is True
    assert "alice" in result.message

    useradd = next(call for call in runner.calls if call[0][0] == "useradd")
    assert useradd[0] == ["useradd", "-M", "-s", "/sbin/nologin", "alice"]

    smbpasswd = next(call for call in runner.calls if call[0][0] == "smbpasswd")
    assert smbpasswd[0] == ["smbpasswd", "-a", "-s", "alice"]
    assert smbpasswd[1]["input"] == "sëcret pass\nsëcret pass\n".encode("utf-8")


# Test Case 02 - Reject Duplicate User Account Without Invoking useradd
#
# Precondition:
# 1. The passwd file already contains an "alice" account.
def test_02_create_user_duplicate_account_rejected_without_useradd_fails(backend, runner):

    # Arrange
    # Seed the passwd file with an existing "alice" account
    backend.passwd_file.write_text(
        "alice:x:1000:1000::/home/alice:/sbin/nologin\n", encoding="utf-8"
    )

    # Act
    # Try to create the duplicate account
    result = backend.create_user("alice", "secret")

    # Assert
    # Duplicate creation fails before any useradd command runs
    assert result.success is False
    assert "already exists" in result.message
    assert "useradd" not in runner.names()


# Test Case 03 - Reject Invalid Username Characters on Create User
#
# Precondition:
# 1. The passwd and group files are empty.
def test_03_create_user_invalid_username_characters_rejected_fails(backend, runner):

    # Arrange
    # Identity files are already empty from the backend fixture

    # Act
    # Try to create a user whose username contains invalid characters
    result = backend.create_user("bad user!", "secret")

    # Assert
    # Validation rejects the username before any command runs
    assert result.success is False
    assert "must start" in result.message
    assert runner.calls == []


# Test Case 04 - Reject Deleting User Referenced by Shares with Mixed Delimiters
#
# Precondition:
# 1. A "finance" share references "alice" in comma- and space-separated user lists.
# 2. The Samba backend reports "alice" as an existing Samba user.
def test_04_delete_user_share_references_with_mixed_delimiters_rejected_fails(
    backend,
    runner,
):
    # Arrange
    # Configure a share that references "alice" in both user lists
    backend.samba_backend.shares = [
        ShareConfig(
            name="finance",
            path="/storage/finance",
            valid_users="alice, bob",
            write_list="carol alice",
        )
    ]
    runner.samba_users = ["alice"]

    # Act
    # Try to delete the referenced user
    result = backend.delete_user("alice")

    # Assert
    # Deletion is rejected with the referencing share name and no commands run
    assert result.success is False
    assert "finance" in result.message
    assert runner.calls == []


# Test Case 05 - Reject Deleting Unmanaged Root Account
#
# Precondition:
# 1. The passwd file contains only the root account.
# 2. The Samba backend reports "root" as a Samba user.
def test_05_delete_user_unmanaged_root_account_rejected_fails(backend, runner):

    # Arrange
    # Seed the root passwd entry and expose it as a Samba user
    backend.passwd_file.write_text(
        "root:x:0:0:root:/root:/bin/bash\n", encoding="utf-8"
    )
    runner.samba_users = ["root"]

    # Act
    # Try to delete the unmanaged root account
    result = backend.delete_user("root")

    # Assert
    # Deletion is rejected because the account lacks a nologin shell
    assert result.success is False
    assert "nologin" in result.message


# Test Case 06 - Delete Samba User Before Unix Account for Existing Samba Account
#
# Precondition:
# 1. The passwd file contains an "alice" account.
# 2. The Samba backend reports "alice" as a Samba user.
def test_06_delete_user_existing_samba_account_removes_samba_then_unix_succeeds(backend, runner):

    # Arrange
    # Seed the alice passwd entry and expose it as a Samba user
    backend.passwd_file.write_text(
        "alice:x:1000:1000::/home/alice:/sbin/nologin\n", encoding="utf-8"
    )
    runner.samba_users = ["alice"]

    # Act
    # Delete the user using mixed-case input
    result = backend.delete_user("Alice")

    # Assert
    # Samba deletion runs before userdel and the service reloads once
    assert result.success is True
    commands = [call[0] for call in runner.calls]
    assert ["smbpasswd", "-x", "alice"] in commands
    assert ["userdel", "alice"] in commands
    assert commands.index(["smbpasswd", "-x", "alice"]) < commands.index(
        ["userdel", "alice"]
    )
    assert backend.samba_backend.reloads == 1


# Test Case 07 - Set UTF-8 Password and Reload Service
#
# Precondition:
# 1. The Samba backend reports "alice" as a Samba user.
def test_07_set_password_utf8_input_pipes_password_and_reloads_succeeds(backend, runner):

    # Arrange
    # Expose "alice" as an existing Samba user
    runner.samba_users = ["alice"]

    # Act
    # Set a UTF-8 password for the user
    result = backend.set_password("alice", "pässçörd")

    # Assert
    # The password is piped twice to smbpasswd and the service reloads once
    assert result.success is True
    smbpasswd = next(call for call in runner.calls if call[0][0] == "smbpasswd")
    assert smbpasswd[0] == ["smbpasswd", "-s", "alice"]
    assert smbpasswd[1]["input"] == "pässçörd\npässçörd\n".encode("utf-8")
    assert backend.samba_backend.reloads == 1


# Test Case 08 - Disable and Enable User with Service Reloads
#
# Precondition:
# 1. The Samba backend reports "alice" as a Samba user.
def test_08_disable_and_enable_user_existing_samba_account_reloads_service_succeeds(backend, runner):

    # Arrange
    # Expose "alice" as an existing Samba user
    runner.samba_users = ["alice"]

    # Act
    # Disable and then re-enable the Samba user
    disable = backend.disable_user("alice")
    enable = backend.enable_user("alice")

    # Assert
    # Both operations succeed and each reloads the service
    assert disable.success is True
    assert enable.success is True
    commands = [call[0] for call in runner.calls]
    assert ["smbpasswd", "-d", "alice"] in commands
    assert ["smbpasswd", "-e", "alice"] in commands
    assert backend.samba_backend.reloads == 2


# Test Case 09 - List Users with Status and Group Membership
#
# Precondition:
# 1. The Samba backend reports an enabled "alice" and a disabled "disabled" user.
# 2. The group file assigns "alice" to developers and "disabled" to admins.
def test_09_list_users_enabled_and_disabled_accounts_reads_status_and_groups_succeeds(backend, runner):

    # Arrange
    # Expose two Samba users and seed their group memberships
    runner.samba_users = ["alice", "disabled"]
    backend.group_file.write_text(
        "developers:x:1500:alice\n"
        "admins:x:1501:disabled\n",
        encoding="utf-8",
    )

    # Act
    # List the Samba users
    users = backend.list_users()

    # Assert
    # Users preserve order with parsed enabled flags and group memberships
    assert [user.username for user in users] == ["alice", "disabled"]
    assert users[0].enabled is True
    assert users[1].enabled is False
    assert users[0].groups == ["developers"]


# Test Case 10 - Normalize Group Name and Reject Duplicates
#
# Precondition:
# 1. The group file already contains a "developers" group.
def test_10_create_group_duplicate_and_new_names_rejects_and_normalizes_succeeds(backend, runner):

    # Arrange
    # Seed the group file with an existing "developers" group
    backend.group_file.write_text("developers:x:1500:\n", encoding="utf-8")

    # Act
    # Try creating a duplicate with different casing and a new group
    duplicate = backend.create_group("Developers")
    created = backend.create_group("Ops")

    # Assert
    # Duplicate creation fails while the new group is normalized and added
    assert duplicate.success is False
    assert "already exists" in duplicate.message
    assert created.success is True
    assert ["groupadd", "ops"] in [call[0] for call in runner.calls]


# Test Case 11 - Reject Deleting Group Referenced by Share
#
# Precondition:
# 1. The group file contains a "developers" group.
# 2. The "projects" share lists "@developers" as valid users.
def test_11_delete_group_share_reference_rejected_fails(backend, runner):

    # Arrange
    # Seed the developers group and a share referencing it
    backend.group_file.write_text("developers:x:1500:\n", encoding="utf-8")
    backend.samba_backend.shares = [
        ShareConfig(
            name="projects",
            path="/storage/projects",
            valid_users="@developers",
        )
    ]

    # Act
    # Try to delete the referenced group
    result = backend.delete_group("developers")

    # Assert
    # Deletion is rejected with the referencing share name
    assert result.success is False
    assert "projects" in result.message


# Test Case 12 - Reject Deleting Non-Empty Group
#
# Precondition:
# 1. The group file contains a "developers" group with member "alice".
def test_12_delete_group_non_empty_group_rejected_fails(backend, runner):

    # Arrange
    # Seed a group that still has a member
    backend.group_file.write_text("developers:x:1500:alice\n", encoding="utf-8")

    # Act
    # Try to delete the non-empty group
    result = backend.delete_group("developers")

    # Assert
    # Deletion is rejected and groupdel is never invoked
    assert result.success is False
    assert "still has members" in result.message
    assert "groupdel" not in runner.names()


# Test Case 13 - Reject Deleting System Group
#
# Precondition:
# 1. The group file contains a system group "sudo" with GID 27.
def test_13_delete_group_system_group_rejected_fails(backend, runner):

    # Arrange
    # Seed the system sudo group with a GID below 1000
    backend.group_file.write_text("sudo:x:27:\n", encoding="utf-8")

    # Act
    # Try to delete the system group
    result = backend.delete_group("sudo")

    # Assert
    # Deletion is rejected because system groups are protected
    assert result.success is False
    assert "system group" in result.message


# Test Case 14 - Include Primary Group in Users and Groups Listing
#
# Precondition:
# 1. The Samba backend reports "alice" as a Samba user.
# 2. The passwd and group files define "alice" with primary group GID 1000.
def test_14_list_users_and_groups_primary_group_included_succeeds(backend, runner):

    # Arrange
    # Expose "alice" as a Samba user with matching passwd and primary group entries
    runner.samba_users = ["alice"]
    backend.passwd_file.write_text(
        "alice:x:1000:1000::/home/alice:/sbin/nologin\n", encoding="utf-8"
    )
    backend.group_file.write_text("alice:x:1000:\n", encoding="utf-8")

    # Act
    # List both Samba users and groups
    users = backend.list_users()
    groups = backend.list_groups()

    # Assert
    # The primary group appears in the user groups and as a listed group with its member
    assert users[0].groups == ["alice"]
    assert [(group.name, group.members) for group in groups] == [
        ("alice", ["alice"])
    ]


# Test Case 15 - Hide System Groups with Members from Listing
#
# Precondition:
# 1. The Samba backend reports "alice" as a Samba user.
# 2. The passwd file defines "alice" and the group file includes system and regular groups.
def test_15_list_groups_system_groups_with_members_hidden_succeeds(backend, runner):

    # Arrange
    # Expose "alice" and seed system groups plus a regular developers group
    runner.samba_users = ["alice"]
    backend.passwd_file.write_text(
        "alice:x:1000:1000::/home/alice:/sbin/nologin\n", encoding="utf-8"
    )
    backend.group_file.write_text(
        "sudo:x:27:alice\nusers:x:100:\ndevelopers:x:1500:\n",
        encoding="utf-8",
    )

    # Act
    # List the groups visible to the UI
    groups = backend.list_groups()

    # Assert
    # Only the regular group is listed with its parsed GID
    assert [(group.name, group.gid) for group in groups] == [
        ("developers", 1500)
    ]


# Test Case 16 - Reject Deleting Primary Group
#
# Precondition:
# 1. The Samba backend reports "alice" as a Samba user.
# 2. The passwd and group files define "alice" with primary group "alice".
def test_16_delete_group_primary_group_rejected_fails(backend, runner):

    # Arrange
    # Expose "alice" with a matching primary group entry
    runner.samba_users = ["alice"]
    backend.passwd_file.write_text(
        "alice:x:1000:1000::/home/alice:/sbin/nologin\n", encoding="utf-8"
    )
    backend.group_file.write_text("alice:x:1000:\n", encoding="utf-8")

    # Act
    # Try to delete the user's primary group
    result = backend.delete_group("alice")

    # Assert
    # Deletion is rejected and groupdel is never invoked
    assert result.success is False
    assert "still has members" in result.message
    assert "groupdel" not in runner.names()


# Test Case 17 - Reject Removing User from Primary Group
#
# Precondition:
# 1. The passwd and group files define "alice" with primary group "alice".
def test_17_remove_user_from_group_primary_group_rejected_fails(backend, runner):

    # Arrange
    # Seed passwd and group entries where "alice" is the primary group
    backend.passwd_file.write_text(
        "alice:x:1000:1000::/home/alice:/sbin/nologin\n", encoding="utf-8"
    )
    backend.group_file.write_text("alice:x:1000:\n", encoding="utf-8")

    # Act
    # Try to remove "alice" from its own primary group
    result = backend.remove_user_from_group("alice", "alice")

    # Assert
    # Removal is rejected and gpasswd is never invoked
    assert result.success is False
    assert "primary group" in result.message
    assert "gpasswd" not in runner.names()


# Test Case 18 - Find Share References Case-Insensitively
#
# Precondition:
# 1. Two shares exist with differently cased user and group references.
def test_18_find_share_references_mixed_case_inputs_matched_case_insensitively_succeeds():

    # Arrange
    # Build shares that reference users and groups using mixed casing
    shares = [
        ShareConfig(
            name="one",
            path="/one",
            valid_users="ALICE, @Developers",
            write_list="bo b",
        ),
        ShareConfig(name="two", path="/two", valid_users="bob"),
    ]

    # Act
    # Resolve references for a user, a group, and an unknown group
    alice_references = find_share_references(shares, "alice")
    developers_references = find_share_references(shares, "@developers")
    missing_references = find_share_references(shares, "@missing")

    # Assert
    # Matching ignores case and unknown references return no shares
    assert alice_references == ["one"]
    assert developers_references == ["one"]
    assert missing_references == []


# Test Case 19 - Roll Back Unix Account When Samba Password Fails
#
# Precondition:
# 1. The Unix passwd and group files are empty.
# 2. pdbedit and useradd succeed while smbpasswd fails.
def test_19_create_user_smbpasswd_failure_rolls_back_unix_account_fails(
    backend,
    monkeypatch,
):
    # Arrange
    # Configure the command runner to fail only the Samba password step
    runner = _Runner(failing_commands={"smbpasswd"})
    monkeypatch.setattr("src.samba.linux_user_backend.subprocess.run", runner)

    # Act
    # Try to create a Samba user
    result = backend.create_user("alice", "secret")

    # Assert
    # The failure is reported and the created Unix account is removed afterward
    assert result.success is False
    assert "Failed to register Samba password" in result.message
    commands = [call[0] for call in runner.calls]
    smbpasswd_index = commands.index(["smbpasswd", "-a", "-s", "alice"])
    userdel_index = commands.index(["userdel", "alice"])
    assert smbpasswd_index < userdel_index
