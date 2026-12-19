from pathlib import Path

import pytest

from src.config import settings
from src.core.models import ShareConfig
from src.core.security import (
    ensure_safe_storage_path,
    generate_session_token,
    is_path_safe,
    verify_credentials,
)
from src.storage.dir_manager import StorageDirectoryManager


class _FakeShareBackend:
    """Minimal backend exposing the shares used by storage safety checks."""

    def __init__(self, shares):
        self._shares = shares

    def list_shares(self):
        """Return the configured share list."""
        return self._shares


# Test Case 01 - Detect Safe Storage Paths
#
# Precondition:
# 1. A temporary workspace provides an allowed storage root.
def test_01_is_path_safe_valid_and_unsafe_paths_detected_succeeds(temp_workspace):

    # Arrange
    # Define the allowed root and representative valid, outside, and traversal paths
    storage_root = temp_workspace["storage_root"]
    allowed_roots = [storage_root]
    valid_child = storage_root / "documents" / "photos"
    valid_child.mkdir(parents=True, exist_ok=True)
    outside_path = temp_workspace["root"]
    traversal_path = storage_root / ".." / "etc_samba"

    # Act
    # Check a valid child inside the allowed root
    child_is_safe = is_path_safe(valid_child, allowed_roots)

    # Assert
    # A nested child of the allowed root is safe
    assert child_is_safe is True

    # Act
    # Check the allowed root itself
    root_is_safe = is_path_safe(storage_root, allowed_roots)

    # Assert
    # A path equal to the storage root is safe
    assert root_is_safe is True

    # Act
    # Check a directory outside the allowed root
    outside_is_safe = is_path_safe(outside_path, allowed_roots)

    # Assert
    # A path outside the storage root is rejected
    assert outside_is_safe is False

    # Act
    # Check a traversal path that escapes the allowed root
    traversal_is_safe = is_path_safe(traversal_path, allowed_roots)

    # Assert
    # A parent-traversal path is rejected
    assert traversal_is_safe is False


# Test Case 02 - Ensure Safe Storage Path Resolution
#
# Precondition:
# 1. A temporary workspace provides an allowed storage root.
def test_02_ensure_safe_storage_path_valid_and_traversal_inputs_succeeds(temp_workspace):

    # Arrange
    # Define the allowed storage root and candidate folder paths
    storage_root = str(temp_workspace["storage_root"])
    allowed = [storage_root]

    # Act
    # Resolve a folder path nested inside the allowed root
    safe = ensure_safe_storage_path(f"{storage_root}/folder1", allowed)

    # Assert
    # The resolved path stays under the canonical allowed root
    assert safe.is_relative_to(Path(storage_root).resolve())

    # Act
    # Attempt to resolve a path that traverses outside the allowed root
    with pytest.raises(PermissionError) as exc_info:
        ensure_safe_storage_path(f"{storage_root}/../../sensitive_data", allowed)

    # Assert
    # The escaping path is rejected with a PermissionError
    assert isinstance(exc_info.value, PermissionError)


# Test Case 03 - Verify Configured Admin Credentials
#
# Precondition:
# 1. The configured WebUI admin credentials are available from settings.
def test_03_verify_credentials_matching_and_mismatched_inputs_succeeds():

    # Arrange
    # Read the configured administrator username and password
    admin_user = settings.webui_admin_user
    admin_password = settings.webui_admin_password

    # Act
    # Verify the exact configured credentials
    valid_login = verify_credentials(admin_user, admin_password)

    # Assert
    # Matching configured credentials are accepted
    assert valid_login is True

    # Act
    # Attempt login with a wrong password and a wrong username
    wrong_password_login = verify_credentials(admin_user, "definitely_wrong_password")
    wrong_user_login = verify_credentials("wrong_user", admin_password)

    # Assert
    # Either mismatched credential is rejected
    assert wrong_password_login is False
    assert wrong_user_login is False


# Test Case 04 - Generate Unique Session Tokens
#
# Precondition:
# 1. The session token generator is available for two consecutive calls.
def test_04_generate_session_token_unique_tokens_succeeds():

    # Arrange
    # Use the stateless token generator directly without extra setup

    # Act
    # Generate two session tokens consecutively
    token1 = generate_session_token()
    token2 = generate_session_token()

    # Assert
    # Tokens are long enough and differ between calls
    assert len(token1) > 20
    assert token1 != token2


