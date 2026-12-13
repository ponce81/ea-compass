import pytest
from pydantic import ValidationError

from app.config import Settings


def test_defaults_without_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENV", raising=False)

    settings = Settings(_env_file=None)

    assert settings.env == "local"
    assert settings.log_level == "INFO"
    assert settings.database_url is None


def test_reads_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv("CORS_ORIGINS", '["https://dev.example.com", "http://localhost:5173"]')
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@host/db")

    settings = Settings(_env_file=None)

    assert settings.env == "dev"
    assert settings.cors_origins == ["https://dev.example.com", "http://localhost:5173"]
    assert "secret" not in repr(settings)
    assert settings.database_url is not None
    assert settings.database_url.get_secret_value().endswith("@host/db")


def test_rejects_unknown_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "production")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
