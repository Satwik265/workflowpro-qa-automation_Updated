from __future__ import annotations

import json
import os
from importlib.metadata import version
from urllib.parse import quote

import pytest

from browserstack.profiles import BrowserStackProfile


def endpoint_for(profile: BrowserStackProfile, test_name: str) -> str:
    """Build a BrowserStack CDP endpoint. Never print this URL: it contains a key."""
    username = os.getenv("BROWSERSTACK_USERNAME")
    access_key = os.getenv("BROWSERSTACK_ACCESS_KEY")
    if not username or not access_key:
        pytest.skip("BrowserStack credentials are required for a remote session.")

    capabilities: dict[str, object] = {
        "os": profile.os,
        "os_version": profile.os_version,
        "browser": profile.browser,
        "browser_version": profile.browser_version,
        "browserstack.username": username,
        "browserstack.accessKey": access_key,
        "project": "WorkFlow Pro QA Automation",
        "build": os.getenv("BROWSERSTACK_BUILD", "workflowpro-qa-local"),
        "name": test_name,
        "browserstack.playwrightVersion": "1.latest",
        "client.playwrightVersion": version("playwright"),
        "browserstack.debug": True,
        "browserstack.console": "errors",
        "browserstack.networkLogs": True,
        "browserstack.maskCommands": "setValue, getValue, type, fill",
    }
    if profile.device:
        capabilities["device"] = profile.device
    return "wss://cdp.browserstack.com/playwright?caps=" + quote(json.dumps(capabilities))


def set_session_status(page, passed: bool, reason: str) -> None:
    """Publish a concise, redacted result to the BrowserStack dashboard."""
    result = {
        "action": "setSessionStatus",
        "arguments": {"status": "passed" if passed else "failed", "reason": reason[:200]},
    }
    page.evaluate(f"browserstack_executor: {json.dumps(result)}")

