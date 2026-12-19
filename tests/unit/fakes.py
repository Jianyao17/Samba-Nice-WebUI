from src.core.models import (
    SambaGroup,
    SambaUser,
    ServerStatus,
    ShareConfig,
    ValidationResult,
)


class FakeSambaBackend:
    """Minimal Samba backend double for UI tests."""

    def __init__(
        self,
        *,
        status: ServerStatus | None = None,
        shares: list[ShareConfig] | None = None,
        save_message: str = "Share saved.",
    ):
        self._status = status or ServerStatus(is_running=False)
        self._shares = list(shares or [])
        self._save_message = save_message
        self.get_status_calls = 0
        self.reload_calls = 0
        self.saved: list[tuple[ShareConfig, str | None]] = []
        self.deleted: list[str] = []
        self.delete_result = True

    def get_status(self) -> ServerStatus:
        """Return the configured server status and count the call."""
        self.get_status_calls += 1
        return self._status

    def list_shares(self) -> list[ShareConfig]:
        """Return a shallow copy of the configured shares."""
        return list(self._shares)

    def get_share(self, name: str) -> ShareConfig | None:
        """Find a share by case-insensitive name."""
        for share in self._shares:
            if share.name.lower() == name.lower():
                return share
        return None

    def save_share(
        self,
        share: ShareConfig,
        original_name: str | None = None,
    ) -> ValidationResult:
        """Record a share save and return a successful validation result."""
        self.saved.append((share, original_name))
        return ValidationResult(is_valid=True, message=self._save_message)

    def delete_share(self, name: str) -> bool:
        """Record a share deletion and return the configured result."""
        self.deleted.append(name)
        return self.delete_result

    def validate_config(self, conf_file_path) -> ValidationResult:
        """Return a successful validation result for UI tests."""
        return ValidationResult(is_valid=True, message="Validation stubbed.")

    def reload_service(self) -> bool:
        """Count and acknowledge a service reload."""
        self.reload_calls += 1
        return True


class FakeUserBackend:
    """Minimal Samba user backend double exposing users and groups."""

    def __init__(self):
        self.list_users_calls = 0
        self.list_groups_calls = 0

    def list_users(self) -> list[SambaUser]:
        """Return fixed users and count the call."""
        self.list_users_calls += 1
        return [SambaUser(username="alice"), SambaUser(username="bob")]

    def list_groups(self) -> list[SambaGroup]:
        """Return one fixed group and count the call."""
        self.list_groups_calls += 1
        return [SambaGroup(name="staff", gid=1000)]
