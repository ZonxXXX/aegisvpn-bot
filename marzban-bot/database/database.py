"""
==============================================
  Database Connection Management
==============================================
Модуль управления подключением к базе данных SQLite.
Использует SQLAlchemy 2.0 с async движком для aiosqlite.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
    async_engine_from_config,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool

from config import settings

logger = logging.getLogger(__name__)

# Создание асинхронного движка базы данных
# Используем StaticPool для SQLite чтобы избежать проблем с параллельным доступом
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,  # Логируем SQL запросы в режиме отладки
    poolclass=StaticPool,  # Для SQLite в однопроцессном приложении
    connect_args={
        "check_same_thread": False,  # Разрешаем доступ к БД из разных потоков
    },
)

# Фабрика асинхронных сессий
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Не истекшать объекты после коммита
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """
    Базовый класс для всех моделей SQLAlchemy.
    Использует type annotations для автоматического маппинга колонок.
    """
    pass


async def init_database() -> None:
    """
    Инициализирует базу данных.
    Создает все таблицы если они еще не существуют.

    Это необходимо вызывать при старте приложения.
    """
    logger.info("Инициализация базы данных...")

    # Импортируем модели чтобы они были зарегистрированы в metadata
    from database.models import User, Subscription, Referral, Payment, ReferralBonus

    # Создаем все таблицы
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("База данных успешно инициализирована")


async def close_database() -> None:
    """
    Закрывает соединение с базой данных.
    Вызывается при корректном завершении работы приложения.
    """
    logger.info("Закрытие соединения с базой данных...")
    await engine.dispose()
    logger.info("Соединение с базой данных закрыто")


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Контекстный менеджер для получения асинхронной сессии БД.
    Автоматически коммитит транзакцию при успехе и откатывает при ошибке.

    Usage:
        async with get_session() as session:
            result = await session.execute(select(User).where(...))

    Yields:
        AsyncSession: Асинхронная сессия SQLAlchemy
    """
    session: AsyncSession = async_session_maker()
    try:
        yield session
        await session.commit()
    except Exception as e:
        await session.rollback()
        logger.error(f"Ошибка при работе с БД: {e}")
        raise
    finally:
        await session.close()
