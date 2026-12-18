import os
import signal
import logging
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.core.backup import BackupManager
from src.core.deployment import (
    DeploymentProfile,
    ProfileCapabilities,
    capabilities_for,
)
from src.core.models import ServerStatus, ShareConfig, ValidationResult
from src.samba.backend import SambaBackend
from src.samba.parser import (
    parse_conf_file,
    sanitize_share_name,
    serialize_all_shares,
)
from src.samba.share_ops import ShareMutationError, prepare_share_save


logger = logging.getLogger(__name__)


class LinuxHostSambaBackend(SambaBackend):
    """
    Production Samba backend for Linux hosts.

    Interacts directly with host Linux filesystem mounts and daemons:
    - Writes shares to a dedicated include configuration file (e.g. smb.webui.conf).
    - Validates configuration using local 'testparm' binary without invoking a shell.
    - In the host profile, sends SIGHUP to the smbd daemon PID to reload configuration
      without downtime and reports daemon status from the PID file.
    - In the docker profile, acts as a configuration writer only: it never reads a
      PID file or signals a daemon and leaves reloading to the host.
    - Captures timestamped backups prior to applying modifications.
    """

    def __init__(
        self,
        include_conf_path: Path,
        pid_file: Path,
        backup_manager: BackupManager,
        capabilities: Optional[ProfileCapabilities] = None,
    ):
        # 1. Initialize file references, backup manager, and profile capabilities
        self.pid_file = pid_file
        self.include_conf_path = include_conf_path
        self.backup_manager = backup_manager
        self.capabilities = (
            capabilities
            if capabilities is not None
            else capabilities_for(DeploymentProfile.HOST)
        )
        self.last_reloaded_at: Optional[datetime] = None

        self.include_conf_path.parent.mkdir(parents=True, exist_ok=True)

    def get_status(self) -> ServerStatus:
        # 1. The docker profile never inspects a PID file or reports a stopped daemon
        if not self.capabilities.daemon_control:
            return ServerStatus(
                is_running=False,
                shares_count=len(self.list_shares()),
                last_reloaded_at=self.last_reloaded_at,
            )

        # 2. Check if the PID file exists
        if not self.pid_file.exists():
            return ServerStatus(
                is_running=False,
                shares_count=len(self.list_shares()),
                last_reloaded_at=self.last_reloaded_at
            )

        try:
            # 3. Read PID and check if process is currently alive
            pid = int(self.pid_file.read_text().strip())
            os.kill(pid, 0)
            is_running = True
        except (ValueError, ProcessLookupError, PermissionError):
            is_running = False
            pid = None

        # 4. Return aggregated daemon status
        return ServerStatus(
            is_running=is_running,
            pid=pid,
            shares_count=len(self.list_shares()),
            last_reloaded_at=self.last_reloaded_at
        )

    def list_shares(self) -> list[ShareConfig]:
        # 1. Parse all shares contained in the dedicated include file
        if not self.include_conf_path.exists():
            return []

        return parse_conf_file(self.include_conf_path)

    def get_share(self, name: str) -> Optional[ShareConfig]:
        # 1. Locate specific share configuration by name
        clean_name = name.strip().lower()
        for share in self.list_shares():
            if share.name.lower() == clean_name:
                return share

        return None

    def validate_config(self, conf_file_path: Path) -> ValidationResult:
        # 1. Run testparm binary without invoking a shell
        try:
            result = subprocess.run(
                ["testparm", "-s", str(conf_file_path)],
                capture_output=True,
                text=True,
                check=False
            )

            is_valid = result.returncode == 0
            message = result.stdout if is_valid else result.stderr
            return ValidationResult(is_valid=is_valid, message=message.strip())

        except FileNotFoundError:
            return ValidationResult(
                is_valid=False,
                message=(
                    "Binary 'testparm' not found. "
                    "Install samba-common-bin on the host."
                )
            )

    def save_share(
        self,
        share: ShareConfig,
        original_name: Optional[str] = None,
    ) -> ValidationResult:
        # 1. Build a validated create/update/rename plan (duplicate-safe)
        try:
            plan = prepare_share_save(self.list_shares(), share, original_name)
        except ShareMutationError as exc:
            return ValidationResult(is_valid=False, message=str(exc))

        saved_share = plan.share
        saved_share.conf_file = self.include_conf_path.name
        original_display = original_name.strip() if original_name else None

        # 2. Write entire updated configuration to temporary file
        temp_file = self._write_temp_file(plan.shares)

        # 3. Validate configuration syntax via testparm
        val_result = self.validate_config(temp_file)
        if not val_result.is_valid:
            temp_file.unlink(missing_ok=True)
            return val_result

        # 4. Snapshot the current state before committing changes
        if plan.is_rename:
            before_description = (
                f"Configuration before renaming share '{original_display}' "
                f"to '{saved_share.name}'"
            )
        elif original_display is not None:
            before_description = f"Configuration before updating share '{saved_share.name}'"
        else:
            before_description = f"Configuration before saving share '{saved_share.name}'"
        self.backup_manager.create_snapshot(before_description)

        # 5. Atomically replace dedicated include configuration file
        temp_file.replace(self.include_conf_path)

        # 6. Reload only when this profile controls the Samba daemon
        if self.capabilities.daemon_control:
            self.reload_service()

        # 7. Record the resulting configuration as a history entry
        if plan.is_rename:
            after_description = f"Renamed share '{original_display}' to '{saved_share.name}'"
        elif original_display is not None:
            after_description = f"Updated share '{saved_share.name}'"
        else:
            after_description = f"Saved share '{saved_share.name}'"
        self.backup_manager.create_snapshot(after_description)

        # 8. Return a message describing the applied or saved operation
        if plan.is_rename:
            action = f"Share '{original_display}' renamed to '{saved_share.name}'"
        elif original_display is not None:
            action = f"Share '{saved_share.name}' updated"
        else:
            action = f"Share '{saved_share.name}' created"

        if self.capabilities.daemon_control:
            message = f"{action} and applied."
        else:
            message = f"{action} and saved for host-side reload."

        return ValidationResult(is_valid=True, message=message)

    def delete_share(self, name: str) -> bool:
        # 1. Sanitize requested share name
        clean_name = sanitize_share_name(name)
        current_shares = self.list_shares()

        remaining_shares = [s for s in current_shares if s.name.lower() != clean_name.lower()]
        if len(remaining_shares) == len(current_shares):
            return False

        # 2. Write remaining shares to a temporary file and validate before commit
        temp_file = self._write_temp_file(remaining_shares)
        val_result = self.validate_config(temp_file)
        if not val_result.is_valid:
            temp_file.unlink(missing_ok=True)
            logger.warning(
                "Cannot delete share '%s': %s",
                clean_name,
                val_result.message,
            )
            return False

        # 3. Snapshot the current state before deletion
        self.backup_manager.create_snapshot(f"Configuration before deleting share '{clean_name}'")

        # 4. Atomically replace the dedicated include configuration file
        temp_file.replace(self.include_conf_path)

        # 5. Reload only when this profile controls the Samba daemon
        if self.capabilities.daemon_control:
            self.reload_service()

        # 6. Record the resulting configuration as a history entry
        self.backup_manager.create_snapshot(f"Deleted share '{clean_name}'")
        return True

    def reload_service(self) -> bool:
        # 1. The docker profile only writes configuration; the host reloads Samba
        if not self.capabilities.daemon_control:
            return False

        # 2. Read the master smbd PID from the configured PID file
        try:
            pid = int(self.pid_file.read_text(encoding="utf-8").strip())
        except FileNotFoundError:
            logger.warning(
                "Cannot reload smbd: PID file %s does not exist. "
                "Verify SAMBA_PID_FILE points at the smbd PID file written "
                "by the running daemon.",
                self.pid_file,
            )
            return False
        except (ValueError, OSError) as exc:
            logger.warning(
                "Cannot read the smbd PID from %s: %s",
                self.pid_file,
                exc,
            )
            return False

        if pid <= 0:
            logger.warning(
                "Cannot reload smbd: PID file %s contains an invalid PID %d.",
                self.pid_file,
                pid,
            )
            return False

        # 3. Send SIGHUP so smbd re-reads its configuration without downtime
        try:
            os.kill(pid, signal.SIGHUP)
        except PermissionError as exc:
            logger.warning(
                "Cannot signal smbd (PID %d): %s. Run the WebUI as root or "
                "as a user permitted to signal the smbd process.",
                pid,
                exc,
            )
            return False
        except OSError as exc:
            logger.warning(
                "Cannot signal smbd (PID %d) from PID file %s: %s. "
                "Verify the PID file belongs to a live smbd process that "
                "this WebUI process can signal.",
                pid,
                self.pid_file,
                exc,
            )
            return False

        self.last_reloaded_at = datetime.now()
        return True

    def _write_temp_file(self, shares: list[ShareConfig]) -> Path:
        """
        Serialize shares into the temporary replacement file for validation.
        """
        temp_file = self.include_conf_path.with_name(
            f".tmp_{self.include_conf_path.name}"
        )
        temp_file.write_text(serialize_all_shares(shares), encoding="utf-8")
        return temp_file
