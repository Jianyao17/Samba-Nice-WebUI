import hashlib
import json
import re

from src.core.config_diff import diff_contents
from src.core.models import ShareConfig
from src.samba.parser import parse_conf_file, serialize_all_shares


def _write_share(include_conf, name: str = "share1") -> None:
    """Write a single share configuration to the include file."""
    share = ShareConfig(name=name, path=f"/storage/{name}")
    include_conf.write_text(serialize_all_shares([share]), encoding="utf-8")


def _ids(backup_mgr) -> list[str]:
    """Return snapshot identifiers in the order reported by the manager."""
    return [snapshot.snapshot_id for snapshot in backup_mgr.list_snapshots()]


def _content(*shares: ShareConfig) -> str:
    """Serialize the given shares into include file content."""
    return serialize_all_shares(list(shares))


# Test Case 01 - Create Snapshot Creates ID, Metadata, and Hash
#
# Precondition:
# 1. The include file contains the share1 configuration.
def test_01_create_snapshot_new_share_config_creates_id_metadata_and_hash_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Write the initial share configuration
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")

    # Act
    # Create the initial snapshot
    result = backup_mgr.create_snapshot("Initial configuration")

    # Assert
    # The snapshot has a well-formed ID, matching hash, and file list
    assert result.created is True
    snapshot = result.snapshot
    assert snapshot is not None
    assert re.fullmatch(r"snapshot_\d{8}T\d{6}_[0-9a-f]{8}", snapshot.snapshot_id)
    assert snapshot.file_hash == hashlib.sha256(include_conf.read_bytes()).hexdigest()
    assert snapshot.files == [include_conf.name]


# Test Case 02 - Create Snapshot With Duplicate Content Is Skipped
#
# Precondition:
# 1. The include file contains the share1 configuration.
def test_02_create_snapshot_duplicate_content_skipped_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Write the initial share configuration
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")

    # Act
    # Create the first snapshot
    first = backup_mgr.create_snapshot("Initial configuration")

    # Assert
    # The first entry is created
    assert first.created is True
    assert first.snapshot is not None
    snapshot_count = len(backup_mgr.list_snapshots())

    # Act
    # Create another snapshot without changing the file
    second = backup_mgr.create_snapshot("Duplicate")

    # Assert
    # The duplicate is skipped and the existing snapshot is returned
    assert second.created is False
    assert second.snapshot is not None
    assert second.snapshot.snapshot_id == first.snapshot.snapshot_id
    assert len(backup_mgr.list_snapshots()) == snapshot_count


# Test Case 03 - Create Snapshot Writes Minimal Metadata
#
# Precondition:
# 1. The include file contains the share1 configuration.
def test_03_create_snapshot_new_share_config_writes_minimal_metadata_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Write the initial share configuration
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")

    # Act
    # Create a snapshot and read its metadata file
    result = backup_mgr.create_snapshot("Metadata test")
    assert result.snapshot is not None
    snapshot_dir = temp_workspace["backup_dir"] / result.snapshot.snapshot_id
    metadata = json.loads((snapshot_dir / "metadata.json").read_text(encoding="utf-8"))

    # Assert
    # The metadata contains only the expected keys with the matching hash
    assert set(metadata.keys()) == {
        "snapshot_id",
        "created_at",
        "description",
        "files",
        "file_hash",
    }
    assert metadata["file_hash"] == result.snapshot.file_hash


# Test Case 04 - Get Previous Diff Reports Added and Removed Shares
#
# Precondition:
# 1. The include file is updated from share1 to share2 between snapshots.
def test_04_get_previous_diff_changed_shares_reports_added_and_removed_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Snapshot share1, then snapshot share2
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None
    _write_share(include_conf, "share2")
    second = backup_mgr.create_snapshot("Saved share2")
    assert second.snapshot is not None

    # Act
    # Compute the diff from the previous snapshot to the second one
    diff = backup_mgr.get_previous_diff(second.snapshot.snapshot_id)

    # Assert
    # The diff reports share2 added and share1 removed
    assert diff is not None
    assert diff.added == ["share2"]
    assert diff.removed == ["share1"]


