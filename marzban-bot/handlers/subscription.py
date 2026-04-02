"""
==============================================
  Subscription Handler
==============================================
Обработчик покупки и продления подписок.
"""

import logging
from datetime import datetime, timedelta

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.enums import ParseMode
from aiogram.filters import Text

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import async_session_maker
from database.models import User, Subscription, Referral, ReferralBonus, Payment
from keyboards.inline import (
    get_subscription_plans_keyboard,
    get_renew_subscription_keyboard,
    get_back_to_menu_keyboard,
)
from texts.messages import PAYMENT_MESSAGE, ERROR_MESSAGE
from api.marzban import MarzbanAPI, MarzbanAPIError
from config import settings, SUBSCRIPTION_PLANS, get_plan_by_id, is_admin

logger = logging.getLogger(__name__)

router = Router()


@router.callback_query(F.data == "buy_subscription")
async def callback_buy_subscription(callback: CallbackQuery):
    """
    Обработчик кнопки 'Купить подписку'.
    Показывает список доступных тарифов.
    """
    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        # Проверяем пользователя
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await callback.message.edit_text(
                "❌ Сначала зарегистрируйтесь: /start",
                parse_mode=ParseMode.HTML
            )
            await callback.answer()
            return

        # Проверяем есть ли у пользователя бесплатные месяцы
        has_bonus = user.free_months_earned > 0

        message_text = """
🛒 <b>Выберите тарифный план</b>

<b>Доступные тарифы:</b>
"""

        for plan in SUBSCRIPTION_PLANS.values():
            message_text += f"\n• {plan.name} — {plan.price_stars}⭐"

        if has_bonus:
            message_text += f"\n\n🎁 <b>У вас {user.free_months_earned} бесплатных месяцев!</b>"

        keyboard = get_subscription_plans_keyboard()

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            pass

        await callback.answer()


@router.callback_query(F.data.startswith("plan_"))
async def callback_select_plan(callback: CallbackQuery):
    """
    Обработчик выбора конкретного тарифа.
    Показывает информацию о тарифе и кнопки оплаты.
    """
    plan_id = callback.data.replace("plan_", "")
    plan = get_plan_by_id(plan_id)

    if not plan:
        await callback.answer("❌ Тариф не найден", show_alert=True)
        return

    message_text = PAYMENT_MESSAGE.format(
        plan_name=plan.name,
        duration_days=plan.duration_days,
        data_limit_gb=plan.data_limit_gb,
        price_stars=plan.price_stars,
        price_rub=plan.price_rub
    )

    # Создаём inline-клавиатуру для оплаты
    from keyboards.inline import get_payment_keyboard

    keyboard = get_payment_keyboard(
        plan_id=plan_id,
        price_stars=plan.price_stars,
        price_rub=plan.price_rub
    )

    try:
        await callback.message.edit_text(
            message_text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data == "renew_subscription")
async def callback_renew_subscription(callback: CallbackQuery):
    """
    Обработчик кнопки 'Продлить подписку'.
    Показывает варианты продления.
    """
    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await callback.answer("❌ Пользователь не найден", show_alert=True)
            return

        # Получаем текущую подписку
        sub_result = await session.execute(
            select(Subscription)
            .where(Subscription.user_id == user.id)
            .where(Subscription.is_active == True)
        )
        current_sub = sub_result.scalar_one_or_none()

        current_plan_id = current_sub.plan_id if current_sub else None

        keyboard = get_renew_subscription_keyboard(current_plan_id)

        message_text = """
💳 <b>Продление подписки</b>

Выберите новый тарифный план для продления.
Текущий лимит трафика будет сохранён и добавлен новый.
"""

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            pass

        await callback.answer()


