"""Unit tests for Vercel deployment structure and routing configuration.

Validates that backend configuration matches Vercel's official FastAPI serverless
specifications without requiring external dependencies (runs on Python 3.11+ stdlib).
"""

import ast
import json
from pathlib import Path
import tomllib
import unittest

_BACKEND_DIR = Path(__file__).resolve().parent.parent


class TestVercelDeploymentConfig(unittest.TestCase):
    """Test suite verifying Vercel deployment invariants for FastAPI backend."""

    def test_pyproject_toml_vercel_entrypoint(self) -> None:
        """Verify pyproject.toml defines the canonical entrypoint in module:object format."""
        pyproject_path = _BACKEND_DIR / "pyproject.toml"
        self.assertTrue(pyproject_path.exists(), "pyproject.toml must exist in backend root")

        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        tool_section = data.get("tool", {})
        vercel_section = tool_section.get("vercel", {})
        entrypoint = vercel_section.get("entrypoint")

        self.assertIsNotNone(entrypoint, "tool.vercel.entrypoint must be defined")
        self.assertIn(":", entrypoint, "entrypoint must follow module:object format")

        mod_path, obj_name = entrypoint.split(":", 1)
        self.assertEqual(obj_name, "app", "entrypoint object must be named 'app'")

        target_file = _BACKEND_DIR / f"{mod_path.replace('.', '/')}.py"
        self.assertTrue(target_file.exists(), f"Entrypoint module file {target_file} must exist")

    def test_main_py_defines_root_and_docs_routes(self) -> None:
        """Verify app/main.py defines root endpoint and docs configuration."""
        main_py = _BACKEND_DIR / "app" / "main.py"
        self.assertTrue(main_py.exists(), "app/main.py must exist")

        with open(main_py, "r", encoding="utf-8") as f:
            content = f.read()

        parsed_ast = ast.parse(content)

        # Verify top-level 'app' instance is declared
        has_app_assignment = any(
            isinstance(node, (ast.Assign, ast.AnnAssign))
            and any(
                (isinstance(target, ast.Name) and target.id == "app")
                for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
            )
            for node in parsed_ast.body
        )
        self.assertTrue(has_app_assignment, "app/main.py must assign a top-level 'app' instance")

        # Verify root route "/" decorator is attached
        self.assertIn('@application.get("/",', content)
        self.assertIn('docs_url="/docs"', content)
        self.assertIn('openapi_url="/openapi.json"', content)
        self.assertIn('redoc_url="/redoc"', content)

    def test_index_py_fallback_entrypoint(self) -> None:
        """Verify index.py cleanly exports app for backward-compatible entrypoint resolution."""
        index_py = _BACKEND_DIR / "index.py"
        self.assertTrue(index_py.exists(), "backend/index.py must exist")

        with open(index_py, "r", encoding="utf-8") as f:
            content = f.read()

        parsed_ast = ast.parse(content)
        has_app_export = any(
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "app" for t in node.targets)
            for node in parsed_ast.body
        )
        self.assertTrue(has_app_export, "index.py must export an 'app' instance")

    def test_vercel_json_has_no_path_altering_rewrites(self) -> None:
        """Verify vercel.json contains no catch-all rewrites that collapse request paths."""
        vercel_json = _BACKEND_DIR / "vercel.json"
        self.assertTrue(vercel_json.exists(), "backend/vercel.json must exist")

        with open(vercel_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        rewrites = data.get("rewrites", [])
        self.assertEqual(
            rewrites,
            [],
            "backend/vercel.json must not have custom rewrites that corrupt FastAPI routing",
        )

    def test_requirements_txt_has_runtime_dependencies(self) -> None:
        """Verify requirements.txt contains critical runtime dependencies."""
        req_path = _BACKEND_DIR / "requirements.txt"
        self.assertTrue(req_path.exists(), "requirements.txt must exist")

        with open(req_path, "r", encoding="utf-8") as f:
            reqs = [line.strip().lower() for line in f if line.strip() and not line.startswith("#")]

        dep_names = [line.split(";")[0].split(">")[0].split("=")[0].split("<")[0].strip() for line in reqs]
        self.assertIn("fastapi", dep_names, "fastapi must be in requirements.txt")
        self.assertIn("uvicorn[standard]", dep_names, "uvicorn must be in requirements.txt")
        self.assertIn("pydantic", dep_names, "pydantic must be in requirements.txt")

    def test_root_vercel_json_spa_fallback_rewrites(self) -> None:
        """Verify root vercel.json defines catch-all fallback rewrite to /index.html for Vite SPA."""
        root_vercel_json = _BACKEND_DIR.parent / "vercel.json"
        self.assertTrue(root_vercel_json.exists(), "Root vercel.json must exist")

        with open(root_vercel_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        rewrites = data.get("rewrites", [])
        self.assertTrue(
            any(
                r.get("source") == "/(.*)" and r.get("destination") == "/index.html"
                for r in rewrites
            ),
            "Root vercel.json must have catch-all rewrite from /(.*) to /index.html",
        )
        self.assertFalse(
            data.get("cleanUrls", False),
            "cleanUrls must be disabled so .html is not stripped or redirected",
        )

    def test_main_py_ensures_backend_root_on_sys_path(self) -> None:
        """Verify app/main.py adds backend root to sys.path before app.* imports."""
        main_py = _BACKEND_DIR / "app" / "main.py"
        content = main_py.read_text(encoding="utf-8")

        sys_path_pos = content.find("sys.path.insert")
        app_import_pos = content.find("from app.")
        self.assertGreater(sys_path_pos, -1, "app/main.py must ensure backend root is on sys.path")
        self.assertGreater(app_import_pos, sys_path_pos, "sys.path setup must precede app.* imports")

    def test_pyproject_uv_and_runtime_dependency_coverage(self) -> None:
        """Verify pyproject.toml configures tool.uv.package=false and covers all app imports."""
        import sys as _sys

        pyproject_path = _BACKEND_DIR / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        uv_section = data.get("tool", {}).get("uv", {})
        self.assertIs(
            uv_section.get("package"),
            False,
            "tool.uv.package must be false so Vercel uv sync only bundles external deps into _vendor",
        )

        deps = data.get("project", {}).get("dependencies", [])
        pyproject_dep_names = {
            line.split(";")[0].split(">")[0].split("=")[0].split("<")[0].split("[")[0].strip().lower()
            for line in deps
        }

        req_lines = [
            line.strip().lower()
            for line in (_BACKEND_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        req_dep_names = {
            line.split(";")[0].split(">")[0].split("=")[0].split("<")[0].split("[")[0].strip()
            for line in req_lines
        }

        import_to_dist = {
            "fastapi": "fastapi",
            "pydantic": "pydantic",
            "pydantic_settings": "pydantic-settings",
            "sqlalchemy": "sqlalchemy",
            "argon2": "argon2-cffi",
            "jwt": "pyjwt",
        }

        external_imports: set[str] = set()
        for py_file in (_BACKEND_DIR / "app").rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if top not in _sys.stdlib_module_names and top != "app":
                            external_imports.add(top)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    if top not in _sys.stdlib_module_names and top != "app":
                        external_imports.add(top)

        for mod in external_imports:
            dist = import_to_dist.get(mod, mod)
            self.assertIn(dist, pyproject_dep_names, f"Missing {dist} in pyproject.toml dependencies")
            self.assertIn(dist, req_dep_names, f"Missing {dist} in requirements.txt")

    def test_backend_vercel_json_and_python_version_pin(self) -> None:
        """Verify backend/.python-version and backend/vercel.json avoid --system uv overrides."""
        py_version_file = _BACKEND_DIR / ".python-version"
        self.assertTrue(py_version_file.exists(), "backend/.python-version must exist")
        self.assertEqual(py_version_file.read_text(encoding="utf-8").strip(), "3.12")

        vercel_json = json.loads((_BACKEND_DIR / "vercel.json").read_text(encoding="utf-8"))
        self.assertEqual(vercel_json.get("framework"), "fastapi")
        self.assertIn("installCommand", vercel_json)
        self.assertIsNone(
            vercel_json.get("installCommand"),
            "installCommand must be null so Vercel runs managed uv sync into .venv",
        )

    def test_database_py_configures_serverless_nullpool_and_pgbouncer_prepare_threshold(self) -> None:
        """Verify database.py disables psycopg3 prepared statements and uses NullPool on Vercel."""
        db_py = (_BACKEND_DIR / "app" / "core" / "database.py").read_text(encoding="utf-8")
        self.assertIn("prepare_threshold", db_py)
        self.assertIn("NullPool", db_py)
        self.assertIn("VERCEL", db_py)
        self.assertIn("AWS_LAMBDA_FUNCTION_NAME", db_py)

    def test_config_py_strips_trailing_slashes_from_allowed_origins(self) -> None:
        """Verify config.py normalizes trailing slashes on ALLOWED_ORIGINS entries."""
        config_py = (_BACKEND_DIR / "app" / "core" / "config.py").read_text(encoding="utf-8")
        self.assertIn("text_val.rstrip(\"/\")", config_py)

    def test_alembic_migrations_form_single_linear_chain(self) -> None:
        """Verify Alembic revision files form a single unbroken linear chain with no duplicate heads."""
        versions_dir = _BACKEND_DIR / "alembic" / "versions"
        self.assertTrue(versions_dir.is_dir(), "alembic/versions directory must exist")

        revisions: dict[str, str | None] = {}
        for py_file in sorted(versions_dir.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            rev: str | None = None
            down_rev: str | None = None
            has_down_rev = False
            for node in tree.body:
                target_id = None
                value_node = None
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    target_id = node.targets[0].id
                    value_node = node.value
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    target_id = node.target.id
                    value_node = node.value
                if target_id == "revision" and value_node is not None:
                    rev = ast.literal_eval(value_node)
                elif target_id == "down_revision" and value_node is not None:
                    down_rev = ast.literal_eval(value_node)
                    has_down_rev = True

            self.assertIsNotNone(rev, f"Missing revision in {py_file.name}")
            self.assertTrue(has_down_rev, f"Missing down_revision in {py_file.name}")
            self.assertNotIn(rev, revisions, f"Duplicate revision {rev} found")
            revisions[rev] = down_rev  # type: ignore[index]

        self.assertGreaterEqual(len(revisions), 1, "At least one Alembic migration must exist")
        roots = [r for r, d in revisions.items() if d is None]
        self.assertEqual(len(roots), 1, f"Expected exactly 1 root migration, found {roots}")

        children: dict[str | None, list[str]] = {}
        for rev, down_rev in revisions.items():
            children.setdefault(down_rev, []).append(rev)
        heads = [r for r in revisions if r not in children]
        self.assertEqual(len(heads), 1, f"Expected single Alembic head, found {heads}")


if __name__ == "__main__":
    unittest.main()