# Test Case 05 - Undo Latest Snapshot Restores Previous State
#
# Precondition:
# 1. Two snapshots exist: initial share1, then share2.
def test_05_undo_change_latest_snapshot_restores_previous_state_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Create the initial and updated snapshots
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None
    _write_share(include_conf, "share2")
    second = backup_mgr.create_snapshot("Saved share2")
    assert second.snapshot is not None
    snapshot_count = len(backup_mgr.list_snapshots())

    # Act
    # Undo the latest snapshot
    undone = backup_mgr.undo_change(second.snapshot.snapshot_id)

    # Assert
    # The include file returns to share1 and only the first snapshot remains
    assert undone is True
    assert [share.name for share in parse_conf_file(include_conf)] == ["share1"]
    assert len(backup_mgr.list_snapshots()) == snapshot_count - 1
    assert _ids(backup_mgr) == [first.snapshot.snapshot_id]


# Test Case 06 - Undo Older Snapshot Removes Target and Newer Snapshots
#
# Precondition:
# 1. Three snapshots exist: share1, share2, and share3.
def test_06_undo_change_older_snapshot_removes_target_and_newer_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Create three sequential snapshots
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None
    _write_share(include_conf, "share2")
    second = backup_mgr.create_snapshot("Saved share2")
    assert second.snapshot is not None
    _write_share(include_conf, "share3")
    third = backup_mgr.create_snapshot("Saved share3")
    assert third.snapshot is not None

    # Act
    # Undo the middle change
    undone = backup_mgr.undo_change(second.snapshot.snapshot_id)

    # Assert
    # The middle and newer snapshots disappear and share1 is restored
    assert undone is True
    assert [share.name for share in parse_conf_file(include_conf)] == ["share1"]
    assert _ids(backup_mgr) == [first.snapshot.snapshot_id]


# Test Case 07 - Undo Oldest Snapshot Returns False
#
# Precondition:
# 1. Only the initial snapshot exists.
def test_07_undo_change_oldest_snapshot_returns_false_fails(backup_mgr, temp_workspace):

    # Arrange
    # Create the initial snapshot
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None

    # Act
    # Attempt to undo the oldest snapshot
    undone = backup_mgr.undo_change(first.snapshot.snapshot_id)

    # Assert
    # The undo is rejected and the snapshot remains
    assert undone is False
    assert _ids(backup_mgr) == [first.snapshot.snapshot_id]


# Test Case 08 - Get Undo Diff Previews Restoration
#
# Precondition:
# 1. Two snapshots exist: initial share1, then share2.
def test_08_get_undo_diff_latest_snapshot_previews_restoration_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Create the initial and updated snapshots
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None
    _write_share(include_conf, "share2")
    second = backup_mgr.create_snapshot("Saved share2")
    assert second.snapshot is not None

    # Act
    # Preview the diff that undoing the second snapshot would apply
    diff = backup_mgr.get_undo_diff(second.snapshot.snapshot_id)

    # Assert
    # The preview reports share1 added and share2 removed
    assert diff is not None
    assert diff.added == ["share1"]
    assert diff.removed == ["share2"]


# Test Case 09 - Undo With a Tampered Previous Snapshot Is Rejected
#
# Precondition:
# 1. Two snapshots exist: initial share1, then share2.
# 2. The previous snapshot content is tampered with.
def test_09_undo_change_tampered_previous_snapshot_rejected_fails(backup_mgr, temp_workspace):

    # Arrange
    # Create the initial and updated snapshots
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None
    _write_share(include_conf, "share2")
    second = backup_mgr.create_snapshot("Saved share2")
    assert second.snapshot is not None

    # Act
    # Tamper with the previous state that undo needs
    stored_file = (
        temp_workspace["backup_dir"] / first.snapshot.snapshot_id / include_conf.name
    )
    stored_file.write_text(
        serialize_all_shares([ShareConfig(name="tampered", path="/storage/tampered")]),
        encoding="utf-8",
    )
    undone = backup_mgr.undo_change(second.snapshot.snapshot_id)

    # Assert
    # Undo fails and the active configuration and history stay untouched
    assert undone is False
    assert [share.name for share in parse_conf_file(include_conf)] == ["share2"]
    assert set(_ids(backup_mgr)) == {
        first.snapshot.snapshot_id,
        second.snapshot.snapshot_id,
    }


