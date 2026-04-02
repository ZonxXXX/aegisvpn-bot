"""
==============================================
  Payment Handler
==============================================
Обработчик платежей через Telegram Stars и YooKassa.
Интеграция с платёжными системами.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from aiogram import Router, F
from aiogram.types import (
    Message, CallbackQuery, PreCheckoutQuery,
    SuccessfulPayment, LabeledPrice
)
from aiogram.enums import ParseMode, ContentType
from aiogram.filters import Text

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import async_session_maker
from database.models import User, Subscription, Payment
from keyboards.inline import get_back_to_menu_keyboard
from texts.messages import (
    PAYMENT_MESSAGE,
    SUCCESS_PAYMENT_MESSAGE,
    ERROR_MESSAGE
)
from api.marzban import MarzbanAPI, MarzbanAPIError
from handlers.referral import validate_referral_on_payment
from config import settings, SUBSCRIPTION_PLANS, get_plan_by_id

logger = logging.getLogger(__name__)

router = Router()

# Статья для Telegram Stars (виртуальный товар)
# Telegram Stars - это внутренняя валюта Telegram для покупок в ботах
INVOICE_TITLE = "VPN Подписка"
INVOICE_DESCRIPTION = "Оплата VPN подписки на {duration} дней ({traffic} ГБ)"


def format_price(amount: int) -> str:
    """
    Форматирует цену для отображения.

    Args:
        amount: Цена в Stars

    Returns:
        Отформатированная строка цены
    """
    return f"{amount}"


async def create_subscription_in_marzban(
    user: User,
    plan_id: str,
    session: AsyncSession
) -> str:
    """
    Создаёт подписку в панели Marzban.

    Args:
        user: Пользователь
        plan_id: ID тарифного плана
        session: Сессия БД

    Returns:
        URL подписки
    """
    plan = get_plan_by_id(plan_id)
    if not plan:
        raise ValueError(f"План {plan_id} не найден")

    # Генерируем username для Marzban
    marzban_username = f"tg_{user.telegram_id}"

    # Вычисляем время истечения
    expire_timestamp = int((datetime.now() + timedelta(days=plan.duration_days)).timestamp())

    async with MarzbanAPI() as api:
        # Пытаемся получить существующего пользователя
        try:
            existing_user = await api.get_user(marzban_username)

            # Если пользователь существует, обновляем данные
            # Продлеваем от текущей даты или добавляем к существующей
            current_expire = existing_user.get("expiry_time", 0)
            if current_expire <= datetime.now().timestamp():
                # Подписка истекла, начинаем с нуля
                new_expire = expire_timestamp
            else:
                # Добавляем к текущему сроку
                new_expire = current_expire + (plan.duration_days * 86400)

            await api.update_user(
                username=marzban_username,
                expire=int(new_expire),
                data_limit=plan.data_limit_gb * (1024 ** 3),
                enable=True
            )

            # Получаем обновлённые данные
            updated_user = await api.get_user(marzban_username)
            subscription_url = updated_user.get("subscription_url", "")

        except MarzbanAPIError as e:
            if e.status_code == 404:
                # Создаём нового пользователя
                await api.create_user(
                    username=marzban_username,
                    data_limit=plan.data_limit_gb * (1024 ** 3),
                    expire=expire_timestamp,
                    proxies=plan.proxies,
                    enable=True
                )

                # Получаем данные созданного пользователя
                new_user = await api.get_user(marzban_username)
                subscription_url = new_user.get("subscription_url", "")
            else:
                raise

    # Сохраняем username в БД
    user.marzban_username = marzban_username

    # Создаём запись о подписке
    subscription = Subscription(
        user_id=user.id,
        plan_id=plan_id,
        plan_name=plan.name,
        data_limit_bytes=int(plan.data_limit_gb * (1024 ** 3)),
        expires_at=datetime.fromtimestamp(expire_timestamp),
        marzban_username=marzban_username,
        proxies_enabled=",".join(plan.proxies)
    )
    session.add(subscription)

    # Если это продление - обновляем существующую подписку
    existing_sub = await session.execute(
        select(Subscription)
        .where(Subscription.user_id == user.id)
        .where(Subscription.is_active == True)
    )
    old_sub = existing_sub.scalar_one_or_none()
    if old_sub:
        old_sub.is_active = False

    return subscription_url


async def extend_subscription_in_marzban(
    user: User,
    plan_id: str,
    session: AsyncSession
) -> None:
    """
    Продлевает существующую подписку в Marzban.

    Args:
        user: Пользователь
        plan_id: ID нового тарифного плана
        session: Сессия БД
    """
    plan = get_plan_by_id(plan_id)
    if not plan:
        raise ValueError(f"План {plan_id} не найден")

    if not user.marzban_username:
        # Если нет Marzban username, создаём новую подписку
        await create_subscription_in_marzban(user, plan_id, session)
        return

    async with MarzbanAPI() as api:
        # Получаем текущего пользователя
        current = await api.get_user(user.marzban_username)

        # Вычисляем новый срок
        current_expire = current.get("expiry_time", 0)
        current_limit = current.get("data_limit", 0)

        if current_expire <= datetime.now().timestamp():
            new_expire = int((datetime.now() + timedelta(days=plan.duration_days)).timestamp())
        else:
            new_expire = current_expire + (plan.duration_days * 86400)

        new_limit = max(current_limit, int(plan.data_limit_gb * (1024 ** 3)))

        await api.update_user(
            username=user.marzban_username,
            expire=int(new_expire),
            data_limit=new_limit,
            enable=True
        )

    # Обновляем запись о подписке
    existing_sub = await session.execute(
        select(Subscription)
        .where(Subscription.user_id == user.id)
        .where(Subscription.is_active == True)
    )
    old_sub = existing_sub.scalar_one_or_none()

    if old_sub:
        old_sub.is_active = False
        old_sub.data_limit_bytes = new_limit
        old_sub.expires_at = datetime.fromtimestamp(new_expire)
    else:
        # Создаём новую запись
        subscription = Subscription(
            user_id=user.id,
            plan_id=plan_id,
            plan_name=plan.name,
            data_limit_bytes=int(plan.data_limit_gb * (1024 ** 3)),
            expires_at=datetime.fromtimestamp(new_expire),
            marzban_username=user.marzban_username,
            proxies_enabled=",".join(plan.proxies)
        )
        session.add(subscription)


@router.callback_query(F.data.startswith("pay_stars_"))
async def callback_pay_stars(callback: CallbackQuery):
    """
    Инициация оплаты через Telegram Stars.
    """
    plan_id = callback.data.replace("pay_stars_", "")

    # Проверяем формат плана (renew или обычный)
    is_renew = plan_id.startswith("renew_")
    if is_renew:
        actual_plan_id = plan_id.replace("renew_", "")
    else:
        actual_plan_id = plan_id

    plan = get_plan_by_id(actual_plan_id)
    if not plan:
        await callback.answer("❌ Тариф не найден", show_alert=True)
        return

    # Проверяем что Stars включены
    if settings.payment_provider != "stars":
        await callback.answer(
            "❌ Оплата Stars временно недоступна",
            show_alert=True
        )
        return

    telegram_id = callback.from_user.id

    async with async_session_maker() as session:
        user_result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = user_result.scalar_one_or_none()

        if not user:
            await callback.answer("❌ Сначала зарегистрируйтесь: /start", show_alert=True)
            return

        # Создаём invoice для Telegram Stars
        # Stars - виртуальная валюта Telegram, 1 Star = 1 единица
        prices = [LabeledPrice(label=plan.name, amount=plan.price_stars)]

        try:
            await callback.message.edit_text(
                f"⏳ <b>Подготовка платежа...</b>\n\n"
                f"Тариф: {plan.name}\n"
                f"К оплате: {plan.price_stars} ⭐",
                parse_mode=ParseMode.HTML
            )

            await callback.bot.send_invoice(
                chat_id=telegram_id,
                title=INVOICE_TITLE.format(duration=plan.duration_days, traffic=int(plan.data_limit_gb)),
                description=INVOICE_DESCRIPTION.format(
                    duration=plan.duration_days,
                    traffic=int(plan.data_limit_gb)
                ),
                payload=f"plan_{plan_id}",  # Уникальный payload для идентификации платежа
                provider_token="",  # Для Stars оставляем пустым
                currency="XTR",  # XTR = Telegram Stars
                prices=prices,
                start_parameter=f"pay_{plan_id}"
            )

        except Exception as e:
            logger.error(f"Ошибка создания invoice: {e}")
            await callback.message.edit_text(
                "❌ Произошла ошибка при создании платежа. Попробуйте позже.",
                parse_mode=ParseMode.HTML,
                reply_markup=get_back_to_menu_keyboard()
            )

    await callback.answer()


@router.pre_checkout_query(F.invoice_payload.startswith("plan_"))
async def process_pre_checkout(pre_checkout: PreCheckoutQuery):
    """
    Обработчик предварительной проверки платежа.
    """
    # Подтверждаем возможность оплаты
    await pre_checkout.bot.answer_pre_checkout_query(
        pre_checkout.id,
        ok=True
    )


@router.message(F.successful_payment)
async def message_successful_payment(message: Message):
    """
    Обработчик успешного платежа через Stars.
    """
    payment = message.successful_payment
    payload = payment.invoice_payload  # plan_{plan_id}

    if not payload.startswith("plan_"):
        logger.error(f"Неизвестный payload: {payload}")
        return

    plan_id = payload.replace("plan_", "")

    # Проверяем формат (renew или обычный)
    is_renew = plan_id.startswith("renew_")
    if is_renew:
        actual_plan_id = plan_id.replace("renew_", "")
    else:
        actual_plan_id = plan_id
        is_renew = False

    plan = get_plan_by_id(actual_plan_id)
    if not plan:
        await message.answer("❌ Тариф не найден", parse_mode=ParseMode.HTML)
        return

    telegram_id = message.from_user.id

    async with async_session_maker() as session:
        # Получаем пользователя
        user_result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = user_result.scalar_one_or_none()

        if not user:
            await message.answer("❌ Пользователь не найден", parse_mode=ParseMode.HTML)
            return

        try:
            # Создаём/продлеваем подписку в Marzban
            if is_renew:
                await extend_subscription_in_marzban(user, actual_plan_id, session)
            else:
                await create_subscription_in_marzban(user, actual_plan_id, session)

            # Создаём запись о платеже
            payment_record = Payment(
                user_id=user.id,
                amount=plan.price_stars,
                currency="XTR",
                status="completed",
                payment_provider="stars",
                provider_payment_id=payment.provider_payment_charge_id,
                plan_id=actual_plan_id
            )
            session.add(payment_record)

            await session.commit()

            # Обрабатываем реферальную программу
            await validate_referral_on_payment(user, actual_plan_id, session)

            success_message = SUCCESS_PAYMENT_MESSAGE.format(
                plan_name=plan.name,
                amount=plan.price_stars,
                currency="⭐",
                date=datetime.now().strftime("%d.%m.%Y %H:%M")
            )

            await message.answer(
                success_message,
                parse_mode=ParseMode.HTML,
                reply_markup=get_back_to_menu_keyboard()
            )

            logger.info(f"Платёж обработан: user={telegram_id}, plan={actual_plan_id}, amount={plan.price_stars}⭐")

        except Exception as e:
            logger.error(f"Ошибка обработки платежа: {e}")
            await message.answer(
                ERROR_MESSAGE.format(error_message="Ошибка активации подписки. Обратитесь в поддержку."),
                parse_mode=ParseMode.HTML,
                reply_markup=get_back_to_menu_keyboard()
            )


@router.callback_query(F.data.startswith("pay_yookassa_"))
async def callback_pay_yookassa(callback: CallbackQuery):
    """
    Обработчик оплаты через YooKassa (заглушка).
    """
    plan_id = callback.data.replace("pay_yookassa_", "")

    is_renew = plan_id.startswith("renew_")
    if is_renew:
        actual_plan_id = plan_id.replace("renew_", "")
    else:
        actual_plan_id = plan_id

    plan = get_plan_by_id(actual_plan_id)
    if not plan:
        await callback.answer("❌ Тариф не найден", show_alert=True)
        return

    # Проверяем что YooKassa настроена
    if not settings.yookassa_shop_id or not settings.yookassa_secret_key:
        await callback.answer(
            "❌ Оплата картой временно недоступна. Используйте оплату Stars.",
            show_alert=True
        )
        return

    # Заглушка для YooKassa - требует дополнительной реализации
    # TODO: Реализовать полноценную интеграцию с YooKassa
    await callback.answer(
        "❌ Оплата картой временно недоступна. Используйте оплату Stars.",
        show_alert=True
    )


# ===============================
# Заглушка для process_payment
# ===============================

async def process_payment(
    user: User,
    plan_id: str,
    payment_method: str,
    amount: float,
    session: AsyncSession
) -> bool:
    """
    Заглушка для обработки платежа.
    Вызывается после успешной транзакции для активации подписки.

    Args:
        user: Пользователь
        plan_id: ID тарифного плана
        payment_method: Метод оплаты (stars, yookassa, etc.)
        amount: Сумма платежа
        session: Сессия БД

    Returns:
        True если платёж успешно обработан
    """
    try:
        # Определяем тип операции (покупка или продление)
        existing_sub = await session.execute(
            select(Subscription)
            .where(Subscription.user_id == user.id)
            .where(Subscription.is_active == True)
        )
        is_renew = existing_sub.scalar_one_or_none() is not None

        # Создаём или продлеваем подписку
        if is_renew:
            await extend_subscription_in_marzban(user, plan_id, session)
        else:
            await create_subscription_in_marzban(user, plan_id, session)

        # Создаём запись о платеже
        payment = Payment(
            user_id=user.id,
            amount=amount,
            currency="RUB" if payment_method == "yookassa" else "XTR",
            status="completed",
            payment_provider=payment_method,
            plan_id=plan_id
        )
        session.add(payment)

        # Обрабатываем реферальную программу
        await validate_referral_on_payment(user, plan_id, session)

        await session.commit()

        logger.info(f"Платёж обработан: user={user.telegram_id}, plan={plan_id}, method={payment_method}")
        return True

    except Exception as e:
        logger.error(f"Ошибка обработки платежа: {e}")
        await session.rollback()
        return False
