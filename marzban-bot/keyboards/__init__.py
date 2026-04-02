"""
==============================================
  Keyboards Package
==============================================
Пакет с клавиатурами бота.
Содержит inline клавиатуры для всех UI элементов.
"""

from keyboards.inline import (
    get_main_menu_keyboard,
    get_profile_keyboard,
    get_subscription_plans_keyboard,
    get_back_to_menu_keyboard,
    get_payment_keyboard,
    get_referral_keyboard,
    get_confirm_keyboard,
)

__all__ = [
    "get_main_menu_keyboard",
    "get_profile_keyboard",
    "get_subscription_plans_keyboard",
    "get_back_to_menu_keyboard",
    "get_payment_keyboard",
    "get_referral_keyboard",
    "get_confirm_keyboard",
]
