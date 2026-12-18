from datetime import datetime

import pytest
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from src.config import settings
from src.core.deployment import (
    DeploymentProfile,
    ProfileCapabilities,
    capabilities_for,
)
from src.core.models import (
    SambaGroup,
    SambaUser,
    ServerStatus,
    ShareConfig,
    ValidationResult,
)
from src.ui import dashboard_page, layout
from src.ui.shares import shares_dialogs, shares_page


HOST = capabilities_for(DeploymentProfile.HOST)
DOCKER = capabilities_for(DeploymentProfile.DOCKER)

HOST_ACCESS_HELPER = (
    "Pick Samba users or @groups. Multiple selections are stored as a "
    "comma-separated list."
)
HOST_DELETE_CONFIRM = (
    "This removes the share configuration and reloads Samba. "
    "Files in the target folder are NOT deleted."
)


class _FakeBackend:
    """
    Minimal Samba backend double for UI tests.
    """

    def __init__(
        self,
        capabilities: ProfileCapabilities | None = None,
        *,
        status: ServerStatus | None = None,
        shares: list[ShareConfig] | None = None,
        forbid_status: bool = False,
        save_message: str = "Share saved.",
    ):
        self.capabilities = capabilities
        self._status = status or ServerStatus(is_running=False)
        self._shares = list(shares or [])
        self._forbid_status = forbid_status
        self._save_message = save_message
        self.get_status_calls = 0
        self.reload_calls = 0
        self.saved: list[tuple[ShareConfig, str | None]] = []
        self.deleted: list[str] = []
        self.delete_result = True

    def get_status(self) -> ServerStatus:
        self.get_status_calls += 1
        if self._forbid_status:
            raise AssertionError("get_status must not be called")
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

    def __init__(self, *, forbid_calls: bool = False):
        self.forbid_calls = forbid_calls
        self.list_users_calls = 0
        self.list_groups_calls = 0

    def list_users(self) -> list[SambaUser]:
        self.list_users_calls += 1
        if self.forbid_calls:
            raise AssertionError("list_users must not be called")
        return [SambaUser(username="alice"), SambaUser(username="bob")]

    def list_groups(self) -> list[SambaGroup]:
        self.list_groups_calls += 1
        if self.forbid_calls:
            raise AssertionError("list_groups must not be called")
        return [SambaGroup(name="staff", gid=1000)]


def _authenticate(monkeypatch) -> None:
    monkeypatch.setattr(layout, "is_authenticated", lambda: True)


# ---------------------------------------------------------------------------
# Pure helper coverage
# ---------------------------------------------------------------------------


def test_resolve_capabilities_uses_argument_backend_or_host_default():
    bare_backend = _FakeBackend(capabilities=None)
    docker_backend = _FakeBackend(capabilities=DOCKER)

    fallback = layout.resolve_capabilities(bare_backend)
    assert fallback.profile is DeploymentProfile.HOST
    assert fallback.user_management is True

    resolved_backend = layout.resolve_capabilities(docker_backend)
    assert resolved_backend == DOCKER
    assert resolved_backend.config_writer_only is True

    resolved_argument = layout.resolve_capabilities(docker_backend, HOST)
    assert resolved_argument == HOST
    assert resolved_argument.daemon_control is True


def test_nav_items_and_grid_columns_follow_profile():
    host_items = layout.visible_nav_items(HOST)
    docker_items = layout.visible_nav_items(DOCKER)

    assert [item[0] for item in host_items] == [
        "Dashboard",
        "Shares",
        "Storage",
        "Users",
        "History",
    ]
    assert [item[0] for item in docker_items] == [
        "Dashboard",
        "Shares",
        "Storage",
        "History",
    ]
    assert all(item[1] != "/users" for item in docker_items)

    assert layout.nav_grid_columns(HOST) == 5
    assert layout.nav_grid_columns(DOCKER) == 4
    assert "grid-cols-5" in layout._nav_container_classes(HOST)
    assert "grid-cols-4" in layout._nav_container_classes(DOCKER)


