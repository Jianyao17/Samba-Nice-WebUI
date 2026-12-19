from __future__ import annotations

from pathlib import Path

from helpers import INSTALL_SCRIPT, run_script, run_setup_snippet


# Test Case 01 - Install Script Can Be Sourced Without Executing Main
def test_01_install_script_sourced_main_not_executed_succeeds():

    # Arrange
    # No extra setup is needed beyond the sourced install script

    # Act
    # Source the install script and run a marker command
    res = run_setup_snippet('echo "SOURCE_SUCCESS"')

    # Assert
    # Sourcing succeeds, runs the marker, and does not trigger the install flow
    assert res.returncode == 0
    assert "SOURCE_SUCCESS" in res.stdout
    assert "Samba-Nice-WebUI installed successfully!" not in res.stdout


# Test Case 02 - Help Option Displays Usage and Supported Flags
def test_02_argument_parsing_help_option_displays_usage_and_flags_succeeds():

    # Arrange
    # No extra setup is needed beyond the install script path

    # Act
    # Run the install script with the --help option
    res = run_script(INSTALL_SCRIPT, "--help")

    # Assert
    # Usage text identifies the host installer and documents every supported flag
    assert res.returncode == 0
    assert "Host Installer" in res.stdout
    assert "Bare-Metal" not in res.stdout
    for flag in [
        "--version",
        "--admin-user",
        "--admin-password",
        "--allowed-roots",
        "--non-interactive",
        "--no-samba-config",
        "--uninstall",
        "--purge",
        "--dry-run",
    ]:
        assert flag in res.stdout


# Test Case 03 - Unknown Option Is Rejected With Non-Zero Exit
def test_03_argument_parsing_unknown_option_rejected_fails():

    # Arrange
    # No extra setup is needed beyond the install script path

    # Act
    # Run the install script with an unsupported flag
    res = run_script(INSTALL_SCRIPT, "--unknown-flag")

    # Assert
    # The script exits non-zero and reports the unknown argument
    assert res.returncode != 0
    assert "Unknown argument: --unknown-flag" in res.stderr


# Test Case 04 - Storage Roots Are Validated, Deduplicated, and Invalid Paths Rejected
#
# Precondition:
# 1. A temporary directory provides absolute root paths for validation
def test_04_storage_roots_mixed_inputs_deduplicated_and_invalid_rejected_succeeds(tmp_path):

    # Arrange
    # Prepare the temporary directory path used for storage root validation
    tmp_path_str = tmp_path.as_posix()

    # Act
    # Validate a CSV list containing a duplicate entry and surrounding whitespace
    code = f"""
    validate_storage_roots "{tmp_path_str}/data1, {tmp_path_str}/data2 , {tmp_path_str}/data1"
    echo "CSV: $VALIDATED_ROOTS_CSV"
    """
    res = run_setup_snippet(code)

    # Assert
    # Duplicate roots collapse into a normalized comma-separated list
    assert res.returncode == 0
    assert f"CSV: {tmp_path_str}/data1,{tmp_path_str}/data2" in res.stdout

    # Act
    # Validate a relative storage root path
    res_rel = run_setup_snippet('validate_storage_roots "relative/path"')

    # Assert
    # Relative paths are rejected with an explanatory error
    assert res_rel.returncode != 0
    assert "Storage root must be an absolute path" in res_rel.stderr

    # Act
    # Validate the root filesystem as a storage root
    code_root = """
    validate_storage_roots "/"
    echo "CSV: $VALIDATED_ROOTS_CSV"
    """
    res_root = run_setup_snippet(code_root)

    # Assert
    # The root filesystem is accepted
    assert res_root.returncode == 0
    assert "CSV: /" in res_root.stdout

    # Act
    # Validate a path inside the Samba configuration directory
    res_samba = run_setup_snippet('validate_storage_roots "/etc/samba/data"')

    # Assert
    # Paths overlapping the Samba configuration directory are rejected
    assert res_samba.returncode != 0
    assert "cannot overlap Samba configuration directory" in res_samba.stderr


