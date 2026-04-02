#!/usr/bin/env python3
"""
==============================================
  Marzban VPN Telegram Bot
==============================================
Telegram-бот для управления подписками VPN через панель Marzban.

Возможности:
- Регистрация и авторизация пользователей
- Покупка и продление VPN подписок
- Реферальная программа (3 реферала = 1 месяц бесплатно)
- Оплата через Telegram Stars
- Административная панель

Запуск:
    python main.py

Переменные окружения (см. .env.example):
    BOT_TOKEN - Токен Telegram бота
    MARZBAN_URL - URL панели Marzban
    MARZBAN_USERNAME - Логин админа Marzban
    MARZBAN_PASSWORD - Пароль админа Marzban
"""

import logging
import sys
from pathlib import Path

# Добавляем путь к проекту в sys.path
sys.path.insert(0, str(Path(__file__).parent))

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.types.input_file import FSInputFile

from config import settings
from database.database import init_database, close_database
from handlers import (
    start_router,
    profile_router,
    subscription_router,
    referral_router,
    payment_router,
    admin_router,
    help_router,
)

# ===============================
# Logging Configuration
# ===============================

# Настраиваем логирование
log_level = logging.DEBUG if settings.debug else logging.INFO

logging.basicConfig(
    level=log_level,
    format="%(asctime)s | %(name)-20s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            Path(__file__).parent / "bot.log",
            encoding="utf-8"
        )
    ]
)

logger = logging.getLogger(__name__)


# ===============================
# Bot Setup
# ===============================

# Создаём бота с настройками по умолчанию
bot = Bot(
    token=settings.bot_token,
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML,
        link_preview_is_disabled=True
    )
)

# Создаём диспетчер
dp = Dispatcher()

# Регистрируем роутеры
dp.include_routers(
    start_router,
    help_router,
    profile_router,
    subscription_router,
    referral_router,
    payment_router,
    admin_router,
)


# ===============================
# Global Handlers
# ===============================

@dp.message(Command("cancel"))
async def cmd_cancel(message: Message):
    """Команда /cancel для отмены текущего действия."""
    await message.answer(
        "❌ Действие отменено.\n"
        "Используйте /menu для возврата в главное меню."
    )


@dp.message()
async def echo_handler(message: Message):
    """
    Обработчик всех остальных сообщений.
    """
    # Игнорируем команды, они обрабатываются роутерами
    if message.text and message.text.startswith("/"):
        return

    await message.answer(
        "🤔 Я не понимаю это сообщение.\n"
        "Используйте /menu для доступа к командам бота."
    )


# ===============================
# Lifecycle Events
# ===============================

async def on_startup():
    """
    Действия при запуске бота.
    """
    logger.info("=" * 50)
    logger.info("🚀 Запуск Marzban VPN Bot...")
    logger.info("=" * 50)

    # Инициализируем базу данных
    try:
        await init_database()
        logger.info("✅ База данных инициализирована")
    except Exception as e:
        logger.error(f"❌ Ошибка инициализации БД: {e}")
        raise

    # Получаем информацию о боте
    try:
        bot_info = await bot.get_me()
        settings.bot_username = bot_info.username
        logger.info(f"✅ Бот: @{bot_info.username}")
        logger.info(f"   ID: {bot_info.id}")
    except Exception as e:
        logger.error(f"❌ Не удалось получить информацию о боте: {e}")

    # Проверяем связь с Marzban
    try:
        from api.marzban import MarzbanAPI
        async with MarzbanAPI() as api:
            logger.info(f"✅ Marzban API: {settings.marzban_url}")
    except Exception as e:
        logger.warning(f"⚠️ Не удалось подключиться к Marzban: {e}")
        logger.warning("   Бот запущен, но функции подписок будут недоступны")

    logger.info("=" * 50)
    logger.info("✅ Бот успешно запущен!")
    logger.info("=" * 50)


async def on_shutdown():
    """
    Действия при остановке бота.
    """
    logger.info("=" * 50)
    logger.info("🛑 Остановка бота...")

    # Закрываем соединение с БД
    await close_database()
    logger.info("✅ Соединение с БД закрыто")

    # Закрываем сессию бота
    await bot.session.close()
    logger.info("✅ Сессия бота закрыта")

    logger.info("🛑 Бот остановлен")
    logger.info("=" * 50)


# ===============================
# Main Entry Point
# ===============================

async def main():
    """
    Главная функция запуска бота.
    """
    try:
        # Выполняем действия при старте
        await on_startup()

        # Запускаем polling
        logger.info("📡 Запуск polling...")

        await dp.start_polling(
            bot,
            allowed_updates=[
                "message",
                "callback_query",
                "pre_checkout_query",
                "successful_payment"
            ]
        )

    except KeyboardInterrupt:
        logger.info("Получен сигнал прерывания (Ctrl+C)")
    except Exception as e:
        logger.exception(f"Критическая ошибка: {e}")
        raise
    finally:
        await on_shutdown()


if __name__ == "__main__":
    # Проверяем обязательные переменные окружения
    if not settings.bot_token:
        logger.error("❌ BOT_TOKEN не установлен!")
        logger.error("   Скопируйте .env.example в .env и заполните BOT_TOKEN")
        sys.exit(1)

    if not settings.marzban_password:
        logger.warning("⚠️ MARZBAN_PASSWORD не установлен!")
        logger.warning("   Функции подписок будут недоступны")

    # Запускаем бота
    try:
        import asyncio
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
