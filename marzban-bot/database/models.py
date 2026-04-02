"""
==============================================
  Database Models
==============================================
Модели SQLAlchemy для хранения данных пользователей,
подписок, рефералов и платежей.
"""

import datetime
from typing import Optional, List
from sqlalchemy import (
    String, Integer, Boolean, DateTime, Float,
    ForeignKey, Text, JSON, func
)
from sqlalchemy.orm import (
    Mapped, mapped_column, relationship
)
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

from database.database import Base


class User(Base):
    """
    Модель пользователя Telegram.

    Attributes:
        id: Внутренний ID в базе данных
        telegram_id: Telegram ID пользователя
        username: Telegram username
        full_name: Полное имя пользователя
        created_at: Дата регистрации
        is_active: Активен ли пользователь
        marzban_username: Имя пользователя в Marzban (генерируется автоматически)
        free_months_earned: Количество заработанных бесплатных месяцев
        referral_code: Уникальный реферальный код пользователя
    """
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(
        Integer,
        unique=True,
        index=True,
        nullable=False,
        comment="Telegram ID пользователя"
    )
    username: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Telegram username"
    )
    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Полное имя пользователя"
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        comment="Дата регистрации"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        comment="Активен ли пользователь"
    )
    marzban_username: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        unique=True,
        comment="Username в панели Marzban"
    )
    free_months_earned: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Количество заработанных бесплатных месяцев"
    )
    referral_code: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Уникальный реферальный код"
    )

    # Связи с другими таблицами
    subscriptions: Mapped[List["Subscription"]] = relationship(
        "Subscription",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    referrals_made: Mapped[List["Referral"]] = relationship(
        "Referral",
        foreign_keys="Referral.referrer_id",
        back_populates="referrer",
        cascade="all, delete-orphan"
    )
    referrals_received: Mapped[List["Referral"]] = relationship(
        "Referral",
        foreign_keys="Referral.referred_id",
        back_populates="referred",
        cascade="all, delete-orphan"
    )
    payments: Mapped[List["Payment"]] = relationship(
        "Payment",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, telegram_id={self.telegram_id}, username='{self.username}')>"


class Subscription(Base):
    """
    Модель подписки пользователя.

    Attributes:
        id: Внутренний ID подписки
        user_id: ID пользователя (внешний ключ)
        plan_id: Идентификатор тарифного плана
        plan_name: Название тарифа (денормализация для быстрого доступа)
        started_at: Дата начала подписки
        expires_at: Дата окончания подписки
        data_limit_bytes: Лимит трафика в байтах
        data_used_bytes: Использовано трафика в байтах
        is_active: Активна ли подписка
        marzban_user_id: ID пользователя в Marzban
        proxies_enabled: Включенные протоколы (vless, ss, и т.д.)
    """
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    plan_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="ID тарифного плана"
    )
    plan_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Название тарифа"
    )
    started_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        comment="Дата начала подписки"
    )
    expires_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        nullable=False,
        comment="Дата окончания подписки"
    )
    data_limit_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Лимит трафика в байтах"
    )
    data_used_bytes: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Использовано трафика в байтах"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        comment="Активна ли подписка"
    )
    marzban_user_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Username в Marzban"
    )
    proxies_enabled: Mapped[str] = mapped_column(
        String(255),
        default="vless,shadowsocks",
        comment="Включенные протоколы"
    )

    # Связь с пользователем
    user: Mapped["User"] = relationship("User", back_populates="subscriptions")

    @property
    def data_limit_gb(self) -> float:
        """Лимит трафика в ГБ."""
        return self.data_limit_bytes / (1024 ** 3)

    @property
    def data_used_gb(self) -> float:
        """Использовано трафика в ГБ."""
        return self.data_used_bytes / (1024 ** 3)

    @property
    def data_remaining_gb(self) -> float:
        """Оставшийся трафик в ГБ."""
        remaining = self.data_limit_bytes - self.data_used_bytes
        return max(0, remaining) / (1024 ** 3)

    @property
    def is_expired(self) -> bool:
        """Проверка истечения срока подписки."""
        return datetime.datetime.now() > self.expires_at

    @property
    def days_remaining(self) -> int:
        """Количество оставшихся дней."""
        if self.is_expired:
            return 0
        delta = self.expires_at - datetime.datetime.now()
        return delta.days

    def __repr__(self) -> str:
        return f"<Subscription(id={self.id}, user_id={self.user_id}, plan='{self.plan_name}')>"


