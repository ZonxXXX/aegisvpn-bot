"""
==============================================
  Referral Handler
==============================================
Обработчик реферальной программы.
Управление рефералами, начисление бонусов.
"""

import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ParseMode
from aiogram.filters import Text

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import async_session_maker
from database.models import User, Referral, ReferralBonus, Subscription
from keyboards.inline import get_referral_keyboard, get_back_to_menu_keyboard
from texts.messages import REFERRAL_MESSAGE, get_bounty_info_message, BONUS_ACTIVATED_MESSAGE
from api.marzban import MarzbanAPI
from config import settings

logger = logging.getLogger(__name__)

router = Router()


def get_referral_url(bot_username: str, referral_code: str) -> str:
    """
    Формирует реферальную ссылку.

    Args:
        bot_username: Username бота
        referral_code: Реферальный код пользователя

    Returns:
        Полная реферальная ссылка
    """
    if bot_username:
        return f"https://t.me/{bot_username}?start={referral_code}"
    return f"https://t.me/{bot_username}/start/{referral_code}"


async def count_valid_referrals(user: User, session: AsyncSession) -> int:
    """
    Считает количество валидных рефералов.
    Валидный реферал — это тот, кто оплатил подписку минимум на 1 месяц.

    Args:
        user: Пригласивший пользователь
        session: Сессия БД

    Returns:
        Количество валидных рефералов
    """
    # Получаем все реферальные связи
    result = await session.execute(
        select(Referral)
        .where(Referral.referrer_id == user.id)
        .where(Referral.is_valid == True)
    )
    referrals = result.scalars().all()

    return len(referrals)


async def check_and_award_bonus(user: User, session: AsyncSession) -> bool:
    """
    Проверяет и начисляет бонус за рефералов.
    Вызывается когда реферал оплачивает подписку.

    Args:
        user: Пользователь для проверки
        session: Сессия БД

    Returns:
        True если бонус начислен
    """
    valid_referrals = await count_valid_referrals(user, session)

    # Проверяем достижение цели
    if valid_referrals > 0 and valid_referrals % settings.referral_target == 0:
        # Определяем сколько полных комплектов достигнуто
        bonus_count = valid_referrals // settings.referral_target

        # Проверяем сколько бонусов уже было выдано
        result = await session.execute(
            select(func.count(ReferralBonus.id))
            .where(ReferralBonus.user_id == user.id)
            .where(ReferralBonus.bonus_type == "free_month")
        )
        existing_bonuses = result.scalar() or 0

        # Начисляем новые бонусы
        new_bonuses = bonus_count - existing_bonuses
        if new_bonuses > 0:
            user.free_months_earned += new_bonuses

            # Создаём записи о бонусах
            for _ in range(new_bonuses):
                bonus = ReferralBonus(
                    user_id=user.id,
                    bonus_type="free_month",
                    amount=1
                )
                session.add(bonus)

            await session.commit()
            logger.info(f"Пользователю {user.telegram_id} начислено {new_bonuses} бонусов")
            return True

    return False


@router.callback_query(F.data == "referral")
async def callback_referral(callback: CallbackQuery):
    """
    Обработчик кнопки 'Реферальная программа'.
    Показывает информацию о рефералах и бонусах.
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
                "❌ Сначала зарегистрируйтесь: /start",
                parse_mode=ParseMode.HTML
            )
            await callback.answer()
            return

        # Считаем валидные рефералы
        valid_referrals = await count_valid_referrals(user, session)

        # Проверяем есть ли неиспользованный бонус
        bonus_result = await session.execute(
            select(ReferralBonus)
            .where(ReferralBonus.user_id == user.id)
            .where(ReferralBonus.is_used == False)
        )
        unused_bonus = bonus_result.scalar_one_or_none()

        # Формируем ссылку
        referral_url = get_referral_url(settings.bot_username, user.referral_code)

        # Информация о бонусе
        bounty_info = get_bounty_info_message(
            referrals_needed=settings.referral_target,
            referrals_count=valid_referrals % settings.referral_target
        )

        # Если достигнута цель и есть полный комплект
        if valid_referrals >= settings.referral_target:
            complete_sets = valid_referrals // settings.referral_target
            if unused_bonus or user.free_months_earned > 0:
                bounty_info = f"🎉 <b>Вы можете активировать {user.free_months_earned} бесплатных месяцев!</b>"
            else:
                bounty_info = f"✅ Выполнено! Заработано бонусов: {complete_sets}"

        message_text = REFERRAL_MESSAGE.format(
            referral_code=user.referral_code,
            referral_url=referral_url,
            referrals_count=valid_referrals,
            referrals_needed=settings.referral_target,
            bounty_info=bounty_info
        )

        keyboard = get_referral_keyboard(
            referral_code=user.referral_code,
            referral_url=referral_url,
            referrals_count=valid_referrals,
            referrals_needed=settings.referral_target,
            has_bonus=user.free_months_earned > 0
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


@router.callback_query(F.data == "activate_bonus")
async def callback_activate_bonus(callback: CallbackQuery):
    """
    Обработчик активации накопленного бонуса.
    Перенаправляет на покупку с использованием бонуса.
    """
    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user or user.free_months_earned <= 0:
            await callback.answer("❌ У вас нет бонусов", show_alert=True)
            return

        message_text = f"""