# Test Case 10 - Has Unrecorded Changes Detects a Modified Include File
#
# Precondition:
# 1. An initial snapshot matches the current include file.
def test_10_has_unrecorded_changes_modified_include_file_detected_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Snapshot share1 to establish a recorded baseline
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    first = backup_mgr.create_snapshot("Initial configuration")
    assert first.snapshot is not None

    # Act
    # Check for unrecorded changes against the recorded baseline
    unchanged = backup_mgr.has_unrecorded_changes()

    # Assert
    # No unrecorded changes are reported
    assert unchanged is False

    # Act
    # Change the include file without snapshotting
    _write_share(include_conf, "share2")
    changed = backup_mgr.has_unrecorded_changes()

    # Assert
    # The unrecorded change is detected
    assert changed is True

    # Act
    # Record the new state in a snapshot
    backup_mgr.create_snapshot("Manual configuration change")
    recorded = backup_mgr.has_unrecorded_changes()

    # Assert
    # The new snapshot clears the unrecorded change flag
    assert recorded is False


# Test Case 11 - Undo With a Path-Like Snapshot ID Is Rejected
#
# Precondition:
# 1. No snapshot with the given invalid IDs exists.
def test_11_undo_change_path_like_snapshot_id_rejected_fails(backup_mgr):

    # Arrange
    # The backup_mgr fixture provides an empty backup directory
    # Act
    # Attempt undo with path-like snapshot IDs
    relative = backup_mgr.undo_change("../outside")
    absolute = backup_mgr.undo_change("/tmp/outside")

    # Assert
    # Both invalid IDs are rejected
    assert relative is False
    assert absolute is False


# Test Case 12 - Undo With a Legacy Previous Snapshot Restores Legacy State
#
# Precondition:
# 1. A legacy snapshot directory exists without file_hash metadata.
# 2. A newer snapshot is created after the legacy state.
def test_12_undo_change_legacy_previous_snapshot_restores_legacy_state_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Create a legacy snapshot entry without file_hash metadata
    include_conf = temp_workspace["include_conf_path"]
    legacy_id = "snapshot_20260101_120000_000000"
    legacy_dir = temp_workspace["backup_dir"] / legacy_id
    legacy_dir.mkdir(parents=True)
    legacy_content = serialize_all_shares(
        [ShareConfig(name="legacy", path="/storage/legacy")]
    )
    (legacy_dir / include_conf.name).write_text(legacy_content, encoding="utf-8")
    (legacy_dir / "metadata.json").write_text(
        json.dumps(
            {
                "snapshot_id": legacy_id,
                "created_at": "2026-01-01T12:00:00",
                "description": "Legacy configuration",
                "files": [include_conf.name],
            }
        ),
        encoding="utf-8",
    )
    _write_share(include_conf, "current")
    current = backup_mgr.create_snapshot("Saved current")
    assert current.snapshot is not None

    # Act
    # Undo the newer snapshot back to the legacy state
    undone = backup_mgr.undo_change(current.snapshot.snapshot_id)

    # Assert
    # The legacy state is restored and only the legacy snapshot remains
    assert undone is True
    assert [share.name for share in parse_conf_file(include_conf)] == ["legacy"]
    assert _ids(backup_mgr) == [legacy_id]


