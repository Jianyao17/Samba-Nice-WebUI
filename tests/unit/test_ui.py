from datetime import datetime

import pytest
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from src.config import settings
from src.core.models import ServerStatus, ShareConfig
from src.ui import dashboard_page, layout
from src.ui.shares import shares_dialogs, shares_page

from fakes import FakeSambaBackend, FakeUserBackend


def _authenticate(monkeypatch) -> None:
    """Simulate an authenticated session for layout access checks."""
    monkeypatch.setattr(layout, "is_authenticated", lambda: True)


# Test Case 01 - Report Header Status for Running and Stopped Daemons
#
# Precondition:
# 1. Fake Samba backends expose one running daemon with PID 4321 and one stopped daemon.
def test_01_header_status_running_and_stopped_daemons_reports_status_succeeds():

    # Arrange
    # Build backends with running and stopped daemon statuses
    running_backend = FakeSambaBackend(
        status=ServerStatus(is_running=True, pid=4321)
    )
    stopped_backend = FakeSambaBackend(status=ServerStatus(is_running=False))

    # Act
    # Build header status values for both daemon states
    running = layout.build_header_status(running_backend)
    stopped = layout.build_header_status(stopped_backend)

    # Assert
    # Running state shows a positive badge and PID while stopped state shows a negative badge
    assert running.badge_color == "positive"
    assert running.mobile_text == "Running"
    assert running.desktop_text == "smbd: PID 4321"
    assert stopped.badge_color == "negative"
    assert stopped.mobile_text == "Stopped"
    assert stopped.desktop_text == "smbd: stopped"


# Test Case 02 - Describe Dashboard and Shares Pages with Expected Text
def test_02_page_descriptions_dashboard_and_shares_return_expected_text_succeeds():

    # Arrange
    # Provide the configured include filename used by the shares page
    include_name = "smb.webui.conf"

    # Act
    # Build the dashboard and shares page descriptions
    dashboard_text = dashboard_page.dashboard_description()
    shares_text = shares_page.shares_page_description(include_name)

    # Assert
    # Descriptions mention daemon status and immediate changes to the include file
    assert "Samba daemon status" in dashboard_text
    assert shares_text == (
        "Configure and manage Samba shares stored in smb.webui.conf. "
        "Changes are validated and applied immediately."
    )


# Test Case 03 - Render Navigation and Reload in Authenticated Running Page Layout
#
# Precondition:
# 1. The user is authenticated.
# 2. The fake backend reports a running daemon with PID 4321.
@pytest.mark.asyncio
async def test_03_page_layout_authenticated_running_renders_navigation_reload_succeeds(monkeypatch):

    # Arrange
    # Authenticate the session and configure a running backend
    _authenticate(monkeypatch)
    backend = FakeSambaBackend(status=ServerStatus(is_running=True, pid=4321))

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            with layout.page_layout("Dashboard", backend, show_title=False):
                ui.label("Page content")

        # Act
        # Open the layout page through the simulated browser
        await user.open("/")

        # Assert
        # Navigation, daemon status, reload action, and page content are visible
        await user.should_see("Users")
        await user.should_see("Running")
        await user.should_see("smbd: PID 4321")
        await user.should_see("Reload Samba Daemon")
        await user.should_see("Dashboard")
        await user.should_see("Page content")

    assert backend.get_status_calls >= 1


# Test Case 04 - Show Stopped Daemon Status in Page Layout
#
# Precondition:
# 1. The user is authenticated.
# 2. The fake backend reports a stopped daemon.
@pytest.mark.asyncio
async def test_04_page_layout_stopped_daemon_shows_stopped_status_succeeds(monkeypatch):

    # Arrange
    # Authenticate the session and configure a stopped backend
    _authenticate(monkeypatch)
    backend = FakeSambaBackend(status=ServerStatus(is_running=False))

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            with layout.page_layout("Dashboard", backend, show_title=False):
                ui.label("Page content")

        # Act
        # Open the layout page through the simulated browser
        await user.open("/")

        # Assert
        # Stopped status and reload action are visible
        await user.should_see("Stopped")
        await user.should_see("smbd: stopped")
        await user.should_see("Reload Samba Daemon")


