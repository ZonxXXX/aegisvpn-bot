"""
==============================================
  Bot Messages
==============================================
Тексты всех сообщений бота.
Используйте f-строками для подстановки переменных.
"""

from typing import Optional

# ===============================
# Welcome & General Messages
# ===============================

WELCOME_MESSAGE = """
👋 <b>Добро пожаловать в VPN Bot!</b>

Здесь вы можете:
• 📊 Управлять своей подпиской
• 🛒 Покупать VPN доступ
• 👥 Приглашать друзей и получать бонусы

Выберите действие в меню ниже.
"""

HELP_MESSAGE = """
📖 <b>Руководство по боту</b>

<b>Как начать:</b>
1. Нажмите «Купить подписку»
2. Выберите тарифный план
3. Оплатите любым удобным способом
4. Получите ссылку на подписку в профиле

<b>Как работают рефералы:</b>
• Делитесь своим реферальным кодом
• Когда друг оплатит подписку от 1 месяца — вы получите бонус
• За 3 рефералов — бесплатный месяц!

<b>Поддержка:</b>
Если у вас есть вопросы, напишите @support_username
"""

# ===============================
# Profile Messages
# ===============================

def get_profile_message(
    username: str,
    subscription_status: str,
    traffic_remaining_gb: float,
    days_remaining: int,
    subscription_url: Optional[str] = None,
    current_plan: Optional[str] = None,
    data_used_gb: float = 0,
    data_limit_gb: float = 0,
    free_months: int = 0
) -> str:
    """
    Формирует сообщение профиля.

    Args:
        username: Имя пользователя
        subscription_status: Статус подписки
        traffic_remaining_gb: Оставшийся трафик в ГБ
        days_remaining: Оставшиеся дни
        subscription_url: URL подписки
        current_plan: Название текущего тарифа
        data_used_gb: Использовано трафика
        data_limit_gb: Общий лимит
        free_months: Бесплатных месяцев

    Returns:
        Отформатированное сообщение профиля
    """
    # Эмодзи статуса
    if subscription_status == "active":
        status_emoji = "✅"
        status_text = "Активна"
    elif subscription_status == "expired":
        status_emoji = "❌"
        status_text = "Истекла"
    else:
        status_emoji = "⏳"
        status_text = "Нет подписки"

    # Формируем базовый профиль
    message = f"""
👤 <b>Профиль пользователя</b>

<b>ID:</b> {username}
<b>Статус:</b> {status_emoji} {status_text}
"""

    # Если есть подписка
    if current_plan:
        # Прогресс-бар трафика
        if data_limit_gb > 0:
            used_percent = min(100, (data_used_gb / data_limit_gb) * 100)
            remaining_percent = 100 - used_percent

            # Простой текстовый прогресс
            filled = "█" * int(used_percent / 10)
            empty = "░" * (10 - int(used_percent / 10))
            progress_bar = f"[{filled}{empty}]"

            traffic_info = f"""
<b>Тариф:</b> {current_plan}

<b>📊 Трафик:</b>
{progress_bar} {used_percent:.1f}%
Использовано: {data_used_gb:.1f} ГБ / {data_limit_gb:.0f} ГБ
Осталось: {traffic_remaining_gb:.1f} ГБ
"""
        else:
            traffic_info = ""

        # Информация о сроке
        if days_remaining > 0:
            days_info = f"""
<b>📅 Срок действия:</b>
Осталось дней: <b>{days_remaining}</b>
"""
        else:
            days_info = f"""
<b>📅 Срок действия:</b>
⚠️ Подписка истекла!
"""

        message += traffic_info + days_info

    # Бонусы
    if free_months > 0:
        message += f"""
<b>🎁 Бесплатные месяцы:</b> {free_months}
"""

    # Реферальная информация
    if subscription_url:
        message += f"""
<b>📋 Подписка:</b>
Используйте кнопку ниже для копирования ссылки на подписку.
"""

    return message


NO_SUBSCRIPTION_MESSAGE = """
👤 <b>Профиль</b>

<b>Статус:</b> ⏳ Нет активной подписки

У вас пока нет активной подписки VPN.
Нажмите кнопку ниже, чтобы приобрести её!
"""

# ===============================
# Subscription & Payment Messages
# ===============================

REFERRAL_MESSAGE = """
🎁 <b>Реферальная программа</b>

<b>Как это работает:</b>
1. Поделитесь своим реферальным кодом с друзьями
2. Когда друг оплатит подписку от 1 месяца — он получит скидку!
3. За каждых 3 рефералов вы получаете <b>1 бесплатный месяц</b>

<b>Ваш реферальный код:</b>
<code>{referral_code}</code>

<b>Ваша реферальная ссылка:</b>
{referral_url}

<b>Прогресс:</b>
👥 Рефералов: <b>{referrals_count}</b> / <b>{referrals_needed}</b>

{bounty_info}
"""

def get_bounty_info_message(referrals_needed: int, referrals_count: int) -> str:
    """Формирует информацию о бонусе."""
    remaining = referrals_needed - referrals_count
    if remaining <= 0:
        return "🎉 <b>Поздравляем! Вы можете активировать бесплатный месяц!</b>"
    else:
        return f"До бесплатного месяца осталось: <b>{remaining}</b> рефералов"


PAYMENT_MESSAGE = """
🛒 <b>Оформление подписки</b>

<b>Выбранный тариф:</b> {plan_name}
<b>Длительность:</b> {duration_days} дней
<b>Лимит трафика:</b> {data_limit_gb} ГБ

<b>💰 Цена:</b>
⭐ {price_stars} Stars
💳 {price_rub} ₽ (карта)

<b>Выберите способ оплаты:</b>
"""

SUCCESS_PAYMENT_MESSAGE = """
✅ <b>Оплата прошла успешно!</b>

<b>Детали:</b>
• Тариф: {plan_name}
• Оплачено: {amount} {currency}
• Дата: {date}

<b>📋 Что дальше:</b>
Ваша подписка активирована! Перейдите в профиль, чтобы скопировать ссылку на подписку.

⚠️ <i>Не забудьте продлить подписку до окончания срока!</i>
"""

BONUS_ACTIVATED_MESSAGE = """
🎉 <b>Бесплатный месяц активирован!</b>

Ваш бонус добавлен к новой подписке.
Срок действия продлён на {days} дней!

<b>💡 Совет:</b>
Приглашайте друзей, чтобы получать ещё больше бонусов!
"""

# ===============================
# Error Messages
# ===============================

ERROR_MESSAGE = """
❌ <b>Произошла ошибка</b>

{error_message}

Попробуйте повторить действие или обратитесь в поддержку @support_username.
"""

SUBSCRIPTION_EXPIRED_MESSAGE = """
⚠️ <b>Подписка истекла!</b>

К сожалению, срок вашей подписки закончился.
Для продолжения использования VPN, пожалуйста, продлите подписку.
"""

TRAFFIC_LIMIT_REACHED_MESSAGE = """
⚠️ <b>Лимит трафика исчерпан!</b>

Вы использовали весь свой трафик на этот месяц.
Вы можете:
• Купить дополнительный трафик
• Дождаться сброса лимита при продлении
"""

# ===============================
# Admin Messages
# ===============================

ADMIN_STATS_MESSAGE = """
📊 <b>Статистика бота</b>

<b>Пользователей:</b> {total_users}
<b>Активных подписок:</b> {active_subs}
<b>Рефералов:</b> {total_referrals}
<b>Платежей:</b> {total_payments}

<b>💰 Доход:</b>
За месяц: {monthly_revenue} ₽
За всё время: {total_revenue} ₽
"""
