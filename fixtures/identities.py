from __future__ import annotations

import os
from dataclasses import dataclass

import pytest

from config.settings import Tenant


@dataclass(frozen=True, slots=True)
class TestUser:
    __test__ = False  # A domain model, not a pytest test class.

    tenant: Tenant
    role: str
    email: str
    password: str
    totp_secret: str | None = None


def configured_user(tenant: Tenant, role: str) -> TestUser:
    """Read a dedicated test identity; skip instead of using unsafe fake credentials."""
    prefix = f"WORKFLOWPRO_{tenant.key}_{role}".upper()
    email = os.getenv(f"{prefix}_EMAIL")
    password = os.getenv(f"{prefix}_PASSWORD")
    if not email or not password:
        pytest.skip(
            f"Credentials for {tenant.key}/{role} are not configured. "
            f"Set {prefix}_EMAIL and {prefix}_PASSWORD in the secret store."
        )
    return TestUser(
        tenant=tenant,
        role=role,
        email=email,
        password=password,
        totp_secret=os.getenv(f"{prefix}_TOTP_SECRET"),
    )
