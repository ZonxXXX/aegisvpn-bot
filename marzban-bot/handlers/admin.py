"""
==============================================
  Admin Handler
==============================================
Административные команды и функции бота.
Только для пользователей из списка ADMIN_IDS.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from aiogram import Router, F
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.enums import ParseMode
from aiogram.filters import Command, Text

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import async_session_maker
from database.models import User, Subscription, Payment, Referral
from keyboards.inline import get_admin_keyboard, get_back_to_menu_keyboard
from texts.messages import ADMIN_STATS_MESSAGE, ERROR_MESSAGE
from api.marzban import MarzbanAPI, MarzbanAPIError
from config import settings, is_admin, get_admin_ids

logger = logging.getLogger(__name__)

router = Router()


def admin_only(func):
    """
    Декоратор для проверки прав администратора.
    """
    async def wrapper(callback: CallbackQuery, *args, **kwargs):
        if not is_admin(callback.from_user.id):
            await callback.answer("❌ Доступ запрещён", show_alert=True)
            return
        return await func(callback, *args, **kwargs)
    return wrapper


def admin_only_message(func):
    """
    Декоратор для проверки прав администратора (для сообщений).
    """
    async def wrapper(message: Message, *args, **kwargs):
        if not is_admin(message.from_user.id):
            await message.answer("❌ Доступ запрещён")
            return
        return await func(message, *args, **kwargs)
    return wrapper


@router.message(Command("admin"))
@admin_only_message
async def cmd_admin(message: Message):
    """Команда /admin - вход в панель администратора."""
    await message.answer(
        "🔧 <b>Панель администратора</b>\n\n"
        "Выберите действие:",
        parse_mode=ParseMode.HTML,
        reply_markup=get_admin_keyboard()
    )


@router.callback_query(F.data == "admin_stats")
@admin_only
async def callback_admin_stats(callback: CallbackQuery):
    """Статистика бота."""
    async with async_session_maker() as session:
        # Общее количество пользователей
        users_result = await session.execute(select(func.count(User.id)))
        total_users = users_result.scalar() or 0

        # Активные подписки
        subs_result = await session.execute(
            select(func.count(Subscription.id))
            .where(Subscription.is_active == True)
            .where(Subscription.expires_at > datetime.now())
        )
        active_subs = subs_result.scalar() or 0

        # Общее количество рефералов
        refs_result = await session.execute(select(func.count(Referral.id)))
        total_referrals = refs_result.scalar() or 0

        # Общее количество платежей
        payments_result = await session.execute(select(func.count(Payment.id)))
        total_payments = payments_result.scalar() or 0

        # Доход за месяц
        month_ago = datetime.now() - timedelta(days=30)
        revenue_result = await session.execute(
            select(func.sum(Payment.amount))
            .where(Payment.status == "completed")
            .where(Payment.created_at >= month_ago)
        )
        monthly_revenue = revenue_result.scalar() or 0

        # Общий доход
        total_revenue_result = await session.execute(
            select(func.sum(Payment.amount))
            .where(Payment.status == "completed")
        )
        total_revenue = total_revenue_result.scalar() or 0

        message_text = ADMIN_STATS_MESSAGE.format(
            total_users=total_users,
            active_subs=active_subs,
            total_referrals=total_referrals,
            total_payments=total_payments,
            monthly_revenue=monthly_revenue,
            total_revenue=total_revenue
        )

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="admin_stats")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")]
        ])

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            pass

        await callback.answer()


@router.callback_query(F.data == "admin_users")
@admin_only
async def callback_admin_users(callback: CallbackQuery):
    """Список пользователей."""
    async with async_session_maker() as session:
        # Получаем последних пользователей
        result = await session.execute(
            select(User).order_by(User.created_at.desc()).limit(20)
        )
        users = result.scalars().all()

        if not users:
            message_text = "👥 <b>Пользователи</b>\n\nПользователей пока нет."
        else:
            lines = ["👥 <b>Последние пользователи:</b>\n"]
            for user in users:
                # Проверяем активность подписки
                sub_result = await session.execute(
                    select(Subscription)
                    .where(Subscription.user_id == user.id)
                    .where(Subscription.is_active == True)
                )
                has_sub = sub_result.scalar_one_or_none() is not None
                status = "✅" if has_sub else "⏳"

                name = user.full_name or user.username or str(user.telegram_id)
                lines.append(f"{status} {name} ({user.telegram_id})")

            message_text = "\n".join(lines[:15])  # Ограничиваем вывод

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")]
        ])

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            pass

        await callback.answer()


@router.callback_query(F.data == "admin_sync")
@admin_only
async def callback_admin_sync(callback: CallbackQuery):
    """Синхронизация с Marzban API."""
    await callback.message.edit_text(
        "⏳ <b>Синхронизация...</b>\n\n"
        "Проверяю связь с панелью Marzban...",
        parse_mode=ParseMode.HTML
    )

    try:
        async with MarzbanAPI() as api:
            # Простой запрос для проверки связи
            await api.get_users()

        message_text = "✅ <b>Связь с Marzban установлена!</b>\n\nAPI доступен и работает корректно."

    except Exception as e:
        logger.error(f"Ошибка синхронизации с Marzban: {e}")
        message_text = f"❌ <b>Ошибка связи с Marzban</b>\n\n{str(e)}"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Повторить", callback_data="admin_sync")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")]
    ])

    try:
        await callback.message.edit_text(
            message_text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard
        )
    except Exception:
        pass

    await callback.answer()


@router.callback_query(F.data == "admin_broadcast")
@admin_only
async def callback_admin_broadcast(callback: CallbackQuery):
    """Заглушка для рассылки."""
    await callback.answer(
        "📢 Функция рассылки временно недоступна.\n"
        "Для рассылки используйте отдельный скрипт.",
        show_alert=True
    )


# ===============================
# Admin Commands
# ===============================

@router.message(Command("stats"))
@admin_only_message
async def cmd_stats(message: Message):
    """Команда /stats - быстрая статистика."""
    async with async_session_maker() as session:
        users_result = await session.execute(select(func.count(User.id)))
        total_users = users_result.scalar() or 0

        subs_result = await session.execute(
            select(func.count(Subscription.id))
            .where(Subscription.is_active == True)
        )
        active_subs = subs_result.scalar() or 0

        await message.answer(
            f"📊 <b>Статистика:</b>\n\n"
            f"👥 Всего пользователей: {total_users}\n"
            f"✅ Активных подписок: {active_subs}",
            parse_mode=ParseMode.HTML
        )


@router.message(Command("user"))
@admin_only_message
async def cmd_user(message: Message):
    """Команда /user <telegram_id> - информация о пользователе."""
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("❌ Использование: /user <telegram_id>")
        return

    try:
        target_id = int(args[1])
    except ValueError:
        await message.answer("❌ Неверный формат Telegram ID")
        return

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == target_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await message.answer(f"❌ Пользователь {target_id} не найден")
            return

        # Получаем подписку
        sub_result = await session.execute(
            select(Subscription)
            .where(Subscription.user_id == user.id)
            .order_by(Subscription.created_at.desc())
        )
        subscription = sub_result.scalar_one_or_none()

        # Получаем рефералов
        refs_result = await session.execute(
            select(func.count(Referral.id))
            .where(Referral.referrer_id == user.id)
        )
        referrals_made = refs_result.scalar() or 0

        info_text = f"""
