from contextlib import asynccontextmanager
from pathlib import Path

from psycopg_pool import ConnectionPool

from app.core.config import get_settings


class Database:
    def __init__(self):
        self.pool = ConnectionPool(get_settings().database_url, open=False, min_size=1, max_size=8)

    def open(self):
        self.pool.open(wait=True)
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        with self.pool.connection() as connection:
            connection.execute(schema)

    def close(self):
        self.pool.close()

    @asynccontextmanager
    async def lifespan(self):
        self.open()
        try:
            yield
        finally:
            self.close()


database = Database()