# Test Case 05 - Storage Roots Drop-In Lists ReadWritePaths and Creates Directories
#
# Precondition:
# 1. A temporary directory path is available for the drop-in and storage roots
def test_05_storage_roots_dropin_creation_lists_readwritepaths_and_creates_dirs_succeeds(tmp_path):

    # Arrange
    # Prepare the drop-in path and two storage root paths
    tmp_path_str = tmp_path.as_posix()
    dropin_dir = f"{tmp_path_str}/systemd/samba-nice-webui.service.d"
    dropin_file = f"{dropin_dir}/10-storage-roots.conf"
    root1 = f"{tmp_path_str}/mnt/data1"
    root2 = f"{tmp_path_str}/mnt/data2"

    # Act
    # Create the drop-in for the validated storage roots and print its content
    code = f"""
    DROPIN_DIR="{dropin_dir}"
    DROPIN_FILE="{dropin_file}"
    setup_storage_roots_dropin "{root1}" "{root2}"
    cat "$DROPIN_FILE"
    """
    res = run_setup_snippet(code)

    # Assert
    # The drop-in lists both roots and both root directories are created
    assert res.returncode == 0
    assert f"ReadWritePaths={root1} {root2}" in res.stdout
    assert Path(root1).is_dir()
    assert Path(root2).is_dir()


# Test Case 06 - Setup Env File Creates Fresh Config and Preserves It Across Reruns
#
# Precondition:
# 1. A temporary directory provides env, Samba, and backup paths
def test_06_setup_env_file_fresh_rerun_and_update_preserves_config_succeeds(tmp_path):

    # Arrange
    # Prepare the env file and Samba directory paths
    tmp_path_str = tmp_path.as_posix()
    env_dir = f"{tmp_path_str}/etc/samba-nice-webui"
    env_file = f"{env_dir}/webui.env"
    samba_dir = f"{tmp_path_str}/etc/samba"

    # Act
    # Run a fresh install that creates the env file
    code_fresh = f"""
    ENV_DIR="{env_dir}"
    ENV_FILE="{env_file}"
    SAMBA_DIR="{samba_dir}"
    SMB_WEBUI_CONF="{samba_dir}/smb.webui.conf"
    BACKUP_DIR="{samba_dir}/.backups"
    ADMIN_USER="testadmin"
    ADMIN_PASSWORD="supersecretpassword"
    VALIDATED_ROOTS_CSV="/mnt/primary"
    setup_env_file
    """
    res = run_setup_snippet(code_fresh)

    # Assert
    # Fresh install writes credentials, roots, and a generated secret key
    assert res.returncode == 0
    env_file_path = Path(env_file)
    assert env_file_path.exists()
    content1 = env_file_path.read_text()
    assert "WEBUI_ADMIN_USER=testadmin" in content1
    assert "WEBUI_ADMIN_PASSWORD=supersecretpassword" in content1
    assert "ALLOWED_STORAGE_ROOTS=/mnt/primary" in content1
    assert "WEBUI_SECRET_KEY=" in content1

    # Act
    # Re-run without ALLOWED_ROOTS
    code_rerun = f"""
    ENV_DIR="{env_dir}"
    ENV_FILE="{env_file}"
    ALLOWED_ROOTS=""
    setup_env_file
    """
    res_rerun = run_setup_snippet(code_rerun)

    # Assert
    # The existing env file is preserved byte-for-byte
    assert res_rerun.returncode == 0
    content2 = env_file_path.read_text()
    assert content1 == content2

    # Act
    # Re-run with an updated ALLOWED_ROOTS value
    code_update = f"""
    ENV_DIR="{env_dir}"
    ENV_FILE="{env_file}"
    ALLOWED_ROOTS="/mnt/updated"
    VALIDATED_ROOTS_CSV="/mnt/updated"
    setup_env_file
    """
    res_update = run_setup_snippet(code_update)

    # Assert
    # Only the root line changes, the password is kept, and a backup is created
    assert res_update.returncode == 0
    content3 = env_file_path.read_text()
    assert "ALLOWED_STORAGE_ROOTS=/mnt/updated" in content3
    assert "WEBUI_ADMIN_PASSWORD=supersecretpassword" in content3
    backups = list(Path(env_dir).glob("webui.env.bak.*"))
    assert len(backups) == 1
    assert backups[0].read_text() == content1