def test_header_status_gates_reload_and_daemon_access():
    running_status = ServerStatus(is_running=True, pid=4321)
    stopped_status = ServerStatus(is_running=False)
    host_running = _FakeBackend(HOST, status=running_status)
    host_stopped = _FakeBackend(HOST, status=stopped_status)
    docker_backend = _FakeBackend(DOCKER, forbid_status=True)

    running = layout.build_header_status(host_running, HOST)
    assert running.badge_color == "positive"
    assert running.mobile_text == "Running"
    assert running.desktop_text == "smbd: PID 4321"
    assert running.show_reload is True

    stopped = layout.build_header_status(host_stopped, HOST)
    assert stopped.badge_color == "negative"
    assert stopped.mobile_text == "Stopped"
    assert stopped.desktop_text == "smbd: stopped"
    assert stopped.show_reload is True

    docker = layout.build_header_status(docker_backend, DOCKER)
    assert docker.show_reload is False
    assert docker.mobile_text == "Config writer"
    assert "host applies configuration" in docker.desktop_text.lower()
    combined = f"{docker.mobile_text} {docker.desktop_text}".lower()
    for forbidden in ("running", "stopped", "pid", "n/a", "never"):
        assert forbidden not in combined
    assert docker_backend.get_status_calls == 0


def test_dashboard_config_status_existing_and_missing(tmp_path):
    missing_path = tmp_path / "missing.webui.conf"
    missing = dashboard_page.build_config_status(missing_path)

    assert missing.exists is False
    assert missing.modified_display == "Not created yet"
    assert missing.file_name == "missing.webui.conf"
    assert missing.file_path == str(missing_path)

    existing_path = tmp_path / "smb.webui.conf"
    existing_path.write_text("[docs]\npath = /storage/docs\n", encoding="utf-8")
    existing = dashboard_page.build_config_status(existing_path)
    expected_time = datetime.fromtimestamp(existing_path.stat().st_mtime).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    assert existing.exists is True
    assert existing.modified_display == expected_time
    assert existing.modified_display not in ("Not created yet", "Never", "Unknown")


def test_dashboard_and_shares_descriptions_follow_profile():
    host_dashboard = dashboard_page.dashboard_description(HOST)
    docker_dashboard = dashboard_page.dashboard_description(DOCKER)

    assert "Samba daemon status" in host_dashboard
    assert "configuration management status" in docker_dashboard
    assert "daemon" not in docker_dashboard.lower()

    host_description = shares_page.shares_page_description(HOST, "smb.webui.conf")
    docker_description = shares_page.shares_page_description(
        DOCKER, "smb.webui.conf"
    )

    assert host_description == (
        "Configure and manage Samba shares stored in smb.webui.conf. "
        "Changes are validated and applied immediately."
    )
    assert "smb.webui.conf" in docker_description
    assert "saved for host-side reload" in docker_description
    assert "applied immediately" not in docker_description


def test_principal_options_preserve_values_without_host_enumeration():
    stored = sorted(["@legacy", "alice", "bob"])
    host_backend = _FakeUserBackend()
    docker_backend = _FakeUserBackend(forbid_calls=True)

    host_options = shares_dialogs.build_principal_options(
        host_backend, stored, HOST
    )
    assert host_options == sorted(["alice", "bob", "@staff", "@legacy"])
    assert host_backend.list_users_calls == 1
    assert host_backend.list_groups_calls == 1

    docker_options = shares_dialogs.build_principal_options(
        docker_backend, stored, DOCKER
    )
    assert docker_options == stored
    assert docker_backend.list_users_calls == 0
    assert docker_backend.list_groups_calls == 0

    docker_without_backend = shares_dialogs.build_principal_options(
        None, ["@legacy", "alice"], DOCKER
    )
    assert docker_without_backend == ["@legacy", "alice"]


def test_share_helper_and_delete_wording_follow_profile():
    assert shares_dialogs.share_access_helper_text(HOST) == HOST_ACCESS_HELPER
    docker_helper = shares_dialogs.share_access_helper_text(DOCKER)
    assert "managed on the host" in docker_helper
    assert "Linux/Samba tools" in docker_helper
    assert "WebUI" in docker_helper
    assert docker_helper != HOST_ACCESS_HELPER

    assert shares_dialogs.delete_confirmation_text(HOST) == HOST_DELETE_CONFIRM
    docker_confirm = shares_dialogs.delete_confirmation_text(DOCKER)
    assert "reloads Samba" not in docker_confirm
    assert "host-side reload" in docker_confirm
    assert "NOT deleted" in docker_confirm

    assert (
        shares_dialogs.delete_success_message("docs", HOST)
        == "Share 'docs' deleted successfully."
    )
    docker_success = shares_dialogs.delete_success_message("docs", DOCKER)
    assert "configuration saved for host-side reload" in docker_success
    assert "reloaded" not in docker_success
    assert "deleted successfully" not in docker_success


