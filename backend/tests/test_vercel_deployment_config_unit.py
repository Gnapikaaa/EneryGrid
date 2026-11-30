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


if __name__ == "__main__":
    unittest.main()
