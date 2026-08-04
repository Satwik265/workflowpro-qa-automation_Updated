"""Repository-level browser defaults consumed by tests/conftest.py.

Python Playwright is driven by pytest fixtures, not the JavaScript Playwright Test
runner.  This deliberately small file preserves one visible, versioned location for
browser profiles without pretending that Python will auto-load a TypeScript config.
"""

PLAYWRIGHT_DEFAULTS = {
    "viewport": {"width": 1440, "height": 900},
    "locale": "en-US",
    "timezone_id": "UTC",
    "ignore_https_errors": False,
    "record_video_dir": "reports/videos",
    "screenshot": "only-on-failure",
    "trace": "retain-on-failure",
}

