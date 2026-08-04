import pytest

from api.projects_client import Project


def test_project_parser_requires_the_api_contract_fields() -> None:
    assert Project.from_payload({"id": 9, "name": "release", "status": "active"}).id == "9"
    with pytest.raises(ValueError, match="status"):
        Project.from_payload({"id": 9, "name": "release"})
