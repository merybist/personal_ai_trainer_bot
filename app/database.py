import asyncpg
from pathlib import Path

from app.config import settings

pool: asyncpg.Pool = None


async def get_pool() -> asyncpg.Pool:
    return pool


async def _run_bootstrap_migrations(db_pool: asyncpg.Pool):
    migration_path = Path(__file__).resolve().parent.parent / "migrations" / "init.sql"
    if not migration_path.exists():
        return

    schema_sql = migration_path.read_text(encoding="utf-8")
    async with db_pool.acquire() as conn:
        await conn.execute(schema_sql)


async def init_db():
    global pool
    pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=2,
        max_size=10,
    )
    await _run_bootstrap_migrations(pool)


async def close_db():
    global pool
    if pool:
        await pool.close()
