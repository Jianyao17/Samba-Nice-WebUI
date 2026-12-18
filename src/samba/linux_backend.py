import logging
import os
import signal
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.core.backup import BackupManager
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
    Local Samba backend for Linux hosts and the all-in-one container.
    Writes managed shares to the include file, validates with `testparm`,
    and reloads `smbd` with SIGHUP using the configured PID file.
    """

    def __init__(
        self,
        include_conf_path: Path,
        pid_file: Path,
        backup_manager: BackupManager,
    ):
        self.pid_file = pid_file
        self.include_conf_path = include_conf_path
        self.backup_manager = backup_manager
        self.last_reloaded_at: Optional[datetime] = None

        self.include_conf_path.parent.mkdir(parents=True, exist_ok=True)

    def get_status(self) -> ServerStatus:
        if not self.pid_file.exists():
            return ServerStatus(
                is_running=False,
                shares_count=len(self.list_shares()),
                last_reloaded_at=self.last_reloaded_at,
            )

        # A malformed, dead, or inaccessible PID means the daemon is stopped.
        try:
            pid = int(self.pid_file.read_text(encoding="utf-8").strip())
            os.kill(pid, 0)
            is_running = True
        except (ValueError, OSError):
            is_running = False
            pid = None

        return ServerStatus(
            is_running=is_running,
            pid=pid,
            shares_count=len(self.list_shares()),
            last_reloaded_at=self.last_reloaded_at,
        )

    def list_shares(self) -> list[ShareConfig]:
        if not self.include_conf_path.exists():
            return []

        return parse_conf_file(self.include_conf_path)

    def get_share(self, name: str) -> Optional[ShareConfig]:
        clean_name = name.strip().lower()
        for share in self.list_shares():
            if share.name.lower() == clean_name:
                return share

        return None

    def validate_config(self, conf_file_path: Path) -> ValidationResult:
        try:
            result = subprocess.run(
                ["testparm", "-s", str(conf_file_path)],
                capture_output=True,
                text=True,
                check=False,
            )

            # testparm exits non-zero when the configuration is invalid.
            is_valid = result.returncode == 0
            message = result.stdout if is_valid else result.stderr
            return ValidationResult(is_valid=is_valid, message=message.strip())

        except FileNotFoundError:
            return ValidationResult(
                is_valid=False,
                message=(
                    "Binary 'testparm' not found. "
                    "Use the official Docker image or install samba-common-bin."
                ),
            )

    def save_share(
        self,
        share: ShareConfig,
        original_name: Optional[str] = None,
    ) -> ValidationResult:
        # Validate the change before touching the include file
        try:
            plan = prepare_share_save(self.list_shares(), share, original_name)
        except ShareMutationError as exc:
            return ValidationResult(is_valid=False, message=str(exc))

        saved_share = plan.share
        saved_share.conf_file = self.include_conf_path.name
        original_display = original_name.strip() if original_name else None

        # Write and validate a temp file, then replace it atomically
        temp_file = self._write_temp_file(plan.shares)
        val_result = self.validate_config(temp_file)
        if not val_result.is_valid:
            temp_file.unlink(missing_ok=True)
            return val_result

        # Keep the previous state in history before replacing the include file.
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
        temp_file.replace(self.include_conf_path)

        self.reload_service()

        if plan.is_rename:
            after_description = f"Renamed share '{original_display}' to '{saved_share.name}'"
            message = f"Share '{original_display}' renamed to '{saved_share.name}' and applied."
        elif original_display is not None:
            after_description = f"Updated share '{saved_share.name}'"
            message = f"Share '{saved_share.name}' updated and applied."
        else:
            after_description = f"Saved share '{saved_share.name}'"
            message = f"Share '{saved_share.name}' created and applied."
        self.backup_manager.create_snapshot(after_description)

        return ValidationResult(is_valid=True, message=message)

    def delete_share(self, name: str) -> bool:
        clean_name = sanitize_share_name(name)
        current_shares = self.list_shares()

        remaining_shares = [s for s in current_shares if s.name.lower() != clean_name.lower()]
        if len(remaining_shares) == len(current_shares):
            return False

        # Write and validate the remaining shares before committing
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

        self.backup_manager.create_snapshot(
            f"Configuration before deleting share '{clean_name}'"
        )
        temp_file.replace(self.include_conf_path)

        self.reload_service()
        self.backup_manager.create_snapshot(f"Deleted share '{clean_name}'")
        return True

    def reload_service(self) -> bool:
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

        try:
            # SIGHUP reloads the config without restarting smbd.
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