# Test Case 05 - Create and List Storage Directories Safely
#
# Precondition:
# 1. A storage manager is configured for the temporary storage root.
def test_05_storage_create_and_list_directory_traversal_blocked_succeeds(storage_mgr, temp_workspace):

    # Arrange
    # Resolve the allowed storage root as a string path
    storage_root = str(temp_workspace["storage_root"])
    subfolder_path = f"{storage_root}/subfolder1"

    # Act
    # Create a subdirectory inside the allowed root
    sub1 = storage_mgr.create_directory(subfolder_path)

    # Assert
    # The created subdirectory exists and is a directory
    assert sub1.exists()
    assert sub1.is_dir()

    # Act
    # Check whether created and missing paths exist
    existing_found = storage_mgr.check_path_exists(subfolder_path)
    missing_found = storage_mgr.check_path_exists(f"{storage_root}/non_existent")

    # Assert
    # Only the created path is reported as existing
    assert existing_found is True
    assert missing_found is False

    # Act
    # List the root directory contents
    items = storage_mgr.list_directory(storage_root)
    item_names = [i["name"] for i in items]

    # Assert
    # The created subdirectory appears in the root listing
    assert "subfolder1" in item_names

    # Act
    # Attempt to create a directory that traverses outside the root
    with pytest.raises(PermissionError) as traversal_error:
        storage_mgr.create_directory(f"{storage_root}/../unauthorized_dir")

    # Assert
    # Traversal creation is blocked
    assert isinstance(traversal_error.value, PermissionError)

    # Act
    # Create a nested directory and list its parent
    sub2 = storage_mgr.create_directory(f"{storage_root}/subfolder1/nested")
    nested_items = storage_mgr.list_directory(str(sub1))

    # Assert
    # The nested directory is listed inside the parent
    assert any(i["name"] == "nested" and i["is_dir"] is True for i in nested_items)


# Test Case 06 - Handle Multiple Configured Storage Roots
#
# Precondition:
# 1. A temporary workspace provides a storage root and a second directory to use as another root.
def test_06_storage_manager_multiple_roots_succeeds(temp_workspace):

    # Arrange
    # Prepare two independent storage root directories
    root_a = temp_workspace["storage_root"]
    root_b = temp_workspace["root"] / "storage_second"
    root_b.mkdir()

    # Act
    # Build a storage manager that owns both roots
    storage_mgr = StorageDirectoryManager([str(root_a), str(root_b)])

    # Assert
    # Both roots are normalized and recorded in order
    assert storage_mgr.allowed_roots == [str(root_a.resolve()), str(root_b.resolve())]

    # Act
    # Create one subdirectory in each configured root
    storage_mgr.create_directory(str(root_a / "alpha"))
    storage_mgr.create_directory(str(root_b / "beta"))

    # Assert
    # Each root lists only its own subdirectory
    assert [item["name"] for item in storage_mgr.list_directory(str(root_a))] == ["alpha"]
    assert [item["name"] for item in storage_mgr.list_directory(str(root_b))] == ["beta"]

    # Act
    # List the storage manager without specifying a root path
    default_items = storage_mgr.list_directory()

    # Assert
    # Listing without a path falls back to the first configured root
    assert [item["name"] for item in default_items] == ["alpha"]

    # Act
    # Attempt to create a directory that escapes every root
    with pytest.raises(PermissionError) as escape_error:
        storage_mgr.create_directory(str(root_b / ".." / "escaped"))

    # Assert
    # The escaping path is rejected
    assert isinstance(escape_error.value, PermissionError)

    # Act
    # Attempt to rename and delete a configured root itself
    with pytest.raises(PermissionError) as rename_error:
        storage_mgr.rename_directory(str(root_b), "renamed-root")
    with pytest.raises(PermissionError) as delete_error:
        storage_mgr.delete_directory(str(root_b))

    # Assert
    # Configured roots cannot be renamed or deleted
    assert isinstance(rename_error.value, PermissionError)
    assert isinstance(delete_error.value, PermissionError)


