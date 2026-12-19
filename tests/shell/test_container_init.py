from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from test_installer import BASH_BIN, to_bash_path


REPO_ROOT = Path(__file__).resolve().parents[2]
INIT_SCRIPT = to_bash_path(REPO_ROOT / "scripts" / "container-init.sh")
ENTRYPOINT_SCRIPT = to_bash_path(REPO_ROOT / "scripts" / "docker-entrypoint.sh")


def _run_snippet(snippet: str) -> subprocess.CompletedProcess[str]:
    """
    Run a bash snippet without path rewriting so test fixtures stay intact.
    """
    if not BASH_BIN:
        pytest.skip("Bash is unavailable or non-functional on this host")

    res = subprocess.run(
        [BASH_BIN, "--norc", "--noprofile"],
        input=snippet.encode("utf-8"),
        capture_output=True,
        cwd=REPO_ROOT,
        timeout=30,
    )
    return subprocess.CompletedProcess(
        args=res.args,
        returncode=res.returncode,
        stdout=res.stdout.decode("utf-8", errors="replace"),
        stderr=res.stderr.decode("utf-8", errors="replace"),
    )


def _init_env(tmp: str, *, pid_file: str | None = None) -> str:
    pid_path = pid_file or f"{tmp}/run/smbd.pid"
    assignments = [
        f'CONTAINER_ETC_DIR="{tmp}/etc"',
        f'CONTAINER_ETC_DEFAULTS_DIR="{tmp}/defaults"',
        f'SAMBA_CONF="{tmp}/samba/smb.conf"',
        f'SAMBA_INCLUDE_CONF_PATH="{tmp}/samba/smb.webui.conf"',
        f'SAMBA_BACKUP_DIR="{tmp}/samba/.backups"',
        f'SAMBA_PID_FILE="{pid_path}"',
        f'CONTAINER_SAMBA_RUN_DIR="{tmp}/run"',
        f'CONTAINER_STORAGE_DIR="{tmp}/storage"',
        f'CONTAINER_SAMBA_STATE_DIR="{tmp}/state"',
        f'CONTAINER_SAMBA_CACHE_DIR="{tmp}/cache"',
    ]
    return "export " + " ".join(assignments)


def test_seeds_empty_etc_from_defaults_and_preserves_later_state():
    snippet = f"""
        set -Eeuo pipefail
        tmp="$(mktemp -d)"
        trap 'rm -rf "$tmp"' EXIT
        mkdir -p "$tmp/defaults/sub" "$tmp/defaults/samba" "$tmp/etc/sub"
        printf 'root:x:0:0:root:/root:/bin/bash\\n' > "$tmp/defaults/passwd"
        printf 'root:x:0:\\n' > "$tmp/defaults/group"
        printf 'root:*:19000:0:99999:7:::\\n' > "$tmp/defaults/shadow"
        chmod 640 "$tmp/defaults/shadow"
        printf 'snapshot-hosts\\n' > "$tmp/defaults/hosts"
        printf 'snapshot-hostname\\n' > "$tmp/defaults/hostname"
        printf 'nameserver 1.1.1.1\\n' > "$tmp/defaults/resolv.conf"
        printf 'default smb\\n' > "$tmp/defaults/samba/smb.conf"
        printf 'nested-default\\n' > "$tmp/defaults/sub/file"
        ln -s sub/file "$tmp/defaults/linkfile"
        printf 'existing-group\\n' > "$tmp/etc/group"
        printf 'keep-existing\\n' > "$tmp/etc/sub/existing"

        {_init_env("$tmp")}
        bash "{INIT_SCRIPT}"

        test -f "$tmp/etc/passwd"
        test -f "$tmp/etc/shadow"
        test "$(stat -c %a "$tmp/etc/shadow")" = "640"
        test -d "$tmp/state/private"
        test ! -e "$tmp/etc/samba"
        test ! -e "$tmp/etc/hosts"
        test ! -e "$tmp/etc/hostname"
        test ! -e "$tmp/etc/resolv.conf"
        test -L "$tmp/etc/linkfile"
        test "$(cat "$tmp/etc/group")" = "existing-group"
        test "$(cat "$tmp/etc/sub/file")" = "nested-default"
        test "$(cat "$tmp/etc/sub/existing")" = "keep-existing"

        # Later starts preserve existing accounts and are not reseeded
        printf 'root:x:0:0:root:/root:/bin/bash\\nnewuser:x:1001:1001::/home/newuser:/bin/bash\\n' > "$tmp/etc/passwd"
        printf 'changed-default-password\\n' > "$tmp/defaults/passwd"
        printf 'keep-marker\\n' > "$tmp/etc/custom-marker"

        {_init_env("$tmp")}
        bash "{INIT_SCRIPT}"

        grep -q 'newuser' "$tmp/etc/passwd"
        test "$(cat "$tmp/etc/custom-marker")" = "keep-marker"
        test "$(grep -c "^   include = $tmp/samba/smb.webui.conf$" "$tmp/samba/smb.conf")" = "1"
        echo "SEED_OK"
    """
    res = _run_snippet(snippet)
    assert res.returncode == 0, res.stderr + res.stdout
    assert "SEED_OK" in res.stdout