🎁 <b>Активация бонусов</b>

У вас <b>{user.free_months_earned}</b> бесплатных месяцев!

Выберите тариф для активации бонуса:
"""

        from keyboards.inline import get_subscription_plans_keyboard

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


@router.callback_query(F.data == "referral_stats")
async def callback_referral_stats(callback: CallbackQuery):
    """
    Показывает детальную статистику рефералов.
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

        # Получаем все рефералы
        referrals_result = await session.execute(
            select(Referral).where(Referral.referrer_id == user.id)
        )
        referrals = referrals_result.scalars().all()

        # Формируем список рефералов
        referrals_list = []
        for ref in referrals:
            referred_result = await session.execute(
                select(User).where(User.id == ref.referred_id)
            )
            referred = referred_result.scalar_one_or_none()

            if referred:
                status = "✅" if ref.is_valid else "⏳"
                referrals_list.append(
                    f"{status} {referred.full_name or referred.username or referred.telegram_id}"
                )

        if referrals_list:
            refs_text = "\n".join(referrals_list)
        else:
            refs_text = "Пока нет рефералов"

        valid_count = sum(1 for r in referrals if r.is_valid)

        message_text = f"""
📊 <b>Статистика рефералов</b>

<b>Всего приглашений:</b> {len(referrals)}
<b>Активных:</b> {valid_count}
<b>Нужно для бонуса:</b> {settings.referral_target}

<b>Ваши рефералы:</b>
{refs_text}
"""

        keyboard = get_back_to_menu_keyboard()

        try:
            await callback.message.edit_text(
                message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard
            )
        except Exception:
            pass

        await callback.answer()


async def validate_referral_on_payment(user: User, plan_id: str, session: AsyncSession):
    """
    Валидирует реферальную связь после оплаты.
    Вызывается после успешной оплаты приглашённым пользователем.

    Args:
        user: Пользователь который оплатил
        plan_id: Оплаченный тариф
        session: Сессия БД
    """
    # Находим реферальную связь
    referral_result = await session.execute(
        select(Referral)
        .where(Referral.referred_id == user.id)
        .where(Referral.is_valid == False)
    )
    referral = referral_result.scalar_one_or_none()

    if not referral:
        logger.info(f"Реферальная связь не найдена для пользователя {user.telegram_id}")
        return

    # Проверяем что оплаченный тариф соответствует минимальным требованиям
    plan = SUBSCRIPTION_PLANS.get(plan_id)
    if not plan or plan.duration_days < 30:
        logger.info(f"Тариф {plan_id} не соответствует требованиям для реферала")
        return

    # Валидируем реферала
    referral.is_valid = True
    referral.subscription_id = user.id  # Упрощённо - сохраняем ID

    # Получаем пригласившего и начисляем бонус
    referrer_result = await session.execute(
        select(User).where(User.id == referral.referrer_id)
    )
    referrer = referrer_result.scalar_one_or_none()

    if referrer:
        await check_and_award_bonus(referrer, session)
        logger.info(f"Реферал {user.telegram_id} активирован, бонус начислен рефереру {referrer.telegram_id}")

    await session.commit()
