import unittest

from app.core.database_url import normalize_postgres_url


class DatabaseUrlNormalizationTests(unittest.TestCase):
    def test_normalizes_postgresql_scheme_to_psycopg(self) -> None:
        raw = "postgresql://neondb_owner:SecretPass123@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
        expected = "postgresql+psycopg://neondb_owner:SecretPass123@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
        self.assertEqual(normalize_postgres_url(raw), expected)

    def test_normalizes_postgres_scheme_to_psycopg(self) -> None:
        raw = "postgres://neondb_owner:SecretPass123@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=require"
        expected = "postgresql+psycopg://neondb_owner:SecretPass123@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=require"
        self.assertEqual(normalize_postgres_url(raw), expected)

    def test_preserves_existing_postgresql_psycopg_scheme(self) -> None:
        raw = "postgresql+psycopg://user:PassWord@localhost:5432/energygrid?sslmode=require"
        self.assertEqual(normalize_postgres_url(raw), raw)

    def test_trims_whitespace_and_handles_uppercase_scheme_without_altering_credentials(self) -> None:
        self.assertEqual(
            normalize_postgres_url("  POSTGRES://User:MixedCasePass@db.example.com:5432/AppDB  "),
            "postgresql+psycopg://User:MixedCasePass@db.example.com:5432/AppDB",
        )
        self.assertEqual(
            normalize_postgres_url("POSTGRESQL+PSYCOPG://User:MixedCasePass@localhost:5432/AppDB"),
            "postgresql+psycopg://User:MixedCasePass@localhost:5432/AppDB",
        )

    def test_rejects_empty_or_non_postgres_urls(self) -> None:
        for invalid in (
            "",
            "   ",
            "not-a-url",
            "postgres://",
            "postgresql://",
            "sqlite:///./energygrid.db",
            "mysql://user:pass@localhost:3306/energygrid",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    normalize_postgres_url(invalid)


if __name__ == "__main__":
    unittest.main()
