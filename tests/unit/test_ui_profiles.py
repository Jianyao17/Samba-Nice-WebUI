from datetime import datetime

import pytest
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from src.config import settings
from src.core.models import (
    SambaGroup,
    SambaUser,
    ServerStatus,
    ShareConfig,
    ValidationResult,
)
from src.ui import dashboard_page, layout
from src.ui.shares import shares_dialogs, shares_page


class _FakeBackend:
    """
    Minimal Samba backend double for UI tests.
    """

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
        self.get_status_calls += 1
        return self._status

    def list_shares(self) -> list[ShareConfig]:
        return list(self._shares)

    def get_share(self, name: str) -> ShareConfig | None:
        for share in self._shares:
            if share.name.lower() == name.lower():
                return share
        return None

    def save_share(
        self,
        share: ShareConfig,
        original_name: str | None = None,
    ) -> ValidationResult:
        self.saved.append((share, original_name))
        return ValidationResult(is_valid=True, message=self._save_message)

    def delete_share(self, name: str) -> bool:
        self.deleted.append(name)
        return self.delete_result

    def validate_config(self, conf_file_path) -> ValidationResult:
        return ValidationResult(is_valid=True, message="Validation stubbed.")

    def reload_service(self) -> bool:
        self.reload_calls += 1
        return True


class _FakeUserBackend:
    """
    Minimal Samba user backend double exposing users and groups.
    """

    def __init__(self):
        self.list_users_calls = 0
        self.list_groups_calls = 0

    def list_users(self) -> list[SambaUser]:
        self.list_users_calls += 1
        return [SambaUser(username="alice"), SambaUser(username="bob")]

    def list_groups(self) -> list[SambaGroup]:
        self.list_groups_calls += 1
        return [SambaGroup(name="staff", gid=1000)]


def _authenticate(monkeypatch) -> None:
    monkeypatch.setattr(layout, "is_authenticated", lambda: True)


def test_header_status_reports_running_and_stopped():
    running = layout.build_header_status(
        _FakeBackend(status=ServerStatus(is_running=True, pid=4321))
    )
    assert running.badge_color == "positive"
    assert running.mobile_text == "Running"
    assert running.desktop_text == "smbd: PID 4321"

    stopped = layout.build_header_status(
        _FakeBackend(status=ServerStatus(is_running=False))
    )
    assert stopped.badge_color == "negative"
    assert stopped.mobile_text == "Stopped"
    assert stopped.desktop_text == "smbd: stopped"


def test_dashboard_and_shares_descriptions():
    assert "Samba daemon status" in dashboard_page.dashboard_description()
    assert shares_page.shares_page_description("smb.webui.conf") == (
        "Configure and manage Samba shares stored in smb.webui.conf. "
        "Changes are validated and applied immediately."
    )


@pytest.mark.asyncio
async def test_layout_renders_navigation_header_and_reload(monkeypatch):
    _authenticate(monkeypatch)
    backend = _FakeBackend(status=ServerStatus(is_running=True, pid=4321))

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            with layout.page_layout("Dashboard", backend, show_title=False):
                ui.label("Page content")

        await user.open("/")
        await user.should_see("Users")
        await user.should_see("Running")
        await user.should_see("smbd: PID 4321")
        await user.should_see("Reload Samba Daemon")
        await user.should_see("Dashboard")
        await user.should_see("Page content")

    assert backend.get_status_calls >= 1


@pytest.mark.asyncio
async def test_layout_shows_stopped_status(monkeypatch):
    _authenticate(monkeypatch)
    backend = _FakeBackend(status=ServerStatus(is_running=False))

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            with layout.page_layout("Dashboard", backend, show_title=False):
                ui.label("Page content")

        await user.open("/")
        await user.should_see("Stopped")
        await user.should_see("smbd: stopped")
        await user.should_see("Reload Samba Daemon")


@pytest.mark.asyncio
async def test_dashboard_shows_daemon_and_reload_cards(monkeypatch):
    _authenticate(monkeypatch)
    backend = _FakeBackend(
        status=ServerStatus(
            is_running=True,
            pid=4321,
            last_reloaded_at=datetime(2026, 1, 2, 12, 34, 56),
        ),
        shares=[ShareConfig(name="docs", path="/storage/docs")],
    )

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            dashboard_page.create_dashboard_page(backend)

        await user.open("/")
        await user.should_see("Daemon Status")
        await user.should_see("Running")
        await user.should_see("PID: 4321")
        await user.should_see("Last Reload")
        await user.should_see("12:34:56")
        await user.should_see("Via SIGHUP reload")
        await user.should_see("Active Samba Shares")
        await user.should_see("Total Shares")
        await user.should_see("Storage Roots")
        await user.should_not_see("Configuration File")
        await user.should_not_see("Host applies changes automatically")
        await user.should_not_see("Configured Samba Shares")

    assert backend.get_status_calls >= 1