# Test Case 07 - Samba Include Is Inserted Before the Next Section
#
# Precondition:
# 1. An smb.conf file contains a [global] section followed by [share1]
def test_07_samba_include_insertion_global_then_share_inserted_before_next_section_succeeds(tmp_path):

    # Arrange
    # Write an smb.conf with [global] followed by another section
    initial_conf = """[global]
   workgroup = WORKGROUP
   server string = Samba Server

[share1]
   path = /data
   read only = no
"""
    conf_path = (tmp_path / "smb.conf").as_posix()
    Path(conf_path).write_text(initial_conf, encoding="utf-8")

    # Act
    # Insert the managed include directive and print the updated file
    code = f"""
    insert_samba_include "{conf_path}" "   include = /etc/samba/smb.webui.conf"
    cat "{conf_path}"
    """
    res = run_setup_snippet(code)

    # Assert
    # The include appears after [global] and before [share1]
    assert res.returncode == 0
    lines = res.stdout.strip().splitlines()
    include_idx = -1
    share_idx = -1
    for idx, line in enumerate(lines):
        if "include = /etc/samba/smb.webui.conf" in line:
            include_idx = idx
        if "[share1]" in line:
            share_idx = idx

    assert include_idx != -1
    assert share_idx != -1
    assert include_idx < share_idx


# Test Case 08 - Samba Include Is Inserted At End Of File When Global Is Last
#
# Precondition:
# 1. An smb.conf file contains only a [global] section
def test_08_samba_include_insertion_global_only_inserted_at_end_of_file_succeeds(tmp_path):

    # Arrange
    # Write an smb.conf whose only section is [global]
    initial_conf = """[global]
   workgroup = WORKGROUP
   server string = Samba Server
"""
    conf_path = (tmp_path / "smb.conf").as_posix()
    Path(conf_path).write_text(initial_conf, encoding="utf-8")

    # Act
    # Insert the managed include directive and print the updated file
    code = f"""
    insert_samba_include "{conf_path}" "   include = /etc/samba/smb.webui.conf"
    cat "{conf_path}"
    """
    res = run_setup_snippet(code)

    # Assert
    # The include directive is present in the updated configuration
    assert res.returncode == 0
    assert "include = /etc/samba/smb.webui.conf" in res.stdout


# Test Case 09 - Samba Include Insertion Fails Without a Global Section
#
# Precondition:
# 1. An smb.conf file contains a section but no [global] section
def test_09_samba_include_insertion_missing_global_returns_nonzero_fails(tmp_path):

    # Arrange
    # Write an smb.conf without a [global] section
    initial_conf = """[share1]
   path = /data
"""
    conf_path = (tmp_path / "smb.conf").as_posix()
    Path(conf_path).write_text(initial_conf, encoding="utf-8")

    # Act
    # Attempt to insert the managed include directive
    code = f"""
    insert_samba_include "{conf_path}" "   include = /etc/samba/smb.webui.conf"
    """
    res = run_setup_snippet(code)

    # Assert
    # Insertion returns a non-zero status when [global] is missing
    assert res.returncode != 0


# Test Case 10 - Remove Samba Include Removes Only the Managed Line
#
# Precondition:
# 1. An smb.conf file contains the managed include line inside [global]
def test_10_samba_include_removal_managed_line_present_removes_only_include_succeeds(tmp_path):

    # Arrange
    # Write an smb.conf containing the managed include line
    initial_conf = """[global]
   workgroup = WORKGROUP
   include = /etc/samba/smb.webui.conf
   server string = Samba Server

[share1]
   path = /data
"""
    conf_path = (tmp_path / "smb.conf").as_posix()
    Path(conf_path).write_text(initial_conf, encoding="utf-8")

    # Act
    # Remove the managed include line and print the updated file
    code = f"""
    remove_samba_include "{conf_path}" "^[[:space:]]*include[[:space:]]*=[[:space:]]*/etc/samba/smb[.]webui[.]conf"
    cat "{conf_path}"
    """
    res = run_setup_snippet(code)

    # Assert
    # Only the include line is removed while other configuration stays intact
    assert res.returncode == 0
    assert "include = /etc/samba/smb.webui.conf" not in res.stdout
    assert "server string = Samba Server" in res.stdout
    assert "[share1]" in res.stdout


