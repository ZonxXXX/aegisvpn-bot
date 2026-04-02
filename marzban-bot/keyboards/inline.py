"""
==============================================
  Inline Keyboards
==============================================
Inline клавиатуры для Telegram бота.
Создают интерактивные кнопки под сообщениями.
"""

from typing import Optional, List, Callable

from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import SUBSCRIPTION_PLANS


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """
    Главное меню бота с основными действиями.

    Returns:
        InlineKeyboardMarkup с кнопками главного меню
    """
    builder = InlineKeyboardBuilder()

    # Кнопки главного меню
    builder.row(
        InlineKeyboardButton(
            text="👤 Профиль",
            callback_data="profile"
        ),
        InlineKeyboardButton(
            text="🛒 Купить подписку",
            callback_data="buy_subscription"
        )
    )

    builder.row(
        InlineKeyboardButton(
            text="🎁 Реферальная программа",
            callback_data="referral"
        ),
        InlineKeyboardButton(
            text="ℹ️ Помощь",
            callback_data="help"
        )
    )

    return builder.as_markup()


def get_profile_keyboard(
    subscription_url: Optional[str] = None,
    has_subscription: bool = False
) -> InlineKeyboardMarkup:
    """
    Клавиатура профиля пользователя.

    Args:
        subscription_url: URL подписки для копирования
        has_subscription: Есть ли активная подписка

    Returns:
        InlineKeyboardMarkup с кнопками профиля
    """
    builder = InlineKeyboardBuilder()

    # Кнопка копирования ссылки на подписку
    if subscription_url:
        builder.row(
            InlineKeyboardButton(
                text="📋 Скопировать ссылку подписки",
                url=f"https://t.me/share/url?url={subscription_url}&text=Моя%20VPN%20подписка"
            )
        )

    # Кнопки управления
    if has_subscription:
        builder.row(
            InlineKeyboardButton(
                text="💳 Продлить подписку",
                callback_data="renew_subscription"
            )
        )
    else:
        builder.row(
            InlineKeyboardButton(
                text="🛒 Купить подписку",
                callback_data="buy_subscription"
            )
        )

    # Вернуться в меню
    builder.row(
        InlineKeyboardButton(
            text="🔙 Главное меню",
            callback_data="main_menu"
        )
    )

    return builder.as_markup()