# Test Case 07 - Normalize and Dedupe Allowed Roots
#
# Precondition:
# 1. Root input includes a blank entry, padded duplicates, and repeated roots.
def test_07_storage_manager_blank_and_duplicate_roots_deduped_succeeds(temp_workspace):

    # Arrange
    # Prepare a root path mixed with blank and duplicated entries
    root = temp_workspace["storage_root"]
    raw_roots = ["", str(root), f" {root} ", str(root)]

    # Act
    # Build a storage manager from the raw root list
    storage_mgr = StorageDirectoryManager(raw_roots)

    # Assert
    # Blank entries are ignored and duplicate roots collapse into one canonical path
    assert storage_mgr.allowed_roots == [str(root.resolve())]


# Test Case 08 - Require at Least One Allowed Root
#
# Precondition:
# 1. An empty list of allowed storage roots is prepared.
def test_08_storage_manager_empty_roots_rejected_fails():

    # Arrange
    # Provide no configured storage roots
    roots = []

    # Act
    # Attempt to build a storage manager without any roots
    with pytest.raises(
        ValueError,
        match="At least one allowed storage root",
    ) as exc_info:
        StorageDirectoryManager(roots)

    # Assert
    # The missing root configuration raises a ValueError
    assert isinstance(exc_info.value, ValueError)


# Test Case 09 - Reject Touching Actively Shared Folders
#
# Precondition:
# 1. A storage manager manages a folder tree with a shared inner folder reported by the backend.
def test_09_storage_rename_delete_shared_folder_rejected_fails(storage_mgr, temp_workspace):

    # Arrange
    # Create a container folder with a shared inner folder
    root = temp_workspace["storage_root"]
    container = storage_mgr.create_directory(str(root / "container"))
    shared_dir = storage_mgr.create_directory(str(container / "shared"))
    backend = _FakeShareBackend(
        [ShareConfig(name="shared", path=str(shared_dir))]
    )

    # Act
    # Attempt to rename the shared folder
    with pytest.raises(PermissionError, match="actively shared") as rename_error:
        storage_mgr.rename_directory(str(shared_dir), "renamed", backend=backend)

    # Assert
    # The shared folder cannot be renamed
    assert isinstance(rename_error.value, PermissionError)

    # Act
    # Attempt to delete the shared folder
    with pytest.raises(PermissionError, match="actively shared") as delete_error:
        storage_mgr.delete_directory(str(shared_dir), backend=backend)

    # Assert
    # The shared folder cannot be deleted
    assert isinstance(delete_error.value, PermissionError)

    # Act
    # Attempt to delete the parent container that holds the shared folder
    with pytest.raises(PermissionError, match="actively shared") as parent_error:
        storage_mgr.delete_directory(str(container), backend=backend)

    # Assert
    # The parent container is protected and all guarded folders remain on disk
    assert isinstance(parent_error.value, PermissionError)
    assert shared_dir.exists()
    assert container.exists()


# Test Case 10 - Reject Deleting Folders That Contain Files
#
# Precondition:
# 1. A storage manager manages a folder tree containing a nested file.
def test_10_storage_delete_folder_with_files_rejected_fails(storage_mgr, temp_workspace):

    # Arrange
    # Create a folder with a nested file inside it
    root = temp_workspace["storage_root"]
    folder = storage_mgr.create_directory(str(root / "with_files"))
    nested = storage_mgr.create_directory(str(folder / "nested"))
    (nested / "notes.txt").write_text("data", encoding="utf-8")

    # Act
    # Attempt to delete the folder holding the nested file
    with pytest.raises(PermissionError, match="still contains files") as file_error:
        storage_mgr.delete_directory(str(folder))

    # Assert
    # The non-empty folder is protected and remains on disk
    assert isinstance(file_error.value, PermissionError)
    assert folder.exists()

    # Act
    # Create and delete an empty folder that contains an empty child
    empty = storage_mgr.create_directory(str(root / "empty"))
    storage_mgr.create_directory(str(empty / "empty_child"))
    storage_mgr.delete_directory(str(empty))

    # Assert
    # Empty folder trees can still be deleted
    assert not empty.exists()