# Test Case 13 - Create Snapshot Without an Include File Returns Empty Result
#
# Precondition:
# 1. The include configuration file does not exist.
def test_13_create_snapshot_missing_include_file_returns_empty_result_fails(
    backup_mgr,
    temp_workspace,
):
    # Arrange
    # Ensure there is no include file to snapshot
    include_conf = temp_workspace["include_conf_path"]
    include_conf.unlink(missing_ok=True)

    # Act
    # Attempt to create a snapshot
    result = backup_mgr.create_snapshot("Initial configuration")

    # Assert
    # No snapshot is created and the caller gets a clear message
    assert result.created is False
    assert result.snapshot is None
    assert result.message == "No configuration file to back up."
    assert backup_mgr.list_snapshots() == []


# Test Case 14 - List Snapshots Ignores Corrupt Entries
#
# Precondition:
# 1. One valid snapshot exists.
# 2. A corrupt snapshot directory with invalid metadata exists.
def test_14_list_snapshots_corrupt_entries_ignored_succeeds(backup_mgr, temp_workspace):

    # Arrange
    # Create one valid snapshot and one corrupt snapshot directory
    include_conf = temp_workspace["include_conf_path"]
    _write_share(include_conf, "share1")
    valid = backup_mgr.create_snapshot("Valid configuration")
    assert valid.snapshot is not None
    corrupt_dir = (
        temp_workspace["backup_dir"] / "snapshot_20260101T120000_deadbeef"
    )
    corrupt_dir.mkdir()
    (corrupt_dir / "metadata.json").write_text("{invalid json", encoding="utf-8")

    # Act
    # List snapshots from the backup directory
    snapshots = backup_mgr.list_snapshots()

    # Assert
    # Only the valid snapshot is returned and corrupt entries are skipped
    assert [snapshot.snapshot_id for snapshot in snapshots] == [
        valid.snapshot.snapshot_id
    ]


# Test Case 15 - Diff Contents Reports Added and Removed Shares
#
# Precondition:
# 1. The old content contains alpha and the new content contains beta.
def test_15_diff_contents_changed_shares_reports_added_and_removed_succeeds():

    # Arrange
    # Build old and new configurations with different shares
    old = _content(ShareConfig(name="alpha", path="/storage/alpha"))
    new = _content(ShareConfig(name="beta", path="/storage/beta"))

    # Act
    # Diff the old configuration against the new one
    diff = diff_contents(old, new)

    # Assert
    # beta is reported added, alpha removed, and the file changed
    assert diff.added == ["beta"]
    assert diff.removed == ["alpha"]
    assert diff.modified == {}
    assert diff.file_changed is True


# Test Case 16 - Diff Contents Reports Modified Share Fields
#
# Precondition:
# 1. The docs share exists in old and new content with differing fields.
def test_16_diff_contents_modified_fields_reports_changes_succeeds():

    # Arrange
    # Build old and new docs shares with every field changed
    old = _content(
        ShareConfig(
            name="docs",
            path="/storage/old",
            comment="Old comment",
            read_only=False,
            browsable=True,
            guest_ok=False,
            valid_users="alice",
            write_list="",
            extra_options={"create mask": "0664"},
        )
    )
    new = _content(
        ShareConfig(
            name="docs",
            path="/storage/new",
            comment="New comment",
            read_only=True,
            browsable=False,
            guest_ok=True,
            valid_users="alice,bob",
            write_list="bob",
            extra_options={"create mask": "0644"},
        )
    )

    # Act
    # Diff the two configurations
    diff = diff_contents(old, new)

    # Assert
    # Each modified field is reported as an old-new pair
    changes = diff.modified["docs"]
    assert changes["path"] == ("/storage/old", "/storage/new")
    assert changes["comment"] == ("Old comment", "New comment")
    assert changes["read only"] == ("no", "yes")
    assert changes["browseable"] == ("yes", "no")
    assert changes["guest ok"] == ("no", "yes")
    assert changes["valid users"] == ("alice", "alice,bob")
    assert changes["write list"] == ("", "bob")
    assert changes["extra:create mask"] == ("0664", "0644")


