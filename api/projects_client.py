from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from api.errors import ApiError
from config.settings import Tenant

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Project:
    id: str
    name: str
    status: str
    description: str | None = None

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "Project":
        required = {"id", "name", "status"}
        missing = required - payload.keys()
        if missing:
            raise ValueError(f"Project response is missing required fields: {sorted(missing)}")
        return cls(
            id=str(payload["id"]),
            name=str(payload["name"]),
            status=str(payload["status"]),
            description=payload.get("description"),
        )


class ProjectsClient:
    """Tenant-aware API boundary with explicit idempotency for mutating operations."""

    def __init__(self, base_url: str, bearer_token: str, timeout_seconds: int = 20) -> None:
        self.base_url = base_url.rstrip("/")
        self.bearer_token = bearer_token
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()

        # Retry only transient, idempotent reads. POST safety is provided separately
        # by an Idempotency-Key contract, never by blind client retries.
        retries = Retry(
            total=3,
            connect=3,
            read=3,
            backoff_factor=0.4,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "DELETE"}),
            respect_retry_after_header=True,
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retries))

    def close(self) -> None:
        self.session.close()

    def create_project(
        self,
        tenant: Tenant,
        *,
        name: str,
        description: str,
        team_members: list[str],
    ) -> Project:
        payload = {"name": name, "description": description, "team_members": team_members}
        response = self._request(
            "POST",
            "/api/v1/projects",
            tenant,
            json=payload,
            headers={"Idempotency-Key": str(uuid4())},
            expected_statuses={200, 201},
        )
        return Project.from_payload(response.json())

    def get_project(self, tenant: Tenant, project_id: str) -> Project:
        response = self._request(
            "GET", f"/api/v1/projects/{project_id}", tenant, expected_statuses={200}
        )
        return Project.from_payload(response.json())

    def is_inaccessible(self, tenant: Tenant, project_id: str) -> bool:
        """Tenant isolation must fail closed: only 403/404 prove no read access."""
        response = self._request(
            "GET",
            f"/api/v1/projects/{project_id}",
            tenant,
            expected_statuses={200, 403, 404},
        )
        return response.status_code in {403, 404}

    def delete_project(self, tenant: Tenant, project_id: str) -> None:
        response = self._request(
            "DELETE",
            f"/api/v1/projects/{project_id}",
            tenant,
            expected_statuses={204, 404},
        )
        if response.status_code == 404:
            LOGGER.warning("Project %s was already absent during cleanup", project_id)

    def _request(
        self,
        method: str,
        path: str,
        tenant: Tenant,
        *,
        expected_statuses: set[int],
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        merged_headers = {
            "Authorization": f"Bearer {self.bearer_token}",
            "X-Tenant-ID": tenant.tenant_id,
            "X-Correlation-ID": str(uuid4()),
            "Accept": "application/json",
        }
        if headers:
            merged_headers.update(headers)
        response = self.session.request(
            method=method,
            url=f"{self.base_url}{path}",
            headers=merged_headers,
            json=json,
            timeout=self.timeout_seconds,
        )
        LOGGER.info("API %s %s tenant=%s status=%s", method, path, tenant.key, response.status_code)
        if response.status_code not in expected_statuses:
            raise ApiError(method, path, response.status_code, response.text)
        return response

