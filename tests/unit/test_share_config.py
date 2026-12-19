from pathlib import Path

import pytest

from src.core.models import ShareConfig
from src.samba.parser import (
    parse_conf_content,
    sanitize_share_name,
    serialize_all_shares,
    serialize_share,
)
from src.samba.share_ops import ShareMutationError, prepare_share_save


# Test Case 01 - Sanitize Valid and Reserved Share Names
#
# Precondition:
# 1. Valid, blank, and reserved share names are prepared as inputs.
def test_01_sanitize_share_name_valid_and_reserved_inputs_succeeds():

    # Arrange
    # Prepare valid, blank, and reserved candidate share names
    underscore_name = "my_share"
    mixed_case_name = "Data-2026"
    blank_name = "   "
    reserved_names = ["global", "homes"]

    # Act
    # Sanitize the two valid candidate names
    sanitized_underscore = sanitize_share_name(underscore_name)
    sanitized_mixed_case = sanitize_share_name(mixed_case_name)

    # Assert
    # Valid names are preserved exactly
    assert sanitized_underscore == "my_share"
    assert sanitized_mixed_case == "Data-2026"

    # Act
    # Attempt to sanitize the whitespace-only name
    with pytest.raises(ValueError) as blank_error:
        sanitize_share_name(blank_name)

    # Assert
    # A blank name is rejected with a ValueError
    assert isinstance(blank_error.value, ValueError)

    # Act
    # Attempt to sanitize each reserved Samba section name
    with pytest.raises(ValueError) as global_error:
        sanitize_share_name(reserved_names[0])
    with pytest.raises(ValueError) as homes_error:
        sanitize_share_name(reserved_names[1])

    # Assert
    # Reserved section names are rejected with a ValueError
    assert isinstance(global_error.value, ValueError)
    assert isinstance(homes_error.value, ValueError)


# Test Case 02 - Serialize and Parse a Share Round Trip
#
# Precondition:
# 1. A media share configuration with common options is prepared.
def test_02_serialize_and_parse_share_round_trip_succeeds():

    # Arrange
    # Build a share configuration with all common options
    share = ShareConfig(
        name="media",
        path="/storage/media",
        comment="Media streaming directory",
        read_only=True,
        browsable=True,
        guest_ok=False,
        valid_users="alice, bob",
        write_list="alice",
    )

    # Act
    # Serialize the share to a Samba INI string
    serialized = serialize_share(share)

    # Assert
    # The serialized section contains every configured option and forced root ownership
    assert "[media]" in serialized
    assert "path = /storage/media" in serialized
    assert "read only = yes" in serialized
    assert "browseable = yes" in serialized
    assert "guest ok = no" in serialized
    assert "valid users = alice, bob" in serialized
    assert "write list = alice" in serialized
    assert "force user = root" in serialized

    # Act
    # Parse the serialized string back into a share configuration
    shares = parse_conf_content(serialized, filename="media.conf")

    # Assert
    # The parsed share matches the original configuration fields
    assert len(shares) == 1
    parsed = shares[0]
    assert parsed.name == "media"
    assert parsed.path == "/storage/media"
    assert parsed.comment == "Media streaming directory"
    assert parsed.read_only is True
    assert parsed.browsable is True
    assert parsed.guest_ok is False
    assert parsed.valid_users == "alice, bob"
    assert parsed.write_list == "alice"


# Test Case 03 - Filter Conflicting Force User Options During Serialization
#
# Precondition:
# 1. A media share defines conflicting force user options and a veto pattern.
def test_03_serialize_share_conflicting_force_user_filtered_succeeds():

    # Arrange
    # Build a share whose extra options contain conflicting force user entries
    share = ShareConfig(
        name="media",
        path="/storage/media",
        extra_options={
            "Force User": "alice",
            "force  user": "bob",
            "veto files": "/tmp/*",
        },
    )

    # Act
    # Serialize the share with the conflicting extra options
    serialized = serialize_share(share)

    # Assert
    # Only the managed force user root option remains and other extras survive
    assert serialized.lower().count("force user") == 1
    assert "force user = root" in serialized
    assert "alice" not in serialized
    assert "bob" not in serialized
    assert "veto files = /tmp/*" in serialized


# Test Case 04 - Replace Existing Force User During Rewrite
#
# Precondition:
# 1. A raw configuration contains a conflicting force user option and a create mask.
def test_04_rewrite_shares_existing_force_user_replaced_succeeds():

    # Arrange
    # Parse a raw configuration that already sets force user to alice
    raw_conf = """
    [media]
        path = /storage/media
        force user = alice
        create mask = 0644
    """

    shares = parse_conf_content(raw_conf)

    # Act
    # Rewrite all parsed shares into canonical text
    serialized = serialize_all_shares(shares)

    # Assert
    # The conflicting force user is replaced while unrelated options survive
    assert serialized.lower().count("force user") == 1
    assert "force user = root" in serialized
    assert "alice" not in serialized
    assert "create mask = 0644" in serialized