# Test Case 11 - Preflight Check Rejects Unmet Prerequisites
def test_11_preflight_check_unmet_prerequisites_rejected_fails():

    # Arrange
    # No extra setup is needed beyond the mocked commands inside each snippet

    # Act
    # Run preflight as a non-root user
    code_non_root = """
    id() { echo 1000; }
    preflight_check
    """
    res = run_setup_snippet(code_non_root)

    # Assert
    # Non-root users are rejected
    assert res.returncode != 0
    assert "requires root privileges" in res.stderr

    # Act
    # Run preflight on a non-Linux system
    code_non_linux = """
    id() { echo 0; }
    uname() { if [[ "$1" == "-s" ]]; then echo "Darwin"; else echo "x86_64"; fi; }
    preflight_check
    """
    res = run_setup_snippet(code_non_linux)

    # Assert
    # Non-Linux systems are rejected
    assert res.returncode != 0
    assert "requires Linux" in res.stderr

    # Act
    # Run preflight on a non-x86_64 architecture
    code_arch = """
    id() { echo 0; }
    uname() { if [[ "$1" == "-s" ]]; then echo "Linux"; else echo "aarch64"; fi; }
    preflight_check
    """
    res = run_setup_snippet(code_arch)

    # Assert
    # Non-x86_64 architectures are rejected
    assert res.returncode != 0
    assert "requires x86_64 architecture" in res.stderr


# Test Case 12 - Provision Dependencies Records Required Apt Packages
#
# Precondition:
# 1. A temporary directory provides a log file path for mocked apt calls
def test_12_provision_dependencies_missing_binaries_records_required_packages_succeeds(tmp_path):

    # Arrange
    # Prepare the apt log file path
    tmp_path_str = tmp_path.as_posix()
    log_file = f"{tmp_path_str}/apt_log.txt"

    # Act
    # Run dependency provisioning with mocked missing binaries and apt-get
    code = f"""
    # Mock commands to trigger missing package installation
    command() {{
        if [[ "$1" == "-v" ]]; then
            case "$2" in
                smbd|testparm|curl|tar|openssl) return 1 ;;
                *) builtin command "$@" ;;
            esac
        else
            builtin command "$@"
        fi
    }}
    apt-get() {{
        echo "APT: $*" >> "{log_file}"
        return 0
    }}
    provision_dependencies
    """
    res = run_setup_snippet(code)

    # Assert
    # Required packages are requested and Python or pip are never installed
    assert res.returncode == 0
    log_content = Path(log_file).read_text()
    assert "samba" in log_content
    assert "samba-common-bin" in log_content
    assert "curl" in log_content
    assert "ca-certificates" in log_content
    assert "tar" in log_content
    assert "openssl" in log_content
    assert "python" not in log_content
    assert "pip" not in log_content


# Test Case 13 - Non-Interactive First Run Populates Default Credentials and Roots
def test_13_prompt_credentials_non_interactive_first_run_uses_defaults_succeeds():

    # Arrange
    # No extra setup is needed beyond the variables defined inside the snippet

    # Act
    # Run the credential prompt with non-interactive mode enabled
    code = """
    NON_INTERACTIVE=1
    ADMIN_USER=""
    ADMIN_PASSWORD=""
    ALLOWED_ROOTS=""
    ENV_FILE="/nonexistent/webui.env"
    INSTALL_DIR="/nonexistent/opt/samba-nice-webui"
    prompt_credentials_and_roots
    echo "USER:$ADMIN_USER"
    echo "PASS_LEN:${#ADMIN_PASSWORD}"
    echo "ROOTS:$ALLOWED_ROOTS"
    """
    res = run_setup_snippet(code)

    # Assert
    # Default admin user, generated 24-character password, and default roots are used
    assert res.returncode == 0
    assert "USER:admin" in res.stdout
    assert "ROOTS:/mnt" in res.stdout
    # Length of hex-generated password (12 bytes hex = 24 chars)
    assert "PASS_LEN:24" in res.stdout


