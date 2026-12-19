from src.core.formatting import format_size
from src.core.smb_address import (
    DEFAULT_SMB_PORT,
    build_smb_uri,
    build_unc_path,
    normalize_smb_host,
    normalize_smb_port,
)


# Test Case 01 - Format Size Formats Byte Values in Bytes
#
# Precondition:
# 1. The input sizes are below one kilobyte.
def test_01_format_size_byte_values_formats_exact_bytes_succeeds():

    # Arrange
    # Prepare byte-sized inputs
    size_zero = 0
    size_one = 1
    size_max = 1023

    # Act
    # Format each byte-sized input
    result_zero = format_size(size_zero)
    result_one = format_size(size_one)
    result_max = format_size(size_max)

    # Assert
    # Each input renders as an exact byte count
    assert result_zero == "0 B"
    assert result_one == "1 B"
    assert result_max == "1023 B"


# Test Case 02 - Format Size Formats Kilobyte Values in KB
#
# Precondition:
# 1. The input sizes are between one kilobyte and one megabyte.
def test_02_format_size_kilobyte_values_formats_kb_with_decimals_succeeds():

    # Arrange
    # Prepare kilobyte-sized inputs
    size_one = 1024
    size_half = 1536

    # Act
    # Format each kilobyte-sized input
    result_one = format_size(size_one)
    result_half = format_size(size_half)

    # Assert
    # Each input renders in KB with one decimal place
    assert result_one == "1.0 KB"
    assert result_half == "1.5 KB"


# Test Case 03 - Format Size Formats Megabyte and Larger Values
#
# Precondition:
# 1. The input sizes range from one megabyte up to one petabyte.
def test_03_format_size_larger_values_formats_appropriate_units_succeeds():

    # Arrange
    # Prepare inputs across megabyte through petabyte units
    sizes = [
        1024 ** 2,
        int(5.5 * 1024 ** 2),
        1024 ** 3,
        1024 ** 4,
        1024 ** 5,
    ]

    # Act
    # Format each larger input
    results = [format_size(size) for size in sizes]

    # Assert
    # Each input renders in the appropriate unit
    assert results[0] == "1.0 MB"
    assert results[1] == "5.5 MB"
    assert results[2] == "1.0 GB"
    assert results[3] == "1.0 TB"
    assert results[4] == "1.0 PB"


# Test Case 04 - Format Size Near a Megabyte Renders as 1.0 MB
#
# Precondition:
# 1. The input size is one byte below one megabyte.
def test_04_format_size_near_megabyte_renders_one_mb_succeeds():

    # Arrange
    # Prepare a size that rounds up to the next unit
    size = 1024 * 1024 - 1

    # Act
    # Format the near-megabyte size
    result = format_size(size)

    # Assert
    # The value renders as 1.0 MB rather than 1024.0 KB
    assert result == "1.0 MB"


# Test Case 05 - Format Size Handles Invalid Values as an Em Dash
#
# Precondition:
# 1. The inputs include None, a negative number, and a non-numeric string.
def test_05_format_size_invalid_values_render_em_dash_succeeds():

    # Arrange
    # Prepare invalid inputs for the formatter
    invalid_none = None
    invalid_negative = -5
    invalid_string = "not-a-number"

    # Act
    # Format each invalid input
    result_none = format_size(invalid_none)
    result_negative = format_size(invalid_negative)
    result_string = format_size(invalid_string)

    # Assert
    # Each invalid input renders as an em dash
    assert result_none == "—"
    assert result_negative == "—"
    assert result_string == "—"


# Test Case 06 - Default SMB URI Omits Port
#
# Precondition:
# 1. The standard SMB host and share name are prepared.
def test_06_build_smb_uri_default_port_omitted_succeeds():

    # Arrange
    # Use the standard host name and share name as inputs
    host = "nas.local"
    share = "public"

    # Act
    # Build the SMB URI with the default port left implicit
    uri = build_smb_uri(host, share)

    # Assert
    # The standard SMB port is not repeated in the URI
    assert uri == "smb://nas.local/public"


# Test Case 07 - Custom SMB Port Is Included
#
# Precondition:
# 1. The standard SMB host, share name, and a custom port are prepared.
def test_07_build_smb_uri_custom_port_included_succeeds():

    # Arrange
    # Prepare a host, share name, and non-standard SMB port
    host = "localhost"
    share = "public"
    port = 1445

    # Act
    # Build the SMB URI using the custom port
    uri = build_smb_uri(host, share, port)

    # Assert
    # Non-standard ports are visible in the URI
    assert uri == "smb://localhost:1445/public"


