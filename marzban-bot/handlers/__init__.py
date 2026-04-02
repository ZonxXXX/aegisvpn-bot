"""
==============================================
  Handlers Package
==============================================
Пакет с обработчиками команд и callback'ов бота.
Содержит все роутеры для разных типов взаимодействий.
"""

from handlers.start import router as start_router
from handlers.profile import router as profile_router
from handlers.subscription import router as subscription_router
from handlers.referral import router as referral_router
from handlers.payment import router as payment_router
from handlers.admin import router as admin_router

# Экспортируем все роутеры для регистрации в диспетчере
__all__ = [
    "start_router",
    "profile_router",
    "subscription_router",
    "referral_router",
    "payment_router",
    "admin_router",
]
