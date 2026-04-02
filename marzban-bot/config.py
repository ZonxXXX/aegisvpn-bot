"""
==============================================
  Marzban Telegram Bot - Configuration
==============================================
Модуль конфигурации бота. Загружает настройки из переменных окружения
и предоставляет централизованный доступ к конфигурации.
"""

import os
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

# Загрузка переменных окружения из .env файла
# Ищем .env в текущей директории и родительских директориях
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
elif Path.cwd().parent / ".env":
    load_dotenv(Path.cwd().parent / ".env")


@dataclass
class SubscriptionPlan:
    """
    Структура тарифного плана подписки.

    Attributes:
        plan_id: Уникальный идентификатор плана
        name: Название плана (отображается пользователю)
        duration_days: Длительность подписки в днях
        data_limit_gb: Лимит трафика в гигабайтах
        price_stars: Цена в Telegram Stars
        price_rub: Цена в рублях (для YooKassa)
        proxies: Типы прокси для создания (vless, shadowsocks и т.д.)
    """
    plan_id: str
    name: str
    duration_days: int
    data_limit_gb: int
    price_stars: int
    price_rub: float
    proxies: List[str]  # Типы прокси: ["vless", "ss", "trojan", "shadowsocks"]


class Settings(BaseSettings):
    """
    Главный класс настроек бота.
    Загружает все переменные из .env файла с валидацией типов.
    """

    # ===============================
    # Telegram Bot Configuration
    # ===============================
    bot_token: str = Field(..., description="Токен Telegram бота от @BotFather")

    # ===============================
    # Marzban API Configuration
    # ===============================
    marzban_url: str = Field(
        default="http://localhost:8000",
        description="URL панели Marzban"
    )
    marzban_username: str = Field(
        default="admin",
        description="Логин администратора Marzban"
    )
    marzban_password: str = Field(
        ...,
        description="Пароль администратора Marzban"
    )

    # ===============================
    # Database Configuration
    # ===============================
    database_url: str = Field(
        default="sqlite+aiosqlite:///./marzban_bot.db",
        description="URL подключения к базе данных"
    )

    # ===============================
    # Referral System
    # ===============================
    referral_target: int = Field(
        default=3,
        description="Количество рефералов для получения бесплатного месяца"
    )
    min_referral_tier: str = Field(
        default="1_month_100gb",
        description="Минимальный тариф для засчитывания реферала"
    )
    free_month_days: int = Field(
        default=30,
        description="Количество дней в бесплатном месяце"
    )

    # ===============================
    # Payment Configuration
    # ===============================
    payment_provider: str = Field(
        default="stars",
        description="Провайдер платежей: 'stars' или 'yookassa'"
    )
    yookassa_shop_id: Optional[str] = Field(
        default=None,
        description="ID магазина YooKassa"
    )
    yookassa_secret_key: Optional[str] = Field(
        default=None,
        description="Секретный ключ YooKassa"
    )

    # ===============================
    # Admin Configuration
    # ===============================
    admin_ids: str = Field(
        default="",
        description="ID администраторов бота (через запятую)"
    )

    # ===============================
    # General Settings
    # ===============================
    debug: bool = Field(
        default=False,
        description="Режим отладки"
    )
    bot_username: str = Field(
        default="",
        description="Username бота (без @)"
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# Глобальный экземпляр настроек
settings = Settings()


# ===============================
# Тарифные планы подписки
# ===============================
# Можно редактировать эти планы или загружать из базы данных/конфига

SUBSCRIPTION_PLANS: dict[str, SubscriptionPlan] = {
    "1_month_100gb": SubscriptionPlan(
        plan_id="1_month_100gb",
        name="🌟 1 Месяц / 100 ГБ",
        duration_days=30,
        data_limit_gb=100,
        price_stars=100,
        price_rub=149.0,
        proxies=["vless", "shadowsocks"]
    ),
    "1_month_200gb": SubscriptionPlan(
        plan_id="1_month_200gb",
        name="⭐ 1 Месяц / 200 ГБ",
        duration_days=30,
        data_limit_gb=200,
        price_stars=180,
        price_rub=249.0,
        proxies=["vless", "shadowsocks"]
    ),
    "3_month_300gb": SubscriptionPlan(
        plan_id="3_month_300gb",
        name="🔥 3 Месяца / 300 ГБ",
        duration_days=90,
        data_limit_gb=300,
        price_stars=270,
        price_rub=399.0,
        proxies=["vless", "shadowsocks"]
    ),
    "6_month_500gb": SubscriptionPlan(
        plan_id="6_month_500gb",
        name="💎 6 Месяцев / 500 ГБ",
        duration_days=180,
        data_limit_gb=500,
        price_stars=500,
        price_rub=699.0,
        proxies=["vless", "shadowsocks", "trojan"]
    ),
    "12_month_1000gb": SubscriptionPlan(
        plan_id="12_month_1000gb",
        name="👑 12 Месяцев / 1 ТБ",
        duration_days=365,
        data_limit_gb=1000,
        price_stars=900,
        price_rub=999.0,
        proxies=["vless", "shadowsocks", "trojan", "wireguard"]
    ),
}


def get_admin_ids() -> List[int]:
    """
    Получает список ID администраторов из настроек.

    Returns:
        Список целочисленных ID администраторов
    """
    if not settings.admin_ids:
        return []
    return [int(id_str.strip()) for id_str in settings.admin_ids.split(",") if id_str.strip()]


def is_admin(user_id: int) -> bool:
    """
    Проверяет, является ли пользователь администратором.

    Args:
        user_id: Telegram ID пользователя

    Returns:
        True если пользователь админ, False в противном случае
    """
    return user_id in get_admin_ids()


def get_plan_by_id(plan_id: str) -> Optional[SubscriptionPlan]:
    """
    Получает тарифный план по его ID.

    Args:
        plan_id: Идентификатор тарифного плана

    Returns:
        Объект SubscriptionPlan или None если план не найден
    """
    return SUBSCRIPTION_PLANS.get(plan_id)
