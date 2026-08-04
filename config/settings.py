from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from dotenv import load_dotenv


class ExecutionTarget(StrEnum):
    LOCAL = "local"
    BROWSERSTACK = "browserstack"


@dataclass(frozen=True, slots=True)
class Tenant:
    key: str
    tenant_id: str


TENANTS: dict[str, Tenant] = {
    "company1": Tenant(key="company1", tenant_id="company1"),
    "company2": Tenant(key="company2", tenant_id="company2"),
}


@dataclass(frozen=True, slots=True)
class Settings:
    environment: str
    api_base_url: str
    ui_url_template: str
    api_token: str | None
    default_timeout_ms: int
    assertion_timeout_ms: int
    artifacts_dir: Path
    execution_target: ExecutionTarget

    @classmethod
    def from_env(cls, execution_target: str | None = None) -> "Settings":
        load_dotenv(override=False)
        target = execution_target or os.getenv("EXECUTION_TARGET", "local")
        try:
            resolved_target = ExecutionTarget(target)
        except ValueError as error:
            raise ValueError("EXECUTION_TARGET must be 'local' or 'browserstack'.") from error

        api_base_url = os.getenv(
            "WORKFLOWPRO_API_BASE_URL", "https://api.staging.workflowpro.example"
        ).rstrip("/")
        ui_template = os.getenv(
            "WORKFLOWPRO_UI_URL_TEMPLATE", "https://{tenant}.staging.workflowpro.example"
        ).rstrip("/")
        if "{tenant}" not in ui_template:
            raise ValueError("WORKFLOWPRO_UI_URL_TEMPLATE must contain the {tenant} placeholder.")

        return cls(
            environment=os.getenv("WORKFLOWPRO_ENV", "staging"),
            api_base_url=api_base_url,
            ui_url_template=ui_template,
            api_token=os.getenv("WORKFLOWPRO_API_TOKEN"),
            default_timeout_ms=int(os.getenv("PLAYWRIGHT_TIMEOUT_MS", "15000")),
            assertion_timeout_ms=int(os.getenv("ASSERTION_TIMEOUT_MS", "10000")),
            artifacts_dir=Path(os.getenv("ARTIFACTS_DIR", "reports")),
            execution_target=resolved_target,
        )

    def ui_base_url(self, tenant: Tenant) -> str:
        return self.ui_url_template.format(tenant=tenant.key)

    def tenant(self, key: str) -> Tenant:
        try:
            return TENANTS[key]
        except KeyError as error:
            raise ValueError(f"Unknown tenant {key!r}. Allowed values: {sorted(TENANTS)}") from error

