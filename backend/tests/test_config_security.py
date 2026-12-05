import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.constants import Environment, validate_iso4217_currency

_VALID_TEST_DB_URL = "postgresql+psycopg://user:pass@localhost:5432/energygrid_test"
_STRONG_SECRET = "a-very-strong-production-signing-key-64-bytes-long-1234567890"


def test_production_blocks_dev_auth_bypass() -> None:
    with pytest.raises(ValidationError, match="ALLOW_DEV_AUTH_BYPASS"):
        Settings(
            _env_file=None,
            environment=Environment.PRODUCTION,
            database_url=_VALID_TEST_DB_URL,
            jwt_secret_key=_STRONG_SECRET,
            allow_dev_auth_bypass=True,
        )


def test_staging_blocks_weak_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(
            _env_file=None,
            environment=Environment.STAGING,
            database_url=_VALID_TEST_DB_URL,
            jwt_secret_key="change-me-in-local-dev-only-at-least-32-bytes",
            allow_dev_auth_bypass=False,
        )


def test_production_accepts_hardened_configuration() -> None:
    settings = Settings(
        _env_file=None,
        environment=Environment.PRODUCTION,
        database_url=_VALID_TEST_DB_URL,
        jwt_secret_key=_STRONG_SECRET,
        allow_dev_auth_bypass=False,
        allowed_origins="https://energygrid.example.com/,https://app.energygrid.example.com/",
        cors_allow_credentials=True,
    )
    assert settings.environment == Environment.PRODUCTION
    assert settings.allowed_origins == [
        "https://energygrid.example.com",
        "https://app.energygrid.example.com",
    ]


def test_wildcard_cors_rejected_with_credentials() -> None:
    with pytest.raises(ValidationError, match="ALLOWED_ORIGINS"):
        Settings(
            _env_file=None,
            environment=Environment.DEVELOPMENT,
            database_url=_VALID_TEST_DB_URL,
            allowed_origins=["*"],
            cors_allow_credentials=True,
        )


def test_iso4217_currency_validation() -> None:
    assert validate_iso4217_currency("inr") == "INR"
    assert validate_iso4217_currency(" USD ") == "USD"
    assert validate_iso4217_currency("EUR") == "EUR"

    for invalid in ("", "IN", "XYZ", "123", "EURO"):
        with pytest.raises(ValueError, match="Unsupported currency code"):
            validate_iso4217_currency(invalid)


def test_jwt_algorithm_and_expiration_validation() -> None:
    with pytest.raises(ValidationError, match="JWT_ALGORITHM"):
        Settings(
            _env_file=None,
            environment=Environment.DEVELOPMENT,
            database_url=_VALID_TEST_DB_URL,
            jwt_algorithm="none",
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment=Environment.DEVELOPMENT,
            database_url=_VALID_TEST_DB_URL,
            access_token_expire_minutes=0,
        )


def test_allowed_origins_dotenv_formats(tmp_path) -> None:
    csv_env = tmp_path / ".env.csv"
    csv_env.write_text(
        f"DATABASE_URL={_VALID_TEST_DB_URL}\n"
        "ALLOWED_ORIGINS=http://localhost:3000, http://127.0.0.1:3000\n",
        encoding="utf-8",
    )
    s_csv = Settings(_env_file=csv_env)
    assert s_csv.allowed_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]

    json_env = tmp_path / ".env.json"
    json_env.write_text(
        f"DATABASE_URL={_VALID_TEST_DB_URL}\n"
        'ALLOWED_ORIGINS=["http://localhost:3000","http://127.0.0.1:3000"]\n',
        encoding="utf-8",
    )
    s_json = Settings(_env_file=json_env)
    assert s_json.allowed_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]

    empty_env = tmp_path / ".env.empty"
    empty_env.write_text(
        f"DATABASE_URL={_VALID_TEST_DB_URL}\n"
        "ALLOWED_ORIGINS=\n",
        encoding="utf-8",
    )
    s_empty = Settings(_env_file=empty_env)
    assert s_empty.allowed_origins == []


