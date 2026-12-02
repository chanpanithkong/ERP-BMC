from collections.abc import AsyncGenerator
from typing import Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def set_rls_context(
    session: AsyncSession,
    *,
    tenant_id: Optional[UUID],
    company_id: Optional[UUID],
    branch_id: Optional[UUID] = None,
) -> None:
    """SRS DD-01 / SEC-07: Populate PostgreSQL RLS session GUCs safely (no-op on SQLite tests)."""
    bind = session.get_bind()
    if not bind or bind.dialect.name != "postgresql":
        return
    if tenant_id:
        await session.execute(text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": str(tenant_id)})
    if company_id:
        await session.execute(text("SELECT set_config('app.company_id', :cid, true)"), {"cid": str(company_id)})
    if branch_id:
        await session.execute(text("SELECT set_config('app.branch_id', :bid, true)"), {"bid": str(branch_id)})


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
