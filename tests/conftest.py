from __future__ import annotations

import runpy
from pathlib import Path
from typing import Iterator

import pytest
from playwright.sync_api import Page, sync_playwright

from api.projects_client import ProjectsClient
from browserstack.profiles import BrowserStackProfile, get_profile
from browserstack.session import endpoint_for, set_session_status
from config.settings import ExecutionTarget, Settings
from fixtures.identities import TestUser, configured_user
from utils.logging import configure_logging
from utils.names import unique_project_name

ROOT = Path(__file__).resolve().parents[1]
PLAYWRIGHT_DEFAULTS = runpy.run_path(ROOT / "playwright.config.py")["PLAYWRIGHT_DEFAULTS"]


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("workflowpro")
    group.addoption(
        "--execution-target",
        choices=[target.value for target in ExecutionTarget],
        default=None,
        help="Run locally or on BrowserStack (defaults to EXECUTION_TARGET/local).",
    )
    group.addoption(
        "--bs-profile",
        default="chrome_win11",
        help="BrowserStack profile name, e.g. android_chrome or ios_safari.",
    )


@pytest.fixture(scope="session")
def settings(pytestconfig: pytest.Config) -> Settings:
    return Settings.from_env(pytestconfig.getoption("execution_target"))


@pytest.fixture(scope="session", autouse=True)
def configured_logging(settings: Settings) -> None:
    configure_logging(settings.artifacts_dir / "logs")


@pytest.fixture(scope="session")
def browserstack_profile(pytestconfig: pytest.Config) -> BrowserStackProfile:
    return get_profile(pytestconfig.getoption("bs_profile"))


@pytest.fixture
def api_client(settings: Settings) -> Iterator[ProjectsClient]:
    if not settings.api_token:
        pytest.skip("WORKFLOWPRO_API_TOKEN is required for API integration tests.")
    client = ProjectsClient(settings.api_base_url, settings.api_token)
    yield client
    client.close()


@pytest.fixture
def owner_user(settings: Settings) -> TestUser:
    return configured_user(settings.tenant("company1"), "admin")


@pytest.fixture
def isolated_user(settings: Settings) -> TestUser:
    return configured_user(settings.tenant("company2"), "employee")


@pytest.fixture
def project_name() -> str:
    return unique_project_name()


@pytest.fixture
def remote_page(
    request: pytest.FixtureRequest, settings: Settings, browserstack_profile: BrowserStackProfile
) -> Iterator[Page]:
    if settings.execution_target is not ExecutionTarget.BROWSERSTACK:
        pytest.skip("Remote page requested outside BrowserStack execution.")
    playwright = sync_playwright().start()
    browser = playwright.chromium.connect(endpoint_for(browserstack_profile, request.node.nodeid))
    context = browser.new_context(
        viewport=browserstack_profile.viewport,
        locale=PLAYWRIGHT_DEFAULTS["locale"],
        timezone_id=PLAYWRIGHT_DEFAULTS["timezone_id"],
        ignore_https_errors=PLAYWRIGHT_DEFAULTS["ignore_https_errors"],
    )
    page = context.new_page()
    try:
        yield page
    finally:
        report = getattr(request.node, "rep_call", None)
        passed = bool(report and report.passed)
        reason = "Test passed" if passed else str(getattr(report, "longrepr", "Test failed"))
        try:
            set_session_status(page, passed, reason)
        finally:
            context.close()
            browser.close()
            playwright.stop()


@pytest.fixture
def target_page(request: pytest.FixtureRequest, settings: Settings) -> Page:
    """Return the selected runtime's page without creating an unused browser session."""
    fixture_name = "remote_page" if settings.execution_target is ExecutionTarget.BROWSERSTACK else "page"
    page: Page = request.getfixturevalue(fixture_name)
    # Centralize timeouts; individual tests wait for domain readiness signals.
    page.set_default_timeout(settings.default_timeout_ms)
    page.set_default_navigation_timeout(settings.default_timeout_ms)
    return page


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[object]):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call":
        item.rep_call = report


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item: pytest.Item):
    """Attach a screenshot before fixture teardown loses the page on a failure."""
    outcome = yield
    try:
        outcome.get_result()
    except Exception:
        page = item.funcargs.get("target_page")
        settings = item.funcargs.get("settings")
        if page and settings:
            safe_name = item.nodeid.replace("/", "_").replace("::", "_").replace("[", "_").replace("]", "")
            screenshots = settings.artifacts_dir / "screenshots"
            screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshots / f"{safe_name}.png"), full_page=True)
        raise