# Test Case 08 - SMB URI Encodes Share Name
#
# Precondition:
# 1. A host and a share name containing a space are prepared.
def test_08_build_smb_uri_share_name_encoded_succeeds():

    # Arrange
    # Prepare a share name with a space even though the parser sanitizes names
    host = "nas.local"
    share = "my share"

    # Act
    # Build the SMB URI for the share name
    uri = build_smb_uri(host, share)

    # Assert
    # The share name is URL-encoded in the URI
    assert uri == "smb://nas.local/my%20share"


# Test Case 09 - SMB URI Supports IPv6 Host
#
# Precondition:
# 1. An IPv6 literal host and a share name are prepared.
def test_09_build_smb_uri_ipv6_host_bracketed_succeeds():

    # Arrange
    # Prepare an IPv6 host in raw and bracketed forms
    ipv6_host = "fe80::1"
    bracketed_host = "[fe80::1]"
    share = "public"

    # Act
    # Build the SMB URI for the IPv6 host
    uri = build_smb_uri(ipv6_host, share)

    # Assert
    # IPv6 literals are bracketed inside the SMB URI
    assert uri == "smb://[fe80::1]/public"

    # Act
    # Normalize a host already wrapped in URI brackets
    normalized_host = normalize_smb_host(bracketed_host)

    # Assert
    # Bracketed IPv6 input normalizes back to the bare literal
    assert normalized_host == "fe80::1"


# Test Case 10 - Normalize SMB Host Inputs
#
# Precondition:
# 1. Raw host values include an SMB URL, padded text, and an empty string.
def test_10_normalize_smb_host_url_padded_empty_inputs_succeeds():

    # Arrange
    # Prepare raw host inputs copied or typed by users
    url_host = "smb://nas.local/"
    padded_host = "  nas.local  "
    empty_host = ""

    # Act
    # Normalize each raw host input
    normalized_url = normalize_smb_host(url_host)
    normalized_padded = normalize_smb_host(padded_host)
    normalized_empty = normalize_smb_host(empty_host)

    # Assert
    # URLs and whitespace are stripped and empty hosts fall back to localhost
    assert normalized_url == "nas.local"
    assert normalized_padded == "nas.local"
    assert normalized_empty == "localhost"


# Test Case 11 - Build UNC Path for Windows Clients
#
# Precondition:
# 1. A standard SMB host and share name are prepared.
def test_11_build_unc_path_windows_host_share_succeeds():

    # Arrange
    # Use a standard host and share name for Windows UNC rendering
    host = "nas.local"
    share = "public"

    # Act
    # Build the Windows UNC path
    unc_path = build_unc_path(host, share)

    # Assert
    # The path is rendered in Windows backslash form
    assert unc_path == "\\\\nas.local\\public"


# Test Case 12 - Reject Unrepresentable UNC Paths
#
# Precondition:
# 1. An IPv6 host and an empty share name are prepared as invalid UNC inputs.
def test_12_build_unc_path_ipv6_and_empty_share_rejected_fails():

    # Arrange
    # Prepare hosts and share names that cannot form a plain UNC path
    ipv6_host = "fe80::1"
    host = "nas.local"
    share = "public"
    empty_share = ""

    # Act
    # Attempt to build UNC paths for the unsupported inputs
    ipv6_unc = build_unc_path(ipv6_host, share)
    empty_share_unc = build_unc_path(host, empty_share)

    # Assert
    # Unrepresentable inputs return an empty path string
    assert ipv6_unc == ""
    assert empty_share_unc == ""


# Test Case 13 - Fall Back to the Standard Port for Invalid Values
#
# Precondition:
# 1. Invalid and valid SMB port values are prepared.
def test_13_normalize_smb_port_invalid_values_fallback_succeeds():

    # Arrange
    # Prepare invalid and custom port candidates
    invalid_none = None
    invalid_zero = 0
    invalid_high = 70000
    custom_port = 1445

    # Act
    # Normalize every candidate port value
    normalized_none = normalize_smb_port(invalid_none)
    normalized_zero = normalize_smb_port(invalid_zero)
    normalized_high = normalize_smb_port(invalid_high)
    normalized_custom = normalize_smb_port(custom_port)

    # Assert
    # Invalid values fall back to the standard port and valid ports survive
    assert normalized_none == DEFAULT_SMB_PORT
    assert normalized_zero == DEFAULT_SMB_PORT
    assert normalized_high == DEFAULT_SMB_PORT
    assert normalized_custom == 1445