@router.callback_query(F.data.startswith("renew_"))
async def callback_select_renew_plan(callback: CallbackQuery):
    """
    Обработчик выбора тарифа для продления.
    """
    plan_id = callback.data.replace("renew_", "")
    plan = get_plan_by_id(plan_id)

    if not plan:
        await callback.answer("❌ Тариф не найден", show_alert=True)
        return

    # Перенаправляем на обычную оплату с пометкой о продлении
    message_text = PAYMENT_MESSAGE.format(
        plan_name=f"{plan.name} (продление)",
        duration_days=plan.duration_days,
        data_limit_gb=plan.data_limit_gb,
        price_stars=plan.price_stars,
        price_rub=plan.price_rub
    )

    from keyboards.inline import get_payment_keyboard

    keyboard = get_payment_keyboard(
        plan_id=f"renew_{plan_id}",  # Префикс для пометки о продлении
        price_stars=plan.price_stars,
        price_rub=plan.price_rub
    )

    try:
        await callback.message.edit_text(
            message_text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data.startswith("use_bonus"))
async def callback_use_bonus(callback: CallbackQuery):
    """
    Обработчик использования бесплатного месяца.
    """
    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await callback.answer("❌ Пользователь не найден", show_alert=True)
            return

        if user.free_months_earned <= 0:
            await callback.answer("❌ У вас нет бесплатных месяцев", show_alert=True)
            return

        # Показываем подтверждение
        message_text = f"""
🎁 <b>Использовать бесплатный месяц?</b>

У вас <b>{user.free_months_earned}</b> бесплатных месяцев.

<b>Тариф:</b> 1 месяц / 100 ГБ (базовый)
<b>Бонус:</b> 30 дней бесплатно!

Нажмите 'Подтвердить' для активации.
"""

        from keyboards.inline import get_confirm_keyboard

        keyboard = get_confirm_keyboard("bonus")

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            pass

        await callback.answer()


@router.callback_query(F.data.startswith("confirm_bonus"))
async def callback_confirm_bonus(callback: CallbackQuery):
    """
    Подтверждение активации бесплатного месяца.
    """
    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user or user.free_months_earned <= 0:
            await callback.answer("❌ Нет доступных бонусов", show_alert=True)
            return

        try:
            # Создаём или обновляем подписку через Marzban API
            async with MarzbanAPI() as api:
                # Генерируем username для Marzban
                marzban_username = f"tg_{user.telegram_id}"

                # Пытаемся получить существующего пользователя
                try:
                    existing_user = await api.get_user(marzban_username)
                    # Если пользователь существует, продлеваем
                    await api.extend_subscription(
                        username=marzban_username,
                        additional_days=settings.free_month_days,
                        additional_gb=100
                    )
                except MarzbanAPIError as e:
                    if e.status_code == 404:
                        # Создаём нового пользователя
                        expire_timestamp = int((datetime.now() + timedelta(days=settings.free_month_days)).timestamp())
                        await api.create_user(
                            username=marzban_username,
                            data_limit=100 * (1024 ** 3),  # 100 GB
                            expire=expire_timestamp,
                            proxies=["vless", "shadowsocks"]
                        )
                    else:
                        raise

                # Уменьшаем количество бонусов
                user.free_months_earned -= 1

                # Создаём запись о подписке в БД
                subscription = Subscription(
                    user_id=user.id,
                    plan_id="bonus_1month",
                    plan_name="🎁 Бонусный месяц",
                    data_limit_bytes=100 * (1024 ** 3),
                    expires_at=datetime.now() + timedelta(days=settings.free_month_days),
                    marzban_username=marzban_username,
                    proxies_enabled="vless,shadowsocks"
                )
                session.add(subscription)

                # Создаём запись о платеже (бесплатно)
                payment = Payment(
                    user_id=user.id,
                    amount=0,
                    currency="BONUS",
                    status="completed",
                    payment_provider="bonus",
                    plan_id="bonus_1month"
                )
                session.add(payment)

                await session.commit()

                message_text = f"""
✅ <b>Бесплатный месяц активирован!</b>

<b>Детали:</b>
• Тариф: 🎁 Бонусный месяц
• Длительность: {settings.free_month_days} дней
• Трафик: 100 ГБ

Перейдите в профиль, чтобы скопировать ссылку на подписку!
"""

                keyboard = get_back_to_menu_keyboard()

                await callback.message.edit_text(
                    message_text,
                    parse_mode=ParseMode.HTML,
                    reply_markup=keyboard
                )
                await callback.answer("🎁 Бонус активирован!")

        except Exception as e:
            logger.error(f"Ошибка активации бонуса: {e}")
            await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)
