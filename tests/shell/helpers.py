from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALL_SCRIPT = REPO_ROOT / "scripts" / "setup.sh"
INIT_SCRIPT = REPO_ROOT / "scripts" / "container-init.sh"
ENTRYPOINT_SCRIPT = REPO_ROOT / "scripts" / "docker-entrypoint.sh"


def bash_path() -> str | None:
    """Return the host bash path when running on Linux."""
    if not sys.platform.startswith("linux"):
        return None
    return shutil.which("bash")


def require_bash() -> str:
    """Return the host bash path or skip when shell tests cannot run."""
    executable = bash_path()
    if not executable:
        pytest.skip("Shell script tests require Linux with bash")
    return executable


def run_bash_snippet(
    snippet: str,
    *,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Run a bash snippet and return decoded stdout and stderr."""
    executable = require_bash()
    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)
    normalized = snippet.replace("\r\n", "\n").replace("\r", "\n")
    result = subprocess.run(
        [executable, "--norc", "--noprofile"],
        input=normalized.encode("utf-8"),
        capture_output=True,
        env=proc_env,
        cwd=cwd or REPO_ROOT,
        timeout=timeout,
    )
    return subprocess.CompletedProcess(
        args=result.args,
        returncode=result.returncode,
        stdout=result.stdout.decode("utf-8", errors="replace"),
        stderr=result.stderr.decode("utf-8", errors="replace"),
    )


def run_setup_snippet(
    snippet: str,
    *,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Source setup.sh and then run a test snippet."""
    source_line = f'source "{INSTALL_SCRIPT.as_posix()}"\n'
    return run_bash_snippet(
        source_line + snippet,
        cwd=cwd,
        env=env,
        timeout=timeout,
    )


def run_script(
    script: Path,
    *args: str,
    timeout: int = 10,
) -> subprocess.CompletedProcess[str]:
    """Run a bash script directly with arguments."""
    executable = require_bash()
    return subprocess.run(
        [executable, str(script), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