# Test Case 14 - Reinstall Reuses Existing Env Defaults After Uninstall
#
# Precondition:
# 1. A webui.env file with saved credentials exists in a temporary directory
def test_14_prompt_credentials_existing_env_reuses_defaults_and_shows_banner_succeeds(tmp_path):

    # Arrange
    # Create the env directory and a saved webui.env file
    env_dir = tmp_path / "etc" / "samba-nice-webui"
    env_file = env_dir / "webui.env"
    install_dir = tmp_path / "opt" / "samba-nice-webui"
    env_dir.mkdir(parents=True)
    env_file.write_text(
        "WEBUI_ADMIN_USER=keptadmin\n"
        "WEBUI_ADMIN_PASSWORD=keptsecret\n"
        "ALLOWED_STORAGE_ROOTS=/mnt/data,/mnt/media\n",
        encoding="utf-8",
    )

    # Act
    # Run the credential prompt in non-interactive mode
    code = f"""
    NON_INTERACTIVE=1
    ADMIN_USER=""
    ADMIN_PASSWORD=""
    ALLOWED_ROOTS=""
    ENV_FILE="{env_file.as_posix()}"
    INSTALL_DIR="{install_dir.as_posix()}"
    prompt_credentials_and_roots
    echo "USER:$ADMIN_USER"
    echo "PASS:$ADMIN_PASSWORD"
    echo "ROOTS:$ALLOWED_ROOTS"
    echo "SHOW:$SHOW_INSTALL_CREDENTIALS"
    """
    res = run_setup_snippet(code)

    # Assert
    # Saved credentials and roots are reused and the credential banner is shown
    assert res.returncode == 0
    assert "USER:keptadmin" in res.stdout
    assert "PASS:keptsecret" in res.stdout
    assert "ROOTS:/mnt/data,/mnt/media" in res.stdout
    assert "SHOW:1" in res.stdout


# Test Case 15 - In-Place Update Skips the Credential Banner Flag
#
# Precondition:
# 1. A webui.env file and install directory exist in a temporary directory
def test_15_prompt_credentials_inplace_update_skips_banner_flag_succeeds(tmp_path):

    # Arrange
    # Create the env directory, install directory, and saved webui.env file
    env_dir = tmp_path / "etc" / "samba-nice-webui"
    env_file = env_dir / "webui.env"
    install_dir = tmp_path / "opt" / "samba-nice-webui"
    env_dir.mkdir(parents=True)
    install_dir.mkdir(parents=True)
    env_file.write_text(
        "WEBUI_ADMIN_USER=admin\n"
        "WEBUI_ADMIN_PASSWORD=secret\n"
        "ALLOWED_STORAGE_ROOTS=/mnt/custom\n",
        encoding="utf-8",
    )

    # Act
    # Run the credential prompt in non-interactive mode
    code = f"""
    NON_INTERACTIVE=1
    ADMIN_USER=""
    ADMIN_PASSWORD=""
    ALLOWED_ROOTS=""
    ENV_FILE="{env_file.as_posix()}"
    INSTALL_DIR="{install_dir.as_posix()}"
    prompt_credentials_and_roots
    echo "ROOTS:$ALLOWED_ROOTS"
    echo "SHOW:$SHOW_INSTALL_CREDENTIALS"
    """
    res = run_setup_snippet(code)

    # Assert
    # Existing roots are reused and credentials are not marked as newly created
    assert res.returncode == 0
    assert "ROOTS:/mnt/custom" in res.stdout
    assert "SHOW:0" in res.stdout


