from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


def unique_project_name(prefix: str = "qa-project") -> str:
    """A traceable, collision-resistant name safe for parallel execution."""
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{prefix}-{timestamp}-{uuid4().hex[:8]}"
