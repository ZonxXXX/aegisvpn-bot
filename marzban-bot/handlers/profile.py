"""
==============================================
  Profile Handler
==============================================
Обработчик профиля пользователя.
Показывает информацию о подписке и кнопку копирования ссылки.
"""

import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.enums import ParseMode

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import async_session_maker
from database.models import User, Subscription
from keyboards.inline import get_profile_keyboard
from texts.messages import get_profile_message, NO_SUBSCRIPTION_MESSAGE
from api.marzban import MarzbanAPI, MarzbanAPIError
from config import settings

logger = logging.getLogger(__name__)

router = Router()


async def get_user_profile_data(
    user: User,
    session: AsyncSession
) -> dict:
    """
    Получает данные профиля пользователя.

    Args:
        user: Объект пользователя
        session: Асинхронная сессия БД

    Returns:
        Словарь с данными профиля
    """
    result = await session.execute(
        select(Subscription)
        .where(Subscription.user_id == user.id)
        .where(Subscription.is_active == True)
        .order_by(Subscription.expires_at.desc())
    )
    subscription = result.scalar_one_or_none()

    profile_data = {
        "username": user.username or str(user.telegram_id),
        "has_subscription": False,
        "subscription_status": "none",
        "subscription_url": None,
        "current_plan": None,
        "traffic_remaining_gb": 0,
        "days_remaining": 0,
        "data_used_gb": 0,
        "data_limit_gb": 0,
        "free_months": user.free_months_earned
    }

    if subscription and not subscription.is_expired:
        profile_data["has_subscription"] = True
        profile_data["subscription_status"] = "active"
        profile_data["current_plan"] = subscription.plan_name
        profile_data["traffic_remaining_gb"] = subscription.data_remaining_gb
        profile_data["days_remaining"] = subscription.days_remaining
        profile_data["data_used_gb"] = subscription.data_used_gb
        profile_data["data_limit_gb"] = subscription.data_limit_gb
        profile_data["subscription_url"] = f"https://{settings.bot_username}/sub/{user.referral_code}"

        # Пробуем получить актуальные данные из Marzban
        try:
            async with MarzbanAPI() as api:
                marzban_user = await api.get_user_as_model(user.marzban_username)
                if marzban_user:
                    profile_data["traffic_remaining_gb"] = marzban_user.data_remaining_gb
                    profile_data["days_remaining"] = marzban_user.days_remaining
                    profile_data["subscription_url"] = marzban_user.subscription_url
        except Exception as e:
            logger.warning(f"Не удалось получить данные из Marzban: {e}")

    elif subscription and subscription.is_expired:
        profile_data["subscription_status"] = "expired"
        profile_data["current_plan"] = subscription.plan_name
        profile_data["subscription_url"] = f"https://{settings.bot_username}/sub/{user.referral_code}"

    return profile_data


@router.callback_query(F.data == "profile")
async def callback_profile(callback: CallbackQuery):
    """
    Обработчик кнопки 'Профиль'.
    Показывает информацию о подписке и кнопки управления.
    """
    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        # Получаем пользователя
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await callback.message.edit_text(
                "❌ Вы не зарегистрированы. Напишите /start",
                parse_mode=ParseMode.HTML
            )
            await callback.answer()
            return

        # Получаем данные профиля
        profile_data = await get_user_profile_data(user, session)

        # Формируем сообщение
        if profile_data["has_subscription"]:
            message_text = get_profile_message(
                username=profile_data["username"],
                subscription_status=profile_data["subscription_status"],
                traffic_remaining_gb=profile_data["traffic_remaining_gb"],
                days_remaining=profile_data["days_remaining"],
                subscription_url=profile_data["subscription_url"],
                current_plan=profile_data["current_plan"],
                data_used_gb=profile_data["data_used_gb"],
                data_limit_gb=profile_data["data_limit_gb"],
                free_months=profile_data["free_months"]
            )
        else:
            message_text = get_profile_message(
                username=profile_data["username"],
                subscription_status="none",
                traffic_remaining_gb=0,
                days_remaining=0,
                subscription_url=None,
                current_plan=None,
                free_months=profile_data["free_months"]
            )

        # Формируем клавиатуру
        keyboard = get_profile_keyboard(
            subscription_url=profile_data["subscription_url"],
            has_subscription=profile_data["has_subscription"]
        )

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            # Если сообщение не изменилось, бот выдаст ошибку
            pass

        await callback.answer()


@router.message(F.text == "👤 Профиль")
async def message_profile(message: Message):
    """Обработчик текстовой кнопки 'Профиль'."""
    telegram_id = message.from_user.id

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await message.answer(
                "❌ Вы не зарегистрированы. Напишите /start",
                parse_mode=ParseMode.HTML
            )
            return

        profile_data = await get_user_profile_data(user, session)

        if profile_data["has_subscription"]:
            message_text = get_profile_message(
                username=profile_data["username"],
                subscription_status=profile_data["subscription_status"],
                traffic_remaining_gb=profile_data["traffic_remaining_gb"],
                days_remaining=profile_data["days_remaining"],
                subscription_url=profile_data["subscription_url"],
                current_plan=profile_data["current_plan"],
                data_used_gb=profile_data["data_used_gb"],
                data_limit_gb=profile_data["data_limit_gb"],
                free_months=profile_data["free_months"]
            )
        else:
            message_text = NO_SUBSCRIPTION_MESSAGE

        keyboard = get_profile_keyboard(
            subscription_url=profile_data["subscription_url"],
            has_subscription=profile_data["has_subscription"]
        )

        await message.answer(
            message_text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )
