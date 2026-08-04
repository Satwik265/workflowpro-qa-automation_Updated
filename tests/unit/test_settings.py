from config.settings import ExecutionTarget, Settings
from utils.names import unique_project_name


def test_settings_interpolates_tenant_url(monkeypatch) -> None:
    monkeypatch.setenv("WORKFLOWPRO_UI_URL_TEMPLATE", "https://{tenant}.qa.example")
    settings = Settings.from_env("local")
    assert settings.execution_target is ExecutionTarget.LOCAL
    assert settings.ui_base_url(settings.tenant("company2")) == "https://company2.qa.example"


def test_generated_project_names_are_unique_and_traceable() -> None:
    first = unique_project_name()
    second = unique_project_name()
    assert first.startswith("qa-project-")
    assert first != second