# Test Case 05 - Show Daemon and Reload Cards for Running Dashboard with Shares
#
# Precondition:
# 1. The user is authenticated.
# 2. The fake backend reports a running daemon with PID 4321, a last reload timestamp, and one share.
@pytest.mark.asyncio
async def test_05_dashboard_running_with_shares_shows_daemon_and_reload_cards_succeeds(monkeypatch):

    # Arrange
    # Authenticate the session and configure backend status and shares
    _authenticate(monkeypatch)
    backend = FakeSambaBackend(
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

        # Act
        # Open the dashboard page through the simulated browser
        await user.open("/")

        # Assert
        # Daemon details, reload time, and active share summaries are visible without legacy labels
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


# Test Case 06 - Show Stopped and Never Reloaded Status on Dashboard Without Shares
#
# Precondition:
# 1. The user is authenticated.
# 2. The fake backend reports a stopped daemon and has no configured shares.
@pytest.mark.asyncio
async def test_06_dashboard_stopped_without_shares_shows_stopped_and_never_reload_succeeds(monkeypatch):

    # Arrange
    # Authenticate the session and configure a stopped backend without shares
    _authenticate(monkeypatch)
    backend = FakeSambaBackend(status=ServerStatus(is_running=False))

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            dashboard_page.create_dashboard_page(backend)

        # Act
        # Open the dashboard page through the simulated browser
        await user.open("/")

        # Assert
        # Stopped state, missing PID, never reloaded label, and empty share message are visible
        await user.should_see("Stopped")
        await user.should_see("PID: N/A")
        await user.should_see("Never")
        await user.should_see("No Samba shares configured yet.")


# Test Case 07 - Offer Samba Suggestions and Root Guidance in Share Dialog for Assigned Share
#
# Precondition:
# 1. The user is authenticated.
# 2. The fake backends provide Samba users and groups and a share referencing "alice" and "@legacy".
@pytest.mark.asyncio
async def test_07_share_dialog_with_assignments_offers_suggestions_and_root_guidance_succeeds(monkeypatch):

    # Arrange
    # Authenticate the session and prepare a share with user and group assignments
    _authenticate(monkeypatch)
    share = ShareConfig(
        name="docs",
        path="/storage/docs",
        valid_users="alice, @legacy",
        write_list="bob",
    )
    backend = FakeSambaBackend()
    user_backend = FakeUserBackend()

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

        # Act
        # Open the share dialog through the simulated browser
        await user.open("/")

        # Assert
        # Dialog exposes user and group suggestion inputs with root guidance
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


# Test Case 08 - Reload Samba and Report Success on Confirmed Share Deletion
#
# Precondition:
# 1. The user is authenticated.
# 2. The fake backend accepts deletes for an existing "docs" share.
@pytest.mark.asyncio
async def test_08_delete_dialog_confirmed_deletion_reloads_samba_and_reports_success_succeeds(monkeypatch):

    # Arrange
    # Authenticate the session and prepare a share to delete with a completion callback
    _authenticate(monkeypatch)
    share = ShareConfig(name="docs", path="/storage/docs")
    backend = FakeSambaBackend()
    completed: list[bool] = []

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_dialogs.open_delete_dialog(
                share,
                backend,
                on_done=lambda: completed.append(True),
            )

        # Act
        # Open the delete confirmation dialog through the simulated browser
        await user.open("/")

        # Assert
        # Dialog warns that deletion reloads Samba and keeps files by default
        await user.should_see("reloads Samba")
        await user.should_see("NOT deleted")
        await user.should_not_see("host-side reload")

        # Act
        # Confirm deletion from the dialog
        user.find(kind=ui.button, content="Delete").click()

        # Assert
        # Success message appears while backend and callback record the deletion
        await user.should_see("Share 'docs' deleted successfully.")
        await user.should_not_see("host-side reload")

    assert backend.deleted == ["docs"]
    assert completed == [True]


# Test Case 09 - Show Applied Description and Suggestions on Shares Page with Existing Include
#
# Precondition:
# 1. The user is authenticated.
# 2. An include file exists on disk and the fake backend lists a "docs" share.
@pytest.mark.asyncio
async def test_09_shares_page_existing_include_shows_applied_description_and_suggestions_succeeds(
    monkeypatch,
    tmp_path,
):
    # Arrange
    # Authenticate the session and write an include file containing one share
    _authenticate(monkeypatch)
    include_path = tmp_path / "smb.webui.conf"
    include_path.write_text("[docs]\npath = /storage/docs\n", encoding="utf-8")
    monkeypatch.setattr(settings, "samba_include_conf_path", include_path)
    backend = FakeSambaBackend(shares=[ShareConfig(name="docs", path="/storage/docs")])
    user_backend = FakeUserBackend()

    async with user_simulation() as user:
        @ui.page("/")
        def page():
            shares_page.create_shares_page(
                backend,
                dir_manager=object(),
                user_backend=user_backend,
            )

        # Act
        # Open the shares page through the simulated browser
        await user.open("/")

        # Assert
        # Page describes immediate apply without mentioning host-side reloads
        await user.should_see("applied immediately")
        await user.should_not_see("host-side reload")
        await user.should_see("Users")

        # Act
        # Open the add-share dialog from the action button
        user.find(kind=ui.button, content="Add Share").click()

        # Assert
        # Dialog offers Samba suggestions and root guidance
        await user.should_see("Valid Users (optional)")
        await user.should_see("Write List (optional)")
        await user.should_see("Pick Samba users or @groups.")
        await user.should_see("Samba writes files as root")
        await user.should_not_see("managed on the host")

    assert user_backend.list_users_calls == 1
    assert user_backend.list_groups_calls == 1


# Test Case 10 - Redirect Unauthenticated Page Layout to Login
#
# Precondition:
# 1. The user is not authenticated.
# 2. A login route is registered to receive the redirect.
@pytest.mark.asyncio
async def test_10_page_layout_unauthenticated_user_redirects_to_login_succeeds(monkeypatch):

    # Arrange
    # Mark the session as unauthenticated and provide a login route
    monkeypatch.setattr(layout, "is_authenticated", lambda: False)
    backend = FakeSambaBackend()

    async with user_simulation() as user:
        @ui.page("/login")
        def login_page():
            ui.label("Login page")

        @ui.page("/protected")
        def page():
            with layout.page_layout("Dashboard", backend) as authenticated:
                if authenticated:
                    ui.label("Protected content")

        # Act
        # Open the protected page while unauthenticated
        await user.open("/protected")

        # Assert
        # Protected content stays hidden and the login page receives the redirect
        await user.should_not_see("Protected content")
        await user.should_see("Login page")
