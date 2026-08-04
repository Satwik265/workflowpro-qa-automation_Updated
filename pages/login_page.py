from __future__ import annotations

import base64
import time
from urllib.parse import urljoin

from playwright.sync_api import expect

from fixtures.identities import TestUser
from pages.base_page import BasePage


class LoginPage(BasePage):
    """Authentication page using a stable data-testid selector contract."""

    def open_for(self, base_url: str) -> None:
        self.open(urljoin(f"{base_url}/", "login"))
        self.expect_visible(self.page.get_by_test_id("login-form"))

    def login(self, user: TestUser) -> None:
        self.page.get_by_test_id("email-input").fill(user.email)
        self.page.get_by_test_id("password-input").fill(user.password)
        self.page.get_by_test_id("login-submit").click()

        challenge = self.page.get_by_test_id("mfa-challenge")
        if challenge.is_visible(timeout=2_000):
            if not user.totp_secret:
                raise RuntimeError(
                    f"MFA was required for {user.email}; configure the non-production test "
                    "account's TOTP secret in the secret manager."
                )
            self.page.get_by_test_id("mfa-code-input").fill(self._totp(user.totp_secret))
            self.page.get_by_test_id("mfa-verify-submit").click()

    def expect_authentication_failed(self) -> None:
        expect(self.page.get_by_test_id("login-error")).to_be_visible(
            timeout=self.assertion_timeout_ms
        )

    @staticmethod
    def _totp(secret: str, interval_seconds: int = 30) -> str:
        """Generate RFC 6238 TOTP without persisting sensitive MFA material to disk."""
        import hashlib
        import hmac
        import struct

        normalized = secret.strip().replace(" ", "").upper()
        counter = int(time.time() // interval_seconds)
        digest = hmac.new(
            base64.b32decode(normalized, casefold=True),
            struct.pack(">Q", counter),
            hashlib.sha1,
        ).digest()
        offset = digest[-1] & 0x0F
        binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFF_FFFF
        return f"{binary % 1_000_000:06d}"

