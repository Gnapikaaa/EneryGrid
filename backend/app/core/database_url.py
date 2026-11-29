"""Helpers for normalizing PostgreSQL SQLAlchemy connection URLs."""


def normalize_postgres_url(value: str) -> str:
    """Normalize PostgreSQL URLs to SQLAlchemy's psycopg (v3) driver dialect.

    - ``postgresql://...`` -> ``postgresql+psycopg://...``
    - ``postgres://...`` -> ``postgresql+psycopg://...``
    - ``postgresql+psycopg://...`` -> unchanged
    """
    if not isinstance(value, str):
        raise ValueError("DATABASE_URL must be a valid PostgreSQL SQLAlchemy URL.")

    normalized = value.strip()
    if not normalized:
        raise ValueError("DATABASE_URL must be a valid PostgreSQL SQLAlchemy URL.")

    scheme_end = normalized.find("://")
    if scheme_end <= 0:
        raise ValueError("DATABASE_URL must be a valid PostgreSQL SQLAlchemy URL.")

    scheme = normalized[:scheme_end].lower()
    rest = normalized[scheme_end + 3 :]
    if not rest:
        raise ValueError("DATABASE_URL must be a valid PostgreSQL SQLAlchemy URL.")

    if scheme in ("postgres", "postgresql"):
        return f"postgresql+psycopg://{rest}"

    if scheme == "postgresql+psycopg":
        if normalized.startswith("postgresql+psycopg://"):
            return normalized
        return f"postgresql+psycopg://{rest}"

    if scheme.startswith("postgresql+"):
        return normalized

    raise ValueError("DATABASE_URL must be a valid PostgreSQL SQLAlchemy URL.")