# ---------------------------------------------------------------------------
# Rendering coverage through NiceGUI user simulation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_layout_renders_profile_navigation_and_header(monkeypatch):
    _authenticate(monkeypatch)
    host_backend = _FakeBackend(
        HOST,
        status=ServerStatus(is_running=True, pid=4321),
    )
    docker_backend = _FakeBackend(DOCKER, forbid_status=True)

    async with user_simulation() as user:
        @ui.page("/host")
        def host_page():
            with layout.page_layout("Dashboard", host_backend, show_title=False):
                ui.label("Host content")

        @ui.page("/docker")
        def docker_page():
            with layout.page_layout("Dashboard", docker_backend, show_title=False):
                ui.label("Docker content")

        await user.open("/host")
        await user.should_see("Users")
        await user.should_see("Running")
        await user.should_see("smbd: PID 4321")
        await user.should_see("Reload Samba Daemon")
        await user.should_see("Dashboard")

        await user.open("/docker")
        await user.should_see("Config writer")
        await user.should_see("Host applies configuration")
        await user.should_see("Docker content")
        await user.should_not_see("Users")
        await user.should_not_see("Reload Samba Daemon")
        await user.should_not_see("PID")
        await user.should_not_see("Running")
        await user.should_not_see("Stopped")

    assert host_backend.get_status_calls >= 1
    assert docker_backend.get_status_calls == 0


@pytest.mark.asyncio
async def test_docker_dashboard_shows_config_status_with_existing_file(
    monkeypatch,
    tmp_path,
):
    _authenticate(monkeypatch)
    include_path = tmp_path / "smb.webui.conf"
    include_path.write_text("[docs]\npath = /storage/docs\n", encoding="utf-8")
    monkeypatch.setattr(settings, "samba_include_conf_path", include_path)
    expected_time = dashboard_page.build_config_status(include_path).modified_display

    backend = _FakeBackend(
        DOCKER,
        shares=[ShareConfig(name="docs", path="/storage/docs")],
        forbid_status=True,
    )

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            dashboard_page.create_dashboard_page(backend, DOCKER)

        await user.open("/")
        await user.should_see("Configuration File")
        await user.should_see("smb.webui.conf")
        await user.should_see(str(include_path))
        await user.should_see(expected_time)
        await user.should_see("Host applies changes automatically")
        await user.should_see("Total Shares")
        await user.should_see("Storage Roots")
        await user.should_see("Configured Samba Shares")
        await user.should_not_see("Daemon Status")
        await user.should_not_see("PID")
        await user.should_not_see("Last Reload")
        await user.should_not_see("Never")
        await user.should_not_see("Running")
        await user.should_not_see("Stopped")

    assert backend.get_status_calls == 0


@pytest.mark.asyncio
async def test_docker_dashboard_renders_when_include_file_is_missing(
    monkeypatch,
    tmp_path,
):
    _authenticate(monkeypatch)
    include_path = tmp_path / "missing.webui.conf"
    monkeypatch.setattr(settings, "samba_include_conf_path", include_path)

    backend = _FakeBackend(DOCKER, forbid_status=True)

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            dashboard_page.create_dashboard_page(backend, DOCKER)

        await user.open("/")
        await user.should_see("missing.webui.conf")
        await user.should_see("Not created yet")
        await user.should_see("Host applies changes automatically")
        await user.should_see("No Samba shares configured yet.")
        await user.should_not_see("Daemon Status")
        await user.should_not_see("PID")
        await user.should_not_see("N/A")
        await user.should_not_see("Last Reload")
        await user.should_not_see("Never")
        await user.should_not_see("Stopped")

    assert backend.get_status_calls == 0


