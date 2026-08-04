from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BrowserStackProfile:
    name: str
    os: str
    os_version: str
    browser: str
    browser_version: str = "latest"
    device: str | None = None
    viewport: dict[str, int] | None = None

    @property
    def is_mobile(self) -> bool:
        return self.device is not None


# Keep the small PR matrix intentional.  Nightly can add version coverage via
# BrowserStack's supported-platform catalogue without multiplying every PR run.
PROFILES: dict[str, BrowserStackProfile] = {
    "chrome_win11": BrowserStackProfile("chrome_win11", "Windows", "11", "chrome"),
    "firefox_win11": BrowserStackProfile("firefox_win11", "Windows", "11", "playwright-firefox"),
    "safari_macos": BrowserStackProfile("safari_macos", "OS X", "Sequoia", "playwright-webkit"),
    "android_chrome": BrowserStackProfile(
        "android_chrome", "android", "14.0", "chrome", device="Samsung Galaxy S24"
    ),
    "ios_safari": BrowserStackProfile(
        "ios_safari", "ios", "18", "playwright-webkit", device="iPhone 16"
    ),
}


def get_profile(name: str) -> BrowserStackProfile:
    try:
        return PROFILES[name]
    except KeyError as error:
        raise ValueError(f"Unknown BrowserStack profile {name!r}. Available: {sorted(PROFILES)}") from error

