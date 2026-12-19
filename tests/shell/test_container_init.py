from __future__ import annotations

from pathlib import Path

from helpers import ENTRYPOINT_SCRIPT, INIT_SCRIPT, run_bash_snippet


def _init_env(tmp: Path, *, pid_file: Path | None = None) -> str:
    """Build exported container path variables for a test workspace."""
    pid_path = pid_file or tmp / "run" / "smbd.pid"
    tmp_str = tmp.as_posix()
    assignments = [
        f'CONTAINER_ETC_DIR="{tmp_str}/etc"',
        f'CONTAINER_ETC_DEFAULTS_DIR="{tmp_str}/defaults"',
        f'SAMBA_CONF="{tmp_str}/samba/smb.conf"',
        f'SAMBA_INCLUDE_CONF_PATH="{tmp_str}/samba/smb.webui.conf"',
        f'SAMBA_BACKUP_DIR="{tmp_str}/samba/.backups"',
        f'SAMBA_PID_FILE="{pid_path.as_posix()}"',
        f'CONTAINER_SAMBA_RUN_DIR="{tmp_str}/run"',
        f'CONTAINER_STORAGE_DIR="{tmp_str}/storage"',
        f'CONTAINER_SAMBA_STATE_DIR="{tmp_str}/state"',
        f'CONTAINER_SAMBA_CACHE_DIR="{tmp_str}/cache"',
    ]
    return "export " + " ".join(assignments)


# Test Case 01 - Empty Etc Is Seeded From Defaults and Later State Is Preserved
#
# Precondition:
# 1. A temporary workspace is available for container initialization
def test_01_container_init_empty_etc_seeded_from_defaults_and_later_state_preserved_succeeds(tmp_path):

    # Arrange
    # Prepare the temporary workspace path referenced by the shell snippet
    tmp = tmp_path.as_posix()

    # Act
    # Run container-init twice: fresh seeding, then a later start with existing accounts
    snippet = f"""
        set -Eeuo pipefail
        mkdir -p "{tmp}/defaults/sub" "{tmp}/defaults/samba" "{tmp}/etc/sub"
        printf 'root:x:0:0:root:/root:/bin/bash\\n' > "{tmp}/defaults/passwd"
        printf 'root:x:0:\\n' > "{tmp}/defaults/group"
        printf 'root:*:19000:0:99999:7:::\\n' > "{tmp}/defaults/shadow"
        chmod 640 "{tmp}/defaults/shadow"
        printf 'snapshot-hosts\\n' > "{tmp}/defaults/hosts"
        printf 'snapshot-hostname\\n' > "{tmp}/defaults/hostname"
        printf 'nameserver 1.1.1.1\\n' > "{tmp}/defaults/resolv.conf"
        printf 'default smb\\n' > "{tmp}/defaults/samba/smb.conf"
        printf 'nested-default\\n' > "{tmp}/defaults/sub/file"
        ln -s sub/file "{tmp}/defaults/linkfile"
        printf 'existing-group\\n' > "{tmp}/etc/group"
        printf 'keep-existing\\n' > "{tmp}/etc/sub/existing"

        {_init_env(tmp_path)}
        bash "{INIT_SCRIPT.as_posix()}"

        test -f "{tmp}/etc/passwd"
        test -f "{tmp}/etc/shadow"
        test "$(stat -c %a "{tmp}/etc/shadow")" = "640"
        test -d "{tmp}/state/private"
        test ! -e "{tmp}/etc/samba"
        test ! -e "{tmp}/etc/hosts"
        test ! -e "{tmp}/etc/hostname"
        test ! -e "{tmp}/etc/resolv.conf"
        test -L "{tmp}/etc/linkfile"
        test "$(cat "{tmp}/etc/group")" = "existing-group"
        test "$(cat "{tmp}/etc/sub/file")" = "nested-default"
        test "$(cat "{tmp}/etc/sub/existing")" = "keep-existing"

        # Later starts preserve existing accounts and are not reseeded
        printf 'root:x:0:0:root:/root:/bin/bash\\nnewuser:x:1001:1001::/home/newuser:/bin/bash\\n' > "{tmp}/etc/passwd"
        printf 'changed-default-password\\n' > "{tmp}/defaults/passwd"
        printf 'keep-marker\\n' > "{tmp}/etc/custom-marker"

        {_init_env(tmp_path)}
        bash "{INIT_SCRIPT.as_posix()}"

        grep -q 'newuser' "{tmp}/etc/passwd"
        test "$(cat "{tmp}/etc/custom-marker")" = "keep-marker"
        test "$(grep -c "^   include = {tmp}/samba/smb.webui.conf$" "{tmp}/samba/smb.conf")" = "1"
        echo "SEED_OK"
    """
    res = run_bash_snippet(snippet)

    # Assert
    # Seeding copies defaults, preserves existing files, and skips reseeding later starts
    assert res.returncode == 0, res.stderr + res.stdout
    assert "SEED_OK" in res.stdout


