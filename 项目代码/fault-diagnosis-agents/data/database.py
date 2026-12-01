"""Database connection and session management."""

import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from .models import Base
from utils.config import settings
from utils.logger import logger


engine = create_async_engine(
    settings.database_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
)

async_session_maker = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    os.makedirs("data", exist_ok=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for statement in _COLUMN_UPGRADES:
            await conn.execute(text(statement))
    
    logger.info("Database initialized successfully")


_COLUMN_UPGRADES = [
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS order_kind VARCHAR(20) DEFAULT '故障'",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS escalation TEXT",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS spare_note TEXT",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS check_stage VARCHAR(50)",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS part_name VARCHAR(100)",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS resume_action VARCHAR(50)",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS repeat_note TEXT",
    "ALTER TABLE work_orders ADD COLUMN IF NOT EXISTS acknowledged BOOLEAN DEFAULT FALSE",
    "ALTER TABLE quality_alerts ADD COLUMN IF NOT EXISTS cause_devices VARCHAR(200)",
    "ALTER TABLE quality_alerts ADD COLUMN IF NOT EXISTS inspection_items VARCHAR(200)",
    "ALTER TABLE quality_alerts ADD COLUMN IF NOT EXISTS sample_passed INTEGER DEFAULT 0",
    "ALTER TABLE quality_alerts ADD COLUMN IF NOT EXISTS escalation TEXT",
    "ALTER TABLE device_meters ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP",
    "ALTER TABLE shift_handovers ADD COLUMN IF NOT EXISTS payload TEXT",
]


async def close_db():
    await engine.dispose()
    logger.info("Database connection closed")
