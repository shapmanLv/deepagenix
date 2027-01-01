from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True, pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

# 每个并发任务必须单独创建和关闭会话；事务由调用方显式管理。
async_engine = create_async_engine(settings.database_url, pool_pre_ping=True, pool_size=settings.async_db_pool_size, max_overflow=settings.async_db_max_overflow)
AsyncSessionLocal = async_sessionmaker(bind=async_engine, expire_on_commit=False)
