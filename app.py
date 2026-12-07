"""Vercel entrypoint. Vercel auto-detects a FastAPI instance named ``app`` in ./app.py.

The application itself lives in src/mahadev_fiber; this shim only puts src/ on the
import path so the same code runs under uvicorn locally and as a Vercel Function.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from mahadev_fiber.main import app  # noqa: E402

__all__ = ["app"]