# Test Case 16 - Setup Env File Updates Changed Credentials and Keeps the Secret
#
# Precondition:
# 1. An existing webui.env file holds old credentials and settings
def test_16_setup_env_file_changed_credentials_updated_and_secret_kept_succeeds(tmp_path):

    # Arrange
    # Create an env directory and write an existing webui.env file
    env_dir = tmp_path / "etc" / "samba-nice-webui"
    env_file = env_dir / "webui.env"
    samba_dir = tmp_path / "etc" / "samba"
    env_dir.mkdir(parents=True)

    env_file.write_text(
        "WEBUI_HOST=0.0.0.0\n"
        "WEBUI_PORT=8080\n"
        "WEBUI_ADMIN_USER=oldadmin\n"
        "WEBUI_ADMIN_PASSWORD=oldsecret\n"
        "WEBUI_SECRET_KEY=keep-this-secret\n"
        "WEBUI_AUTO_RELOAD=false\n"
        f"SAMBA_INCLUDE_CONF_PATH={samba_dir.as_posix()}/smb.webui.conf\n"
        f"SAMBA_BACKUP_DIR={samba_dir.as_posix()}/.backups\n"
        "SAMBA_PID_FILE=/run/samba/smbd.pid\n"
        "ALLOWED_STORAGE_ROOTS=/mnt\n",
        encoding="utf-8",
    )

    # Act
    # Re-run setup_env_file with new credentials and roots
    code = f"""
    ENV_DIR="{env_dir.as_posix()}"
    ENV_FILE="{env_file.as_posix()}"
    ADMIN_USER="newadmin"
    ADMIN_PASSWORD="newsecret"
    ALLOWED_ROOTS="/mnt/data"
    VALIDATED_ROOTS_CSV="/mnt/data"
    setup_env_file
    cat "$ENV_FILE"
    """
    res = run_setup_snippet(code)

    # Assert
    # Changed keys are updated, the secret key is kept, and a backup is created
    assert res.returncode == 0
    content = env_file.read_text()
    assert "WEBUI_ADMIN_USER=newadmin" in content
    assert "WEBUI_ADMIN_PASSWORD=newsecret" in content
    assert "ALLOWED_STORAGE_ROOTS=/mnt/data" in content
    assert "WEBUI_SECRET_KEY=keep-this-secret" in content
    backups = list(env_dir.glob("webui.env.bak.*"))
    assert len(backups) == 1


# Test Case 17 - Setup Env File Preserves Existing Settings on Rerun and Update
#
# Precondition:
# 1. An existing webui.env file holds legacy settings
def test_17_setup_env_file_existing_settings_preserved_with_backup_succeeds(tmp_path):

    # Arrange
    # Create an env directory and write an existing webui.env file
    env_dir = tmp_path / "etc" / "samba-nice-webui"
    env_file = env_dir / "webui.env"
    env_dir.mkdir(parents=True)
    original = (
        "WEBUI_ADMIN_USER=legacyadmin\n"
        "WEBUI_ADMIN_PASSWORD=legacysecret\n"
        "WEBUI_SECRET_KEY=legacy-secret\n"
        "ALLOWED_STORAGE_ROOTS=/mnt/legacy\n"
    )
    env_file.write_text(original, encoding="utf-8")

    # Act
    # Re-run setup_env_file without changing any value
    code_rerun = f"""
    ENV_DIR="{env_dir.as_posix()}"
    ENV_FILE="{env_file.as_posix()}"
    ADMIN_USER=""
    ADMIN_PASSWORD=""
    ALLOWED_ROOTS=""
    VALIDATED_ROOTS_CSV="/mnt/legacy"
    setup_env_file
    """
    res_rerun = run_setup_snippet(code_rerun)

    # Assert
    # The file stays byte-for-byte identical and no backup is written
    assert res_rerun.returncode == 0
    content1 = env_file.read_text()
    assert content1 == original
    assert not list(env_dir.glob("webui.env.bak.*"))

    # Act
    # Re-run setup_env_file with an updated ALLOWED_ROOTS value
    code_update = f"""
    ENV_DIR="{env_dir.as_posix()}"
    ENV_FILE="{env_file.as_posix()}"
    ADMIN_USER=""
    ADMIN_PASSWORD=""
    ALLOWED_ROOTS="/mnt/updated"
    VALIDATED_ROOTS_CSV="/mnt/updated"
    setup_env_file
    """
    res_update = run_setup_snippet(code_update)

    # Assert
    # Only the root value changes, the secret is kept, and one backup is created
    assert res_update.returncode == 0
    content2 = env_file.read_text()
    assert "ALLOWED_STORAGE_ROOTS=/mnt/updated" in content2
    assert "WEBUI_SECRET_KEY=legacy-secret" in content2
    assert len(list(env_dir.glob("webui.env.bak.*"))) == 1


