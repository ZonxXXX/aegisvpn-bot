# Marzban VPN Telegram Bot

Telegram-бот для управления подписками VPN через панель [Marzban](https://github.com/clickgum/marzbana). Позволяет клиентам покупать и продлевать подписки, копировать ссылки на подписку, а также приглашать друзей по реферальной программе.

## Возможности

- 📊 **Профиль пользователя** — просмотр остатка трафика, даты окончания подписки, копирование ссылки на подписку
- 🛒 **Покупка подписок** — выбор тарифного плана и оплата через Telegram Stars
- 💳 **Продление подписки** — добавление дней и трафика к существующей подписке
- 👥 **Реферальная программа** — за 3 рефералов, оплативших подписку от 1 месяца, начисляется 1 бесплатный месяц
- 🔧 **Административная панель** — статистика, управление пользователями, проверка связи с Marzban
- 💰 **Оплата через Telegram Stars** — быстрая и удобная оплата внутри Telegram

## Требования

- Python 3.10+
- Установленная панель [Marzban](https://github.com/clickgum/marzbana)
- Telegram бот (получить токен у [@BotFather](https://t.me/BotFather))

## Установка

### 1. Клонирование и настройка виртуального окружения

```bash
# Клонируйте репозиторий
cd /opt
git clone https://github.com/your-repo/marzban-bot.git
cd marzban-bot

# Создайте виртуальное окружение
python3 -m venv venv
source venv/bin/activate

# Установите зависимости
pip install -r requirements.txt
```

### 2. Настройка переменных окружения

```bash
cp .env.example .env
nano .env
```

Заполните следующие параметры:

```env
# Токен бота от @BotFather
BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz

# URL вашей панели Marzban
MARZBAN_URL=http://localhost:8000

# Логин и пароль администратора Marzban
MARZBAN_USERNAME=admin
MARZBAN_PASSWORD=your_marzan_password

# Реферальная программа
REFERRAL_TARGET=3
MIN_REFERRAL_TIER=1_month_100gb
FREE_MONTH_DAYS=30

# ID администраторов бота (через запятую)
ADMIN_IDS=123456789,987654321

# Режим отладки
DEBUG=False
```

### 3. Запуск

```bash
# Активируйте виртуальное окружение
source venv/bin/activate

# Запустите бота
python main.py
```

### 4. Systemd сервис (опционально)

Создайте файл `/etc/systemd/system/marzban-bot.service`:

```ini
[Unit]
Description=Marzban VPN Telegram Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/marzban-bot
ExecStart=/opt/marzban-bot/venv/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Активируйте и запустите:

```bash
systemctl daemon-reload
systemctl enable marzban-bot
systemctl start marzban-bot
```

## Структура проекта

```
marzban-bot/
├── .env.example          # Пример переменных окружения
├── .env                   # Файл с реальными переменными (не коммитится)
├── requirements.txt       # Python зависимости
├── main.py               # Точка входа, запуск бота
├── config.py             # Конфигурация и тарифные планы
├── database/
│   ├── database.py       # Настройка SQLAlchemy
│   └── models.py         # Модели (User, Subscription, Referral, etc.)
├── api/
│   └── marzban.py        # Клиент для API Marzban
├── handlers/
│   ├── start.py          # Команда /start, регистрация
│   ├── profile.py        # Профиль пользователя
│   ├── subscription.py   # Покупка/продление подписок
│   ├── referral.py       # Реферальная программа
│   ├── payment.py        # Обработка платежей
│   ├── admin.py          # Администрирование
│   └── help.py           # Справка
├── keyboards/
│   └── inline.py         # Inline-клавиатуры
└── texts/
    └── messages.py       # Тексты сообщений
```

## API Marzban

Бот взаимодействует с API Marzban для:

- `POST /api/admin/token` — авторизация и получение JWT токена
- `GET /api/users` — список пользователей
- `POST /api/user` — создание нового пользователя
- `GET /api/user/{username}` — получение данных пользователя
- `PUT /api/user/{username}` — обновление данных (продление)
- `DELETE /api/user/{username}` — удаление пользователя

Подробнее о API: http://YOUR_MARZBAN_IP:PORT/docs

## Тарифные планы

Настройки тарифов находятся в файле `config.py`:

```python
SUBSCRIPTION_PLANS = {
    "1_month_100gb": SubscriptionPlan(
        plan_id="1_month_100gb",
        name="🌟 1 Месяц / 100 ГБ",
        duration_days=30,
        data_limit_gb=100,
        price_stars=100,
        price_rub=149.0,
        proxies=["vless", "shadowsocks"]
    ),
    # ... другие планы
}
```

## Реферальная программа

1. Каждый пользователь получает уникальный реферальный код
2. При регистрации нового пользователя по ссылке `?start=REFCODE` создаётся реферальная связь
3. Когда реферал оплачивает подписку от 1 месяца, реферальная связь становится валидной
4. При достижении 3 валидных рефералов, реферер получает 1 бесплатный месяц
5. Бесплатные месяцы можно активировать на любой тариф

## Команды бота

| Команда | Описание |
|---------|----------|
| `/start` | Начало работы, регистрация |
| `/menu` | Главное меню |
| `/admin` | Панель администратора (только для админов) |
| `/stats` | Быстрая статистика (только для админов) |
| `/user <id>` | Информация о пользователе (только для админов) |
| `/grant_bonus <id> [count]` | Выдать бонусы (только для админов) |

## Безопасность

- Все конфиденциальные данные хранятся в `.env` файле
- Токен бота и пароли не коммитятся в git
- Используется SQLAlchemy с параметризованными запросами
- Telegram ID используется как основной идентификатор

## Устранение неполадок

### Бот не подключается к Marzban
```bash
# Проверьте что Marzban запущена
curl http://localhost:8000/api/status

# Проверьте правильность credentials
cat .env | grep MARZBAN
```

### Ошибка базы данных
```bash
# Удалите старую БД и создайте заново
rm marzban_bot.db
python main.py
```

### Telegram Stars не работают
- Убедитесь что бот имеет право на приём платежей
- Проверьте что `PAYMENT_PROVIDER=stars` в `.env`

## Лицензия

MIT License

## Автор

Разработано с ❤️ для VPN-сообщества
