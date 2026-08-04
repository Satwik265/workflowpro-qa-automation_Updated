"""Part 3 - one business journey executed across the selected device matrix."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import expect

from api.projects_client import Project, ProjectsClient
from browserstack.profiles import BrowserStackProfile
from config.settings import ExecutionTarget, Settings
from fixtures.identities import TestUser
from pages.dashboard_page import DashboardPage
from pages.login_page import LoginPage


@pytest.fixture
def api_created_project(
    api_client: ProjectsClient, settings: Settings, owner_user: TestUser, project_name: str
) -> Iterator[Project]:
    """Create deterministic data through the public API and clean it up even on UI failure."""
    project = api_client.create_project(
        owner_user.tenant,
        name=project_name,
        description="Created by the cross-platform QA integration suite.",
        team_members=[],
    )
    try:
        yield project
    finally:
        api_client.delete_project(owner_user.tenant, project.id)


@pytest.mark.integration
@pytest.mark.tenant_isolation
@pytest.mark.requires_credentials
def test_project_creation_flow(
    target_page,
    settings: Settings,
    browserstack_profile: BrowserStackProfile,
    api_client: ProjectsClient,
    api_created_project: Project,
    owner_user: TestUser,
    isolated_user: TestUser,
) -> None:
    """Create via API, prove the web/mobile representation, then prove tenant isolation."""
    # 1. API contract: creation returned the canonical object, before UI eventual consistency.
    assert api_created_project.name.startswith("qa-project-")
    assert api_created_project.status == "active"

    login = LoginPage(target_page, settings.assertion_timeout_ms)
    dashboard = DashboardPage(target_page, settings.assertion_timeout_ms)

    # 2. Owner UI: wait for the dashboard's domain-specific loading signals.
    login.open_for(settings.ui_base_url(owner_user.tenant))
    login.login(owner_user)
    expect(target_page).to_have_url("**/dashboard**")
    dashboard.wait_until_ready()
    dashboard.expect_project_visible(api_created_project.id, api_created_project.name)

    # The same test runs against BrowserStack Android/iOS profiles in CI. This is
    # deliberately the same business assertion, not a separate, drifting mobile test.
    if settings.execution_target is ExecutionTarget.BROWSERSTACK and browserstack_profile.is_mobile:
        dashboard.expect_mobile_project_accessible(api_created_project.id, api_created_project.name)

    # 3. API security boundary: only 403 or 404 passes. A 200 would expose data.
    assert api_client.is_inaccessible(isolated_user.tenant, api_created_project.id)

    # 4. UI security boundary: start a fresh browser context so cached state and
    # client-side data from company1 cannot conceal an authorization defect.
    other_context = target_page.context.browser.new_context()
    other_page = other_context.new_page()
    try:
        other_login = LoginPage(other_page, settings.assertion_timeout_ms)
        other_dashboard = DashboardPage(other_page, settings.assertion_timeout_ms)
        other_login.open_for(settings.ui_base_url(isolated_user.tenant))
        other_login.login(isolated_user)
        other_dashboard.wait_until_ready()
        other_dashboard.expect_project_absent(api_created_project.id)
    finally:
        other_context.close()