# Test Case 17 - Diff Contents Reports an Extra Option Added and Removed
#
# Precondition:
# 1. The old docs share includes the force group extra option.
def test_17_diff_contents_extra_option_difference_reports_change_succeeds():

    # Arrange
    # Build old and new docs shares differing by one extra option
    old = _content(
        ShareConfig(
            name="docs",
            path="/storage/docs",
            extra_options={"create mask": "0664", "force group": "smb"},
        )
    )
    new = _content(
        ShareConfig(
            name="docs",
            path="/storage/docs",
            extra_options={"create mask": "0664"},
        )
    )

    # Act
    # Diff the two configurations
    diff = diff_contents(old, new)

    # Assert
    # The removed extra option is reported as a change from smb to empty
    assert diff.modified["docs"]["extra:force group"] == ("smb", "")


# Test Case 18 - Diff Contents Matches Share Identity Case Insensitively
#
# Precondition:
# 1. The old content names the share Docs and the new names it docs.
def test_18_diff_contents_case_variant_names_match_case_insensitively_succeeds():

    # Arrange
    # Build old and new content differing only in share name casing
    old = _content(ShareConfig(name="Docs", path="/storage/docs"))
    new = _content(ShareConfig(name="docs", path="/storage/docs"))

    # Act
    # Diff the two configurations
    diff = diff_contents(old, new)

    # Assert
    # The share is matched case-insensitively and only the name changed
    assert diff.added == []
    assert diff.removed == []
    assert diff.modified["docs"]["name"] == ("Docs", "docs")


# Test Case 19 - Diff Contents Reports a Comment-Only File Change
#
# Precondition:
# 1. The new content appends only a comment line to the old content.
def test_19_diff_contents_comment_only_change_marks_file_changed_succeeds():

    # Arrange
    # Build content and append a comment line
    content = _content(ShareConfig(name="docs", path="/storage/docs"))

    # Act
    # Diff the content against its comment-appended version
    diff = diff_contents(content, content + "\n# extra comment\n")

    # Assert
    # There are no share changes but the file itself changed
    assert diff.is_empty is True
    assert diff.file_changed is True
    assert diff.has_changes is True


# Test Case 20 - Diff Contents Reports Conflicting force user as Replaced
#
# Precondition:
# 1. The old content sets force user = alice on docs.
# 2. The new content serializes the managed docs share.
def test_20_diff_contents_conflicting_force_user_reports_replacement_succeeds():

    # Arrange
    # Build old content with a conflicting force user option
    old = "[docs]\n    path = /storage/docs\n    force user = alice\n"
    new = _content(ShareConfig(name="docs", path="/storage/docs"))

    # Act
    # Diff the raw old content against the normalized new content
    diff = diff_contents(old, new)

    # Assert
    # The force user option is reported as replaced with root
    assert diff.modified["docs"]["extra:force user"] == ("alice", "root")


# Test Case 21 - Diff Contents From a Missing Previous Snapshot Marks All Shares Added
#
# Precondition:
# 1. No previous content exists.
def test_21_diff_contents_missing_previous_snapshot_marks_all_shares_added_succeeds():

    # Arrange
    # Build content containing two shares
    content = _content(
        ShareConfig(name="alpha", path="/storage/alpha"),
        ShareConfig(name="beta", path="/storage/beta"),
    )

    # Act
    # Diff from a missing previous snapshot
    diff = diff_contents(None, content)

    # Assert
    # All shares are reported added and the file changed
    assert diff.added == ["alpha", "beta"]
    assert diff.removed == []
    assert diff.file_changed is True


# Test Case 22 - Diff Contents With Identical Content Reports No Changes
#
# Precondition:
# 1. The old and new content are identical.
def test_22_diff_contents_identical_content_reports_no_changes_succeeds():

    # Arrange
    # Build identical old and new content
    content = _content(ShareConfig(name="docs", path="/storage/docs"))

    # Act
    # Diff the content against itself
    diff = diff_contents(content, content)

    # Assert
    # No share or file changes are reported
    assert diff.is_empty is True
    assert diff.file_changed is False
    assert diff.has_changes is False
