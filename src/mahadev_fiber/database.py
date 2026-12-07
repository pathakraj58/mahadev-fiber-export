"""PostgreSQL connection boundary."""
from collections.abc import Generator
from contextlib import contextmanager

import psycopg
from fastapi import HTTPException

from mahadev_fiber.config import Settings, get_settings


@contextmanager
def get_connection(settings: Settings | None = None) -> Generator[psycopg.Connection, None, None]:
    """Yield a PostgreSQL connection and close it after the request."""
    current = settings or get_settings()
    if current.database_url is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    # prepare_threshold=None keeps psycopg compatible with Supabase's transaction pooler.
    with psycopg.connect(current.database_url.get_secret_value(), prepare_threshold=None) as connection:
        yield connection