def test_smb_conf_creation_and_include_insertion():
    snippet = f"""
        set -Eeuo pipefail
        tmp="$(mktemp -d)"
        trap 'rm -rf "$tmp"' EXIT
        mkdir -p "$tmp/defaults" "$tmp/etc" "$tmp/samba"
        printf 'root:x:0:0:root:/root:/bin/bash\\n' > "$tmp/defaults/passwd"

        # 1. Missing smb.conf creates a minimal standalone configuration
        {_init_env("$tmp")}
        bash "{INIT_SCRIPT}"
        test -f "$tmp/samba/smb.conf"
        grep -q '^\\[global\\]$' "$tmp/samba/smb.conf"
        test "$(grep -c "include = $tmp/samba/smb.webui.conf" "$tmp/samba/smb.conf")" = "1"
        test "$(tail -n 1 "$tmp/samba/smb.conf")" = "   include = $tmp/samba/smb.webui.conf"

        # 2. Existing smb.conf without the include gets it as the last [global] directive
        cat > "$tmp/samba/smb.conf" <<'EOF'
[global]
   workgroup = WORKGROUP
   server string = Custom Server

[existing]
   path = /storage/existing
   read only = yes
EOF
        bash "{INIT_SCRIPT}"
        grep -q '^   server string = Custom Server$' "$tmp/samba/smb.conf"
        grep -q '^\\[existing\\]$' "$tmp/samba/smb.conf"
        test "$(grep -c "include = $tmp/samba/smb.webui.conf" "$tmp/samba/smb.conf")" = "1"
        awk '
            /^   server string = Custom Server$/ {{ server=NR }}
            /^   include = / {{ include=NR }}
            /^\\[existing\\]$/ {{ existing=NR }}
            END {{ exit(server < include && include < existing ? 0 : 1) }}
        ' "$tmp/samba/smb.conf"

        # 3. Already present include is not duplicated and content is unchanged
        cp "$tmp/samba/smb.conf" "$tmp/samba/expected.conf"
        bash "{INIT_SCRIPT}"
        cmp -s "$tmp/samba/smb.conf" "$tmp/samba/expected.conf"

        # 4. File without [global] gets a new [global] section with the include
        cat > "$tmp/samba/smb.conf" <<'EOF'
[existing]
   path = /storage/existing
EOF
        bash "{INIT_SCRIPT}"
        test "$(head -n 1 "$tmp/samba/smb.conf")" = "[global]"
        grep -q "^   include = $tmp/samba/smb.webui.conf$" "$tmp/samba/smb.conf"
        grep -q '^\\[existing\\]$' "$tmp/samba/smb.conf"

        # 5. Custom PID filename points at smbd.pid through a symlink
        {_init_env("$tmp", pid_file="$tmp/run/custom.pid")}
        bash "{INIT_SCRIPT}"
        test -L "$tmp/run/custom.pid"
        test "$(readlink "$tmp/run/custom.pid")" = "$tmp/run/smbd.pid"
        echo "CONF_OK"
    """
    res = _run_snippet(snippet)
    assert res.returncode == 0, res.stderr + res.stdout
    assert "CONF_OK" in res.stdout


def test_entrypoint_pytest_only_execs_command_without_initialization():
    snippet = f"""
        set -Eeuo pipefail
        tmp="$(mktemp -d)"
        trap 'rm -rf "$tmp"' EXIT
        CONTAINER_ETC_DIR="$tmp/missing-etc" \\
        CONTAINER_ETC_DEFAULTS_DIR="$tmp/missing-defaults" \\
        PYTEST_ONLY=1 \\
        bash "{ENTRYPOINT_SCRIPT}" echo "PYTEST_ONLY_OK"
    """
    res = _run_snippet(snippet)
    assert res.returncode == 0, res.stderr + res.stdout
    assert "PYTEST_ONLY_OK" in res.stdout
