"""PostgreSQL connection boundary."""
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from fastapi import HTTPException

from mahadev_fiber.config import Settings, get_settings


@contextmanager
def get_connection(settings: Settings | None = None) -> Iterator[psycopg.Connection]:
    """Yield a PostgreSQL connection and close it after the request."""
    current = settings or get_settings()
    if current.database_url is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    with psycopg.connect(current.database_url.get_secret_value()) as connection:
        yield connection
