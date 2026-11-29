"""Vercel entrypoint for EnergyGrid FastAPI backend.

This entrypoint exposes a top-level `app` FastAPI instance for Vercel's
Python Serverless Function runtime when the Vercel project root is set to `backend`.
"""

import sys
from pathlib import Path

# Ensure backend root directory is on sys.path so 'app' package resolves cleanly
_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.main import app as _app, create_app

app = _app

__all__ = ["app", "create_app"]