👤 <b>Информация о пользователе</b>

<b>Telegram ID:</b> {user.telegram_id}
<b>Username:</b> @{user.username or '—'}
<b>Имя:</b> {user.full_name}
<b>Регистрация:</b> {user.created_at.strftime('%d.%m.%Y %H:%M')}
<b>Marzban:</b> {user.marzban_username or '—'}
<b>Рефералов:</b> {referrals_made}
<b>Бонусов:</b> {user.free_months_earned}
"""

        if subscription:
            status = "✅ Активна" if subscription.is_active and not subscription.is_expired else "❌ Истекла"
            info_text += f"""
<b>Подписка:</b>
• Тариф: {subscription.plan_name}
• Статус: {status}
• Истекает: {subscription.expires_at.strftime('%d.%m.%Y')}
• Трафик: {subscription.data_used_gb:.1f}/{subscription.data_limit_gb:.0f} ГБ
"""
        else:
            info_text += "\n<b>Подписка:</b> Нет"

        await message.answer(info_text, parse_mode=ParseMode.HTML)


@router.message(Command("grant_bonus"))
@admin_only_message
async def cmd_grant_bonus(message: Message):
    """Команда /grant_bonus <telegram_id> [количество] - выдать бонус."""
    args = message.text.split(maxsplit=2)
    if len(args) < 2:
        await message.answer("❌ Использование: /grant_bonus <telegram_id> [кол-во]")
        return

    try:
        target_id = int(args[1])
        bonus_count = int(args[2]) if len(args) > 2 else 1
    except ValueError:
        await message.answer("❌ Неверный формат")
        return

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == target_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            await message.answer(f"❌ Пользователь {target_id} не найден")
            return

        user.free_months_earned += bonus_count
        await session.commit()

        await message.answer(
            f"✅ Пользователю {target_id} начислено {bonus_count} бонусов.\n"
            f"Всего бонусов: {user.free_months_earned}"
        )