# Test Case 05 - Ignore Comments and Global Section During Parse
#
# Precondition:
# 1. A raw configuration contains comments, a global section, and one public share.
def test_05_parse_conf_comments_and_global_section_ignored_succeeds():

    # Arrange
    # Prepare a raw configuration with comments and a global section
    raw_conf = """
    # Global parameters should be ignored by share parser
    [global]
        workgroup = WORKGROUP
        security = user

    ; Commented line
    [public]
        path = /storage/public
        comment = Public files
        guest ok = yes
        read only = no
    """

    # Act
    # Parse the raw configuration into share entries
    shares = parse_conf_content(raw_conf)

    # Assert
    # Only the public share is returned with its configured values
    assert len(shares) == 1
    assert shares[0].name == "public"
    assert shares[0].path == "/storage/public"
    assert shares[0].guest_ok is True
    assert shares[0].read_only is False


# Test Case 06 - Serialize All Shares With Shared Header
#
# Precondition:
# 1. Two share configurations are prepared for serialization.
def test_06_serialize_all_shares_with_header_round_trip_succeeds():

    # Arrange
    # Build two shares with different names and read-only settings
    s1 = ShareConfig(name="share1", path="/storage/share1", comment="First Share")
    s2 = ShareConfig(name="share2", path="/storage/share2", comment="Second Share", read_only=True)

    # Act
    # Serialize both shares into one managed configuration document
    content = serialize_all_shares([s1, s2])

    # Assert
    # Both share sections and the managed header are present
    assert "[share1]" in content
    assert "[share2]" in content
    assert "Samba-Nice-WebUI Managed Shares" in content

    # Act
    # Parse the generated document back into shares
    parsed = parse_conf_content(content)

    # Assert
    # Both shares round-trip with their names and read-only flag intact
    assert len(parsed) == 2
    assert parsed[0].name == "share1"
    assert parsed[1].name == "share2"
    assert parsed[1].read_only is True


# Test Case 07 - Normalize Option Keys and Synonyms During Parse
#
# Precondition:
# 1. A raw configuration uses mixed-case option names, Samba synonyms, and repeated spaces.
def test_07_parse_conf_option_keys_and_synonyms_normalized_succeeds():

    # Arrange
    # Prepare a configuration that mixes case, spaces, and option synonyms
    raw_conf = """
    [Media]
        Path = /storage/media
        Comment = Media files
        Read Only = Yes
        Browsable = No
        Public = Yes
        Writeable = Yes
        Veto  Files = /tmp/*
    """

    # Act
    # Parse the mixed-case configuration
    shares = parse_conf_content(raw_conf)

    # Assert
    # Keys and synonyms normalize and writeable wins over read only
    assert len(shares) == 1
    media = shares[0]
    assert media.path == "/storage/media"
    assert media.read_only is False
    assert media.browsable is False
    assert media.guest_ok is True
    assert media.extra_options == {"veto files": "/tmp/*"}


# Test Case 08 - Merge Duplicate Sections Case-Insensitively
#
# Precondition:
# 1. A raw configuration defines duplicate sections that differ only by case.
def test_08_parse_conf_duplicate_sections_case_insensitive_merged_succeeds():

    # Arrange
    # Prepare a configuration with manually duplicated section names
    raw_conf = """
    [Data]
        path = /storage/data
        comment = First
        guest ok = no

    [other]
        path = /storage/other

    [data]
        comment = Second
        read only = yes
    """

    # Act
    # Parse the duplicate sections into share entries
    shares = parse_conf_content(raw_conf)

    # Assert
    # One entry per share name is kept with the first spelling and merged values
    assert [share.name for share in shares] == ["Data", "other"]
    data = shares[0]
    assert data.path == "/storage/data"
    assert data.comment == "Second"
    assert data.read_only is True
    assert data.guest_ok is False


# Test Case 09 - Duplicate Sections Do Not Survive Round Trip
#
# Precondition:
# 1. A hand-edited configuration contains a data section duplicated in a different case.
def test_09_rewrite_shares_duplicate_sections_merged_succeeds():

    # Arrange
    # Prepare a hand-edited file with a duplicated data section
    raw_conf = """
    [data]
        path = /storage/data
        comment = First

    [DATA]
        comment = Second
    """

    # Act
    # Parse the duplicated sections and rewrite all shares into canonical text
    shares = parse_conf_content(raw_conf)
    serialized = serialize_all_shares(shares)

    # Assert
    # The rewritten file contains one merged data section with the second comment
    assert serialized.lower().count("[data]") == 1
    assert "comment = Second" in serialized


# Test Case 10 - Prepare Share Save With a Blank Path Is Rejected
#
# Precondition:
# 1. No shares exist yet.
# 2. The requested share has a whitespace-only path.
def test_10_prepare_share_save_blank_path_rejected_fails():

    # Arrange
    # Build a share whose target path has no real content
    share = ShareConfig(name="docs", path="   ")

    # Act
    # Plan the save with the blank path
    with pytest.raises(ShareMutationError) as exc_info:
        prepare_share_save([], share)

    # Assert
    # The planner rejects the missing path with a clear message
    assert str(exc_info.value) == "Target path is required."
