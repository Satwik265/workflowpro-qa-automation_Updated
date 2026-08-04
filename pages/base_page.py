from __future__ import annotations

from playwright.sync_api import Locator, Page, expect


class BasePage:
    def __init__(self, page: Page, assertion_timeout_ms: int) -> None:
        self.page = page
        self.assertion_timeout_ms = assertion_timeout_ms

    def open(self, url: str) -> None:
        self.page.goto(url, wait_until="domcontentloaded")

    def expect_visible(self, locator: Locator) -> None:
        expect(locator).to_be_visible(timeout=self.assertion_timeout_ms)

    def expect_hidden(self, locator: Locator) -> None:
        expect(locator).to_be_hidden(timeout=self.assertion_timeout_ms)