@pytest.mark.asyncio
async def test_host_dashboard_keeps_daemon_and_reload_cards(monkeypatch, tmp_path):
    _authenticate(monkeypatch)
    include_path = tmp_path / "smb.webui.conf"
    include_path.write_text("[docs]\npath = /storage/docs\n", encoding="utf-8")
    monkeypatch.setattr(settings, "samba_include_conf_path", include_path)
    backend = _FakeBackend(
        HOST,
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
            dashboard_page.create_dashboard_page(backend, HOST)

        await user.open("/")
        await user.should_see("Daemon Status")
        await user.should_see("Running")
        await user.should_see("PID: 4321")
        await user.should_see("Last Reload")
        await user.should_see("12:34:56")
        await user.should_see("Via SIGHUP reload")
        await user.should_see("Active Samba Shares")
        await user.should_not_see("Configuration File")
        await user.should_not_see("Host applies changes automatically")
        await user.should_not_see("Configured Samba Shares")

    assert backend.get_status_calls >= 1


@pytest.mark.asyncio
async def test_share_dialog_offers_host_suggestions_and_host_guidance(monkeypatch):
    _authenticate(monkeypatch)
    share = ShareConfig(
        name="docs",
        path="/storage/docs",
        valid_users="alice, @legacy",
        write_list="bob",
    )
    backend = _FakeBackend(HOST)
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
                capabilities=HOST,
            )

        await user.open("/")
        await user.should_see("Valid Users (optional)")
        await user.should_see("Write List (optional)")
        await user.should_see(HOST_ACCESS_HELPER)
        await user.should_not_see(
            "Samba accounts are managed on the host"
        )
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
async def test_share_dialog_in_docker_preserves_principals_without_host_lookup(
    monkeypatch,
):
    _authenticate(monkeypatch)
    share = ShareConfig(
        name="docs",
        path="/storage/docs",
        valid_users="alice, @legacy",
        write_list="bob",
    )
    backend = _FakeBackend(DOCKER, forbid_status=True)
    user_backend = _FakeUserBackend(forbid_calls=True)

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_dialogs.open_share_dialog(
                share,
                backend,
                dir_manager=object(),
                on_saved=lambda: None,
                user_backend=user_backend,
                capabilities=DOCKER,
            )

        await user.open("/")
        await user.should_see("Valid Users (optional)")
        await user.should_see("Write List (optional)")
        await user.should_see("Samba accounts are managed on the host")
        await user.should_not_see(HOST_ACCESS_HELPER)

        selects = user.find(kind=ui.select).elements
        by_label = {select.props["label"]: select for select in selects}
        valid_select = by_label["Valid Users (optional)"]
        write_select = by_label["Write List (optional)"]

        expected_options = sorted(["alice", "@legacy", "bob"])
        assert valid_select.options == expected_options
        assert write_select.options == expected_options
        assert valid_select.value == ["alice", "@legacy"]
        assert write_select.value == ["bob"]
        assert valid_select.props.get("use-chips")
        assert valid_select.props.get("use-input") is True
        assert valid_select.props.get("new-value-mode") == "add-unique"

    assert user_backend.list_users_calls == 0
    assert user_backend.list_groups_calls == 0
    assert backend.get_status_calls == 0


@pytest.mark.asyncio
async def test_delete_dialog_uses_docker_wording(monkeypatch):
    _authenticate(monkeypatch)
    share = ShareConfig(name="docs", path="/storage/docs")
    backend = _FakeBackend(DOCKER, forbid_status=True)
    completed: list[bool] = []

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_dialogs.open_delete_dialog(
                share,
                backend,
                on_done=lambda: completed.append(True),
                capabilities=DOCKER,
            )

        await user.open("/")
        await user.should_see("saves it for host-side reload")
        await user.should_not_see("reloads Samba")
        user.find(kind=ui.button, content="Delete").click()
        await user.should_see("configuration saved for host-side reload")
        await user.should_not_see("deleted successfully")

    assert backend.deleted == ["docs"]
    assert completed == [True]
    assert backend.get_status_calls == 0


@pytest.mark.asyncio
async def test_shares_page_description_and_dialog_gating_in_docker(
    monkeypatch,
    tmp_path,
):
    _authenticate(monkeypatch)
    include_path = tmp_path / "smb.webui.conf"
    include_path.write_text("[docs]\npath = /storage/docs\n", encoding="utf-8")
    monkeypatch.setattr(settings, "samba_include_conf_path", include_path)
    backend = _FakeBackend(
        DOCKER,
        shares=[ShareConfig(name="docs", path="/storage/docs")],
        forbid_status=True,
    )
    user_backend = _FakeUserBackend(forbid_calls=True)

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_page.create_shares_page(
                backend,
                dir_manager=object(),
                user_backend=user_backend,
                capabilities=DOCKER,
            )

        await user.open("/")
        await user.should_see("saved for host-side reload")
        await user.should_not_see("applied immediately")
        await user.should_not_see("Users")

        user.find(kind=ui.button, content="Add Share").click()
        await user.should_see("Samba accounts are managed on the host")
        await user.should_see("Valid Users (optional)")
        await user.should_see("Write List (optional)")

    assert user_backend.list_users_calls == 0
    assert user_backend.list_groups_calls == 0
    assert backend.get_status_calls == 0