# Test Case 02 - Smb Conf Is Created and Include Is Inserted Correctly
#
# Precondition:
# 1. A temporary workspace is available for container initialization
def test_02_container_init_smb_conf_created_and_include_inserted_succeeds(tmp_path):

    # Arrange
    # Prepare the temporary workspace path referenced by the shell snippet
    tmp = tmp_path.as_posix()

    # Act
    # Run container-init for missing, existing, duplicate, and no-global smb.conf cases
    snippet = f"""
        set -Eeuo pipefail
        mkdir -p "{tmp}/defaults" "{tmp}/etc" "{tmp}/samba"
        printf 'root:x:0:0:root:/root:/bin/bash\\n' > "{tmp}/defaults/passwd"

        # 1. Missing smb.conf creates a minimal standalone configuration
        {_init_env(tmp_path)}
        bash "{INIT_SCRIPT.as_posix()}"
        test -f "{tmp}/samba/smb.conf"
        grep -q '^\\[global\\]$' "{tmp}/samba/smb.conf"
        test "$(grep -c "include = {tmp}/samba/smb.webui.conf" "{tmp}/samba/smb.conf")" = "1"
        test "$(tail -n 1 "{tmp}/samba/smb.conf")" = "   include = {tmp}/samba/smb.webui.conf"

        # 2. Existing smb.conf without the include gets it as the last [global] directive
        cat > "{tmp}/samba/smb.conf" <<'EOF'
[global]
   workgroup = WORKGROUP
   server string = Custom Server

[existing]
   path = /storage/existing
   read only = yes
EOF
        bash "{INIT_SCRIPT.as_posix()}"
        grep -q '^   server string = Custom Server$' "{tmp}/samba/smb.conf"
        grep -q '^\\[existing\\]$' "{tmp}/samba/smb.conf"
        test "$(grep -c "include = {tmp}/samba/smb.webui.conf" "{tmp}/samba/smb.conf")" = "1"
        awk '
            /^   server string = Custom Server$/ {{ server=NR }}
            /^   include = / {{ include=NR }}
            /^\\[existing\\]$/ {{ existing=NR }}
            END {{ exit(server < include && include < existing ? 0 : 1) }}
        ' "{tmp}/samba/smb.conf"

        # 3. Already present include is not duplicated and content is unchanged
        cp "{tmp}/samba/smb.conf" "{tmp}/samba/expected.conf"
        bash "{INIT_SCRIPT.as_posix()}"
        cmp -s "{tmp}/samba/smb.conf" "{tmp}/samba/expected.conf"

        # 4. File without [global] gets a new [global] section with the include
        cat > "{tmp}/samba/smb.conf" <<'EOF'
[existing]
   path = /storage/existing
EOF
        bash "{INIT_SCRIPT.as_posix()}"
        test "$(head -n 1 "{tmp}/samba/smb.conf")" = "[global]"
        grep -q "^   include = {tmp}/samba/smb.webui.conf$" "{tmp}/samba/smb.conf"
        grep -q '^\\[existing\\]$' "{tmp}/samba/smb.conf"

        # 5. Custom PID filename points at smbd.pid through a symlink
        {_init_env(tmp_path, pid_file=tmp_path / "run" / "custom.pid")}
        bash "{INIT_SCRIPT.as_posix()}"
        test -L "{tmp}/run/custom.pid"
        test "$(readlink "{tmp}/run/custom.pid")" = "{tmp}/run/smbd.pid"
        echo "CONF_OK"
    """
    res = run_bash_snippet(snippet)

    # Assert
    # Every smb.conf scenario completes with the expected generated configuration
    assert res.returncode == 0, res.stderr + res.stdout
    assert "CONF_OK" in res.stdout


# Test Case 03 - Entrypoint with PYTEST_ONLY Execs the Command Without Initialization
#
# Precondition:
# 1. A temporary workspace path is available for missing container directories
def test_03_entrypoint_pytest_only_mode_execs_command_without_initialization_succeeds(tmp_path):

    # Arrange
    # Prepare the temporary workspace path referenced by the shell snippet
    tmp = tmp_path.as_posix()

    # Act
    # Run the entrypoint in PYTEST_ONLY mode with missing initialization directories
    snippet = f"""
        set -Eeuo pipefail
        CONTAINER_ETC_DIR="{tmp}/missing-etc" \\
        CONTAINER_ETC_DEFAULTS_DIR="{tmp}/missing-defaults" \\
        PYTEST_ONLY=1 \\
        bash "{ENTRYPOINT_SCRIPT.as_posix()}" echo "PYTEST_ONLY_OK"
    """
    res = run_bash_snippet(snippet)

    # Assert
    # The command runs without container initialization and prints its marker
    assert res.returncode == 0, res.stderr + res.stdout
    assert "PYTEST_ONLY_OK" in res.stdout
