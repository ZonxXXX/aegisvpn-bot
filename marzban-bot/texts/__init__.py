"""
==============================================
  Texts Package
==============================================
Пакет с текстами и сообщениями бота.
Централизованное хранение всех текстов для локализации.
"""

from texts.messages import (
    WELCOME_MESSAGE,
    HELP_MESSAGE,
    PROFILE_MESSAGE,
    NO_SUBSCRIPTION_MESSAGE,
    REFERRAL_MESSAGE,
    PAYMENT_MESSAGE,
    SUCCESS_PAYMENT_MESSAGE,
    BONUS_ACTIVATED_MESSAGE,
    ERROR_MESSAGE,
)

__all__ = [
    "WELCOME_MESSAGE",
    "HELP_MESSAGE",
    "PROFILE_MESSAGE",
    "NO_SUBSCRIPTION_MESSAGE",
    "REFERRAL_MESSAGE",
    "PAYMENT_MESSAGE",
    "SUCCESS_PAYMENT_MESSAGE",
    "BONUS_ACTIVATED_MESSAGE",
    "ERROR_MESSAGE",
]