def get_subscription_plans_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура выбора тарифного плана.

    Returns:
        InlineKeyboardMarkup со списком тарифов
    """
    builder = InlineKeyboardBuilder()

    # Добавляем кнопки для каждого тарифа
    for plan in SUBSCRIPTION_PLANS.values():
        # Формируем текст кнопки с ценой
        button_text = f"{plan.name} — {plan.price_stars}⭐"

        builder.row(
            InlineKeyboardButton(
                text=button_text,
                callback_data=f"plan_{plan.plan_id}"
            )
        )

    # Кнопка использования бонуса
    builder.row(
        InlineKeyboardButton(
            text="🎁 Использовать бесплатный месяц",
            callback_data="use_bonus"
        )
    )

    # Вернуться назад
    builder.row(
        InlineKeyboardButton(
            text="🔙 Назад",
            callback_data="main_menu"
        )
    )

    return builder.as_markup()


def get_payment_keyboard(
    plan_id: str,
    price_stars: int,
    price_rub: float
) -> InlineKeyboardMarkup:
    """
    Клавиатура выбора способа оплаты.

    Args:
        plan_id: ID выбранного тарифа
        price_stars: Цена в Stars
        price_rub: Цена в рублях

    Returns:
        InlineKeyboardMarkup с вариантами оплаты
    """
    builder = InlineKeyboardBuilder()

    # Оплата через Telegram Stars
    builder.row(
        InlineKeyboardButton(
            text=f"⭐ Оплатить {price_stars} Stars",
            callback_data=f"pay_stars_{plan_id}"
        )
    )

    # Оплата через YooKassa (заглушка)
    builder.row(
        InlineKeyboardButton(
            text=f"💳 Оплатить {price_rub}₽ (Карта)",
            callback_data=f"pay_yookassa_{plan_id}"
        )
    )

    # Отмена
    builder.row(
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="buy_subscription"
        )
    )

    return builder.as_markup()


def get_confirm_keyboard(
    action: str,
    plan_id: Optional[str] = None
) -> InlineKeyboardMarkup:
    """
    Клавиатура подтверждения действия.

    Args:
        action: Тип действия (confirm_payment, use_bonus, etc.)
        plan_id: ID тарифа если есть

    Returns:
        InlineKeyboardMarkup с кнопками подтверждения
    """
    builder = InlineKeyboardBuilder()

    data = f"confirm_{action}"
    if plan_id:
        data += f"_{plan_id}"

    builder.row(
        InlineKeyboardButton(
            text="✅ Подтвердить",
            callback_data=data
        ),
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="buy_subscription"
        )
    )

    return builder.as_markup()


def get_referral_keyboard(
    referral_code: str,
    referral_url: str,
    referrals_count: int,
    referrals_needed: int,
    has_bonus: bool
) -> InlineKeyboardMarkup:
    """
    Клавиатура реферальной программы.

    Args:
        referral_code: Реферальный код пользователя
        referral_url: Реферальная ссылка
        referrals_count: Количество активных рефералов
        referrals_needed: Сколько нужно для бонуса
        has_bonus: Есть ли доступный бонус

    Returns:
        InlineKeyboardMarkup с реферальной информацией
    """
    builder = InlineKeyboardBuilder()

    # Кнопка приглашения
    builder.row(
        InlineKeyboardButton(
            text="👥 Пригласить друга",
            url=f"https://t.me/share/url?url={referral_url}&text=Получи%20VPN%20со%20скидкой!%20Используй%20мой%20код:%20{referral_code}"
        )
    )

    # Кнопка активации бонуса если доступен
    if has_bonus:
        builder.row(
            InlineKeyboardButton(
                text="🎁 Активировать бесплатный месяц!",
                callback_data="activate_bonus"
            )
        )

    # Статистика рефералов
    if referrals_count > 0:
        builder.row(
            InlineKeyboardButton(
                text=f"📊 Мои рефералы ({referrals_count}/{referrals_needed})",
                callback_data="referral_stats"
            )
        )

    # Вернуться в меню
    builder.row(
        InlineKeyboardButton(
            text="🔙 Главное меню",
            callback_data="main_menu"
        )
    )

    return builder.as_markup()


def get_back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """
    Простая кнопка возврата в главное меню.

    Returns:
        InlineKeyboardMarkup с одной кнопкой
    """
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="🔙 Главное меню",
            callback_data="main_menu"
        )
    )

    return builder.as_markup()


def get_admin_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура администратора.

    Returns:
        InlineKeyboardMarkup с административными функциями
    """
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="📊 Статистика",
            callback_data="admin_stats"
        ),
        InlineKeyboardButton(
            text="👥 Пользователи",
            callback_data="admin_users"
        )
    )

    builder.row(
        InlineKeyboardButton(
            text="🔄 Sync Marzban",
            callback_data="admin_sync"
        ),
        InlineKeyboardButton(
            text="📢 Рассылка",
            callback_data="admin_broadcast"
        )
    )

    builder.row(
        InlineKeyboardButton(
            text="🔙 Выйти",
            callback_data="main_menu"
        )
    )

    return builder.as_markup()


def get_renew_subscription_keyboard(
    current_plan_id: Optional[str] = None
) -> InlineKeyboardMarkup:
    """
    Клавиатура продления подписки.

    Args:
        current_plan_id: Текущий тарифный план

    Returns:
        InlineKeyboardMarkup с вариантами продления
    """
    builder = InlineKeyboardBuilder()

    # Показываем текущий план и варианты продления
    for plan in SUBSCRIPTION_PLANS.values():
        # Если есть текущий план, показываем только те что лучше или равны
        if current_plan_id:
            current_plan = SUBSCRIPTION_PLANS.get(current_plan_id)
            if current_plan and plan.duration_days < current_plan.duration_days:
                continue

        button_text = f"{plan.name} — {plan.price_stars}⭐"

        builder.row(
            InlineKeyboardButton(
                text=button_text,
                callback_data=f"renew_{plan.plan_id}"
            )
        )

    builder.row(
        InlineKeyboardButton(
            text="🔙 Назад к профилю",
            callback_data="profile"
        )
    )

    return builder.as_markup()
