"""
==============================================
  Start Command Handler
==============================================
Обработчик команды /start и регистрация новых пользователей.
"""

import logging
import secrets
from datetime import datetime

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandStart
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import async_session_maker
from database.models import User, Referral
from keyboards.inline import get_main_menu_keyboard
from texts.messages import WELCOME_MESSAGE
from config import settings

logger = logging.getLogger(__name__)

router = Router()


def generate_referral_code() -> str:
    """
    Генерирует уникальный реферальный код.

    Returns:
        Уникальный код из 8 символов
    """
    # Используем криптографически безопасный генератор
    return secrets.token_hex(4).upper()  # 8 символов


async def get_or_create_user(
    message: Message,
    session: AsyncSession
) -> User:
    """
    Получает существующего пользователя или создаёт нового.

    Args:
        message: Сообщение от пользователя
        session: Асинхронная сессия БД

    Returns:
        Объект User
    """
    telegram_id = message.from_user.id

    # Пытаемся найти пользователя
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()

    if user:
        # Обновляем данные если изменились
        user.username = message.from_user.username
        user.full_name = message.from_user.full_name
        await session.commit()
        logger.info(f"Пользователь {telegram_id} вернулся в бота")
        return user

    # Создаём нового пользователя
    new_user = User(
        telegram_id=telegram_id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        referral_code=generate_referral_code()
    )

    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)

    logger.info(f"Новый пользователь {telegram_id} зарегистрирован!")

    return new_user


async def process_referral(
    referred_user: User,
    referrer_code: str,
    session: AsyncSession
) -> bool:
    """
    Обрабатывает реферальную связь.

    Args:
        referred_user: Пользователь который перешёл по реферальной ссылке
        referrer_code: Реферальный код пригласившего
        session: Асинхронная сессия БД

    Returns:
        True если реферальная связь успешно создана
    """
    if not referrer_code:
        return False

    # Находим пригласившего пользователя
    result = await session.execute(
        select(User).where(User.referral_code == referrer_code)
    )
    referrer = result.scalar_one_or_none()

    if not referrer:
        logger.warning(f"Реферальный код {referrer_code} не найден")
        return False

    # Нельзя приглашать самого себя
    if referrer.telegram_id == referred_user.telegram_id:
        logger.warning("Пользователь попытался использовать свой же реферальный код")
        return False

    # Проверяем, что реферальная связь ещё не существует
    existing = await session.execute(
        select(Referral).where(
            Referral.referred_id == referred_user.id
        )
    )
    if existing.scalar_one_or_none():
        logger.info("Реферальная связь уже существует")
        return False

    # Создаём реферальную связь
    referral = Referral(
        referrer_id=referrer.id,
        referred_id=referred_user.id
    )
    session.add(referral)
    await session.commit()

    logger.info(f"Реферальная связь создана: {referrer.telegram_id} -> {referred_user.telegram_id}")
    return True


@router.message(CommandStart())
async def cmd_start(message: Message):
    """
    Обработчик команды /start.

    Проверяет наличие реферального кода в аргументах,
    регистрирует пользователя и показывает приветственное сообщение.
    """
    # Получаем реферальный код из аргументов команды
    # Формат: /start REFCODE
    args = message.text.split(maxsplit=1)
    referrer_code = args[1] if len(args) > 1 else None

    async with async_session_maker() as session:
        # Создаём или получаем пользователя
        user = await get_or_create_user(message, session)

        # Обрабатываем реферальную связь если есть код
        if referrer_code:
            await process_referral(user, referrer_code, session)

        # Формируем приветственное сообщение
        welcome_text = WELCOME_MESSAGE

        # Добавляем информацию о реферальном бонусе если перешёл по ссылке
        if referrer_code:
            welcome_text += f"""
🎁 <b>Вы пришли по приглашению друга!</b>
После оплаты подписки вы оба получите бонус!
"""

        try:
            await message.answer(
                welcome_text,
                parse_mode=ParseMode.HTML,
                reply_markup=get_main_menu_keyboard()
            )
        except TelegramAPIError as e:
            logger.error(f"Ошибка отправки сообщения: {e}")
            # Пробуем отправить без reply_markup
            await message.answer(welcome_text, parse_mode=ParseMode.HTML)


@router.message(Command("menu"))
async def cmd_menu(message: Message):
    """Команда /menu для быстрого доступа к главному меню."""
    await message.answer(
        "🏠 <b>Главное меню</b>",
        parse_mode=ParseMode.HTML,
        reply_markup=get_main_menu_keyboard()
    )


@router.callback_query(F.data == "main_menu")
async def callback_main_menu(callback: CallbackQuery):
    """Обработчик кнопки возврата в главное меню."""
    await callback.message.edit_text(
        WELCOME_MESSAGE,
        parse_mode=ParseMode.HTML,
        reply_markup=get_main_menu_keyboard()
    )
    await callback.answer()
