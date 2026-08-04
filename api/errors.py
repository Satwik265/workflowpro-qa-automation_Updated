from __future__ import annotations


class ApiError(RuntimeError):
    """A safe API failure with request context but without credentials or payload data."""

    def __init__(self, method: str, path: str, status_code: int, response_excerpt: str) -> None:
        super().__init__(f"{method} {path} returned HTTP {status_code}: {response_excerpt[:300]}")
        self.method = method
        self.path = path
        self.status_code = status_code

