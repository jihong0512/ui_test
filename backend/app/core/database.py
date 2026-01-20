"""
数据库连接和会话管理
"""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from loguru import logger
from app.core.config import settings

# 创建异步引擎（优化连接池配置）
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,  # 连接前ping，确保连接有效
    pool_size=20,  # 增加连接池大小
    max_overflow=30,  # 增加最大溢出连接数
    pool_recycle=3600,  # 1小时后回收连接
    pool_timeout=30,  # 获取连接的超时时间（秒）
    # aiomysql 连接参数
    connect_args={
        "connect_timeout": 10,  # 连接超时10秒
        "autocommit": False,
    },
)

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# 创建基类
Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    获取数据库会话
    """
    session = None
    try:
        session = AsyncSessionLocal()
        yield session
        await session.commit()
    except Exception as e:
        if session:
            try:
                await session.rollback()
            except Exception as rollback_error:
                logger.error(f"Rollback error: {rollback_error}")
        # 安全格式化异常信息，避免loguru格式化问题
        try:
            # 尝试正常格式化
            error_msg = f"Database session error: {str(e)}"
            logger.error(error_msg, exc_info=True)
        except (KeyError, ValueError) as format_error:
            # 如果格式化失败，使用安全的替代方案
            # 获取异常类型名称
            exception_type = type(e).__name__
            safe_error_msg = f"Database session error: [Complex exception - type: {exception_type}]"
            logger.error(safe_error_msg, exc_info=True)
            # 使用字符串拼接避免格式化问题
            original_repr = repr(str(e))[:200] + "..."
            logger.error("Original error details (safe logging): " + original_repr)
        # 如果是连接错误，尝试重新连接
        if "connection" in str(e).lower() or "can't connect" in str(e).lower():
            logger.warning("Database connection error detected, will retry on next request")
        raise
    finally:
        if session:
            try:
                await session.close()
            except Exception as close_error:
                logger.error(f"Session close error: {close_error}")


async def init_db():
    """
    初始化数据库
    """
    async with engine.begin() as conn:
        # 创建所有表
        await conn.run_sync(Base.metadata.create_all)