class Referral(Base):
    """
    Модель реферальной связи.

    Attributes:
        id: Внутренний ID записи
        referrer_id: ID пользователя, который пригласил
        referred_id: ID приглашенного пользователя
        created_at: Дата создания связи
        is_valid: Засчитана ли реферальная связь (приглашенный оплатил подписку)
        subscription_id: ID подписки, которая активировала реферал
    """
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    referrer_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    referred_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        comment="Дата создания реферальной связи"
    )
    is_valid: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        comment="Засчитан ли реферал (приглашенный оплатил подписку)"
    )
    subscription_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("subscriptions.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID подписки, активировавшей реферал"
    )

    # Связи
    referrer: Mapped["User"] = relationship(
        "User",
        foreign_keys=[referrer_id],
        back_populates="referrals_made"
    )
    referred: Mapped["User"] = relationship(
        "User",
        foreign_keys=[referred_id],
        back_populates="referrals_received"
    )
    subscription: Mapped[Optional["Subscription"]] = relationship(
        "Subscription",
        foreign_keys=[subscription_id]
    )

    def __repr__(self) -> str:
        return f"<Referral(id={self.id}, referrer={self.referrer_id}, referred={self.referred_id})>"


class Payment(Base):
    """
    Модель платежа.

    Attributes:
        id: Внутренний ID платежа
        user_id: ID пользователя
        amount: Сумма платежа
        currency: Валюта (RUB, USD, Stars)
        status: Статус платежа (pending, completed, failed, refunded)
        payment_provider: Провайдер платежа (stars, yookassa)
        provider_payment_id: ID платежа у провайдера
        plan_id: Оплаченный тарифный план
        created_at: Дата создания платежа
        completed_at: Дата завершения платежа
        metadata: Дополнительные данные (JSON)
    """
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    amount: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Сумма платежа"
    )
    currency: Mapped[str] = mapped_column(
        String(10),
        default="RUB",
        comment="Валюта платежа"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        comment="Статус: pending, completed, failed, refunded"
    )
    payment_provider: Mapped[str] = mapped_column(
        String(20),
        default="stars",
        comment="Провайдер: stars, yookassa"
    )
    provider_payment_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="ID платежа у провайдера"
    )
    plan_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Оплаченный тариф"
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        comment="Дата создания"
    )
    completed_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="Дата завершения"
    )
    metadata: Mapped[Optional[dict]] = mapped_column(
        SQLiteJSON,
        nullable=True,
        comment="Дополнительные данные"
    )

    # Связь с пользователем
    user: Mapped["User"] = relationship("User", back_populates="payments")

    def __repr__(self) -> str:
        return f"<Payment(id={self.id}, user_id={self.user_id}, amount={self.amount}, status='{self.status}')>"


class ReferralBonus(Base):
    """
    Модель бонуса за реферальную программу.

    Attributes:
        id: Внутренний ID бонуса
        user_id: ID пользователя, получившего бонус
        bonus_type: Тип бонуса (free_month, discount, etc.)
        amount: Количество бонусов (месяцев, процентов)
        is_used: Использован ли бонус
        earned_from_referral_id: ID реферала, от которого получен бонус
        created_at: Дата получения бонуса
        used_at: Дата использования бонуса
    """
    __tablename__ = "referral_bonuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    bonus_type: Mapped[str] = mapped_column(
        String(50),
        default="free_month",
        comment="Тип бонуса"
    )
    amount: Mapped[int] = mapped_column(
        Integer,
        default=1,
        comment="Количество бонусов"
    )
    is_used: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        comment="Использован ли бонус"
    )
    earned_from_referral_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("referrals.id", ondelete="SET NULL"),
        nullable=True,
        comment="ID реферала, от которого получен бонус"
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        comment="Дата получения"
    )
    used_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime,
        nullable=True,
        comment="Дата использования"
    )

    def __repr__(self) -> str:
        return f"<ReferralBonus(id={self.id}, user_id={self.user_id}, type='{self.bonus_type}', amount={self.amount})>"
