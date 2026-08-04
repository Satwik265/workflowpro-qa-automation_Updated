"""Part 1 - deterministic replacements for the flaky intern tests."""

import re

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import DashboardPage
from pages.login_page import LoginPage


@pytest.mark.smoke
@pytest.mark.requires_credentials
def test_admin_login_reaches_a_ready_dashboard(target_page, settings, owner_user) -> None:
    """Exercise 2FA when configured and wait for observable product readiness."""
    login = LoginPage(target_page, settings.assertion_timeout_ms)
    dashboard = DashboardPage(target_page, settings.assertion_timeout_ms)

    login.open_for(settings.ui_base_url(owner_user.tenant))
    login.login(owner_user)

    # URL equality is brittle when the app adds query parameters, locales, or a
    # trailing slash. A redirect plus dashboard readiness proves the user journey.
    expect(target_page).to_have_url(re.compile(r".*/dashboard(?:[/?#].*)?$"))
    dashboard.wait_until_ready()


@pytest.mark.regression
@pytest.mark.tenant_isolation
@pytest.mark.requires_credentials
def test_company2_user_sees_only_company2_project_cards(target_page, settings, isolated_user) -> None:
    login = LoginPage(target_page, settings.assertion_timeout_ms)
    dashboard = DashboardPage(target_page, settings.assertion_timeout_ms)

    login.open_for(settings.ui_base_url(isolated_user.tenant))
    login.login(isolated_user)
    dashboard.wait_until_ready()

    cards = target_page.get_by_test_id("project-card")
    expect(cards.first).to_be_visible(timeout=settings.assertion_timeout_ms)
    visible_tenants = cards.evaluate_all(
        "cards => cards.map(card => card.getAttribute('data-tenant-id'))"
    )
    assert visible_tenants, "The dashboard had no project cards; the isolation check would be vacuous."
    assert set(visible_tenants) == {isolated_user.tenant.tenant_id}
