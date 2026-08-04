from __future__ import annotations

from playwright.sync_api import expect

from pages.base_page import BasePage


class DashboardPage(BasePage):
    """Dashboard readiness is defined by product signals, never a fixed sleep."""

    def wait_until_ready(self) -> None:
        self.expect_visible(self.page.get_by_test_id("dashboard-heading"))
        self.expect_hidden(self.page.get_by_test_id("dashboard-loading"))
        self.expect_visible(self.page.get_by_test_id("project-list"))

    def expect_project_visible(self, project_id: str, project_name: str) -> None:
        card = self.page.locator(f'[data-testid="project-card"][data-project-id="{project_id}"]')
        expect(card).to_be_visible(timeout=self.assertion_timeout_ms)
        expect(card).to_contain_text(project_name, timeout=self.assertion_timeout_ms)
        expect(card.get_by_test_id("project-status")).to_have_text(
            "active", timeout=self.assertion_timeout_ms
        )

    def expect_project_absent(self, project_id: str) -> None:
        expect(
            self.page.locator(f'[data-testid="project-card"][data-project-id="{project_id}"]')
        ).to_have_count(0, timeout=self.assertion_timeout_ms)

    def expect_mobile_project_accessible(self, project_id: str, project_name: str) -> None:
        self.expect_visible(self.page.get_by_test_id("mobile-project-list"))
        self.expect_project_visible(project_id, project_name)