# Test Case 18 - Uninstall Preserves Config Files While Purge Removes Them
#
# Precondition:
# 1. Mock install, env, systemd, and Samba directories and files exist
def test_18_uninstall_service_standard_and_purge_file_preservation_succeeds(tmp_path):

    # Arrange
    # Create the mock directory structure and configuration files
    install_dir = tmp_path / "opt" / "samba-nice-webui"
    env_dir = tmp_path / "etc" / "samba-nice-webui"
    env_file = env_dir / "webui.env"
    systemd_dir = tmp_path / "etc" / "systemd" / "system"
    samba_dir = tmp_path / "etc" / "samba"
    smb_conf = samba_dir / "smb.conf"
    smb_webui_conf = samba_dir / "smb.webui.conf"
    backup_dir = samba_dir / ".backups"

    install_dir.mkdir(parents=True)
    env_dir.mkdir(parents=True)
    systemd_dir.mkdir(parents=True)
    samba_dir.mkdir(parents=True)
    backup_dir.mkdir(parents=True)

    env_file.write_text("WEBUI_HOST=0.0.0.0\n", encoding="utf-8")
    smb_webui_conf.write_text("[share]\npath=/mnt\n", encoding="utf-8")
    (systemd_dir / "samba-nice-webui.service").write_text("[Unit]\n", encoding="utf-8")
    smb_conf.write_text(
        f"[global]\n   include = {smb_webui_conf.as_posix()}\n",
        encoding="utf-8",
    )

    common_vars = f"""
    INSTALL_DIR="{install_dir.as_posix()}"
    ENV_DIR="{env_dir.as_posix()}"
    ENV_FILE="{env_file.as_posix()}"
    SYSTEMD_DIR="{systemd_dir.as_posix()}"
    DROPIN_DIR="{(systemd_dir / 'samba-nice-webui.service.d').as_posix()}"
    SAMBA_DIR="{samba_dir.as_posix()}"
    SMB_CONF="{smb_conf.as_posix()}"
    SMB_WEBUI_CONF="{smb_webui_conf.as_posix()}"
    BACKUP_DIR="{backup_dir.as_posix()}"
    """

    # Act
    # Run a standard uninstall without purge
    code_uninstall = f"""
    {common_vars}
    PURGE=0
    systemctl() {{ return 0; }}
    uninstall_service
    """
    res1 = run_setup_snippet(code_uninstall)

    # Assert
    # The app and service unit are removed while configuration, backups, and include stay
    assert res1.returncode == 0
    assert not install_dir.exists()
    assert not (systemd_dir / "samba-nice-webui.service").exists()
    assert env_file.exists()
    assert smb_webui_conf.exists()
    assert backup_dir.exists()
    assert f"include = {smb_webui_conf.as_posix()}" in smb_conf.read_text()

    # Act
    # Run an uninstall with purge enabled
    code_purge = f"""
    {common_vars}
    PURGE=1
    systemctl() {{ return 0; }}
    testparm() {{ return 0; }}
    uninstall_service
    """
    res2 = run_setup_snippet(code_purge)

    # Assert
    # Configuration, backups, and the include line are all removed
    assert res2.returncode == 0
    assert not env_dir.exists()
    assert not smb_webui_conf.exists()
    assert not backup_dir.exists()
    assert f"include = {smb_webui_conf.as_posix()}" not in smb_conf.read_text()