@pytest.mark.parametrize(
    ("raw_url", "expected_url"),
    [
        (
            "postgresql://neondb_owner:pass@ep-demo.aws.neon.tech/neondb?sslmode=require",
            "postgresql+psycopg://neondb_owner:pass@ep-demo.aws.neon.tech/neondb?sslmode=require",
        ),
        (
            "postgres://neondb_owner:pass@ep-demo.aws.neon.tech/neondb?sslmode=require",
            "postgresql+psycopg://neondb_owner:pass@ep-demo.aws.neon.tech/neondb?sslmode=require",
        ),
        (
            "postgresql+psycopg://user:pass@localhost:5432/energygrid",
            "postgresql+psycopg://user:pass@localhost:5432/energygrid",
        ),
    ],
)
def test_settings_normalizes_postgres_url_formats(raw_url: str, expected_url: str) -> None:
    settings = Settings(
        _env_file=None,
        environment=Environment.DEVELOPMENT,
        database_url=raw_url,
        test_database_url=raw_url,
    )
    assert settings.database_url == expected_url
    assert settings.test_database_url == expected_url


def test_settings_rejects_invalid_database_urls() -> None:
    for invalid in ("", "sqlite:///local.db", "mysql://user:pass@localhost:3306/db"):
        with pytest.raises(ValidationError, match="PostgreSQL"):
            Settings(
                _env_file=None,
                environment=Environment.DEVELOPMENT,
                database_url=invalid,
            )


def test_alembic_get_database_url_normalizes_all_formats(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util
    from pathlib import Path
    from types import SimpleNamespace
    from contextlib import nullcontext

    env_path = Path(__file__).resolve().parents[1] / "alembic" / "env.py"
    migration_raw_url = "postgres://migrator:pass@db.neon.tech/migrations?sslmode=require"
    migration_expected_url = (
        "postgresql+psycopg://migrator:pass@db.neon.tech/migrations?sslmode=require"
    )
    for raw_url, expected_url in [
        ("postgresql://user:pass@db.neon.tech/app?sslmode=require", "postgresql+psycopg://user:pass@db.neon.tech/app?sslmode=require"),
        ("postgres://user:pass@db.neon.tech/app?sslmode=require", "postgresql+psycopg://user:pass@db.neon.tech/app?sslmode=require"),
        ("postgresql+psycopg://user:pass@localhost:5432/app", "postgresql+psycopg://user:pass@localhost:5432/app"),
    ]:
        stub_cfg = SimpleNamespace(
            config_file_name=None,
            config_ini_section="alembic",
            get_main_option=lambda key, _u=raw_url: _u if key == "sqlalchemy.url" else None,
            get_section=lambda *_args, **_kwargs: {},
        )
        stub_context = SimpleNamespace(
            config=stub_cfg,
            is_offline_mode=lambda: True,
            configure=lambda **_kwargs: None,
            begin_transaction=lambda: nullcontext(),
            run_migrations=lambda: None,
        )
        import alembic

        monkeypatch.setattr(alembic, "context", stub_context)
        spec = importlib.util.spec_from_file_location("test_alembic_env_mod", env_path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert module.get_database_url() == expected_url

        # MIGRATION_DATABASE_URL takes precedence over the runtime Settings URL.
        monkeypatch.setenv("MIGRATION_DATABASE_URL", migration_raw_url)
        stub_cfg.get_main_option = lambda _key: None
        assert module.get_database_url() == migration_expected_url

        # Without a migration URL, preserve the Settings.database_url fallback.
        monkeypatch.delenv("MIGRATION_DATABASE_URL")
        monkeypatch.setattr(
            module,
            "get_settings",
            lambda _u=raw_url: Settings(_env_file=None, database_url=_u),
        )
        assert module.get_database_url() == expected_url


def test_migration_0003_legacy_literal_is_not_a_bind_parameter() -> None:
    import ast
    from pathlib import Path

    from sqlalchemy import text
    from sqlalchemy.dialects import postgresql

    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0003_phase2e_analytics_constraints.py"
    )
    migration_ast = ast.parse(migration_path.read_text(encoding="utf-8"))
    backfill_sql = next(
        ast.literal_eval(call.args[0])
        for call in ast.walk(migration_ast)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Attribute)
        and isinstance(call.func.value, ast.Name)
        and call.func.value.id == "op"
        and call.func.attr == "execute"
        and call.args
        and isinstance(call.args[0], ast.Constant)
        and isinstance(call.args[0].value, str)
        and "canonical_prefix" in call.args[0].value
    )

    compiled = text(backfill_sql).compile(dialect=postgresql.dialect())
    assert compiled.params == {}
    assert "':legacy='" in str(compiled)