@pytest.mark.asyncio
async def test_dashboard_shows_stopped_and_never_reload(monkeypatch):
    _authenticate(monkeypatch)
    backend = _FakeBackend(status=ServerStatus(is_running=False))

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            dashboard_page.create_dashboard_page(backend)

        await user.open("/")
        await user.should_see("Stopped")
        await user.should_see("PID: N/A")
        await user.should_see("Never")
        await user.should_see("No Samba shares configured yet.")


@pytest.mark.asyncio
async def test_share_dialog_offers_samba_suggestions_and_root_guidance(monkeypatch):
    _authenticate(monkeypatch)
    share = ShareConfig(
        name="docs",
        path="/storage/docs",
        valid_users="alice, @legacy",
        write_list="bob",
    )
    backend = _FakeBackend()
    user_backend = _FakeUserBackend()

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_dialogs.open_share_dialog(
                share,
                backend,
                dir_manager=object(),
                on_saved=lambda: None,
                user_backend=user_backend,
            )

        await user.open("/")
        await user.should_see("Valid Users (optional)")
        await user.should_see("Write List (optional)")
        await user.should_see("Pick Samba users or @groups.")
        await user.should_see("Samba writes files as root")
        await user.should_not_see("managed on the host")
        selects = user.find(kind=ui.select).elements
        by_label = {select.props["label"]: select for select in selects}
        valid_select = by_label["Valid Users (optional)"]
        write_select = by_label["Write List (optional)"]

        expected_options = sorted(["alice", "bob", "@staff", "@legacy"])
        assert valid_select.options == expected_options
        assert write_select.options == expected_options
        assert valid_select.value == ["alice", "@legacy"]
        assert write_select.value == ["bob"]
        assert valid_select.props.get("use-chips")
        assert valid_select.props.get("use-input") is True
        assert valid_select.props.get("new-value-mode") == "add-unique"

    assert user_backend.list_users_calls == 1
    assert user_backend.list_groups_calls == 1


@pytest.mark.asyncio
async def test_delete_dialog_reloads_samba_and_reports_success(monkeypatch):
    _authenticate(monkeypatch)
    share = ShareConfig(name="docs", path="/storage/docs")
    backend = _FakeBackend()
    completed: list[bool] = []

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_dialogs.open_delete_dialog(
                share,
                backend,
                on_done=lambda: completed.append(True),
            )

        await user.open("/")
        await user.should_see("reloads Samba")
        await user.should_see("NOT deleted")
        await user.should_not_see("host-side reload")
        user.find(kind=ui.button, content="Delete").click()
        await user.should_see("Share 'docs' deleted successfully.")
        await user.should_not_see("host-side reload")

    assert backend.deleted == ["docs"]
    assert completed == [True]


@pytest.mark.asyncio
async def test_shares_page_uses_applied_description_and_suggestions(
    monkeypatch,
    tmp_path,
):
    _authenticate(monkeypatch)
    include_path = tmp_path / "smb.webui.conf"
    include_path.write_text("[docs]\npath = /storage/docs\n", encoding="utf-8")
    monkeypatch.setattr(settings, "samba_include_conf_path", include_path)
    backend = _FakeBackend(shares=[ShareConfig(name="docs", path="/storage/docs")])
    user_backend = _FakeUserBackend()

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_page.create_shares_page(
                backend,
                dir_manager=object(),
                user_backend=user_backend,
            )

        await user.open("/")
        await user.should_see("applied immediately")
        await user.should_not_see("host-side reload")
        await user.should_see("Users")

        user.find(kind=ui.button, content="Add Share").click()
        await user.should_see("Valid Users (optional)")
        await user.should_see("Write List (optional)")
        await user.should_see("Pick Samba users or @groups.")
        await user.should_see("Samba writes files as root")
        await user.should_not_see("managed on the host")

    assert user_backend.list_users_calls == 1
    assert user_backend.list_groups_calls == 1
