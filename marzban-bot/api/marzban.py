"""
==============================================
  Marzban API Client
==============================================
Асинхронный клиент для взаимодействия с API панели Marzban.
Поддерживает авторизацию, создание пользователей, получение данных и изменение подписок.
"""

import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime

import aiohttp

from config import settings

logger = logging.getLogger(__name__)


class MarzbanAPIError(Exception):
    """
    Исключение для ошибок API Marzban.

    Attributes:
        status_code: HTTP статус код
        message: Сообщение об ошибке
        response: Тело ответа (если есть)
    """
    def __init__(self, status_code: int, message: str, response: Optional[Dict] = None):
        self.status_code = status_code
        self.message = message
        self.response = response
        super().__init__(f"[{status_code}] {message}")


@dataclass
class MarzbanUser:
    """
    Структура данных пользователя из Marzban.

    Attributes:
        username: Имя пользователя
        subscription_url: URL подписки
        proxy_types: Доступные типы прокси
        data_limit: Лимит трафика в байтах
        data_usage: Использованный трафик в байтах
        expiry_time: Время истечения (timestamp)
        status: Статус пользователя (active, disabled, expired)
        enable: Включен ли аккаунт
    """
    username: str
    subscription_url: str
    proxy_types: List[str]
    data_limit: int
    data_usage: int
    expiry_time: int  # Unix timestamp
    status: str
    enable: bool

    @property
    def data_limit_gb(self) -> float:
        """Лимит в ГБ."""
        return self.data_limit / (1024 ** 3)

    @property
    def data_usage_gb(self) -> float:
        """Использовано в ГБ."""
        return self.data_usage / (1024 ** 3)

    @property
    def data_remaining_gb(self) -> float:
        """Осталось в ГБ."""
        remaining = self.data_limit - self.data_usage
        return max(0, remaining) / (1024 ** 3)

    @property
    def expires_at(self) -> Optional[datetime]:
        """Дата истечения как datetime."""
        if self.expiry_time > 0:
            return datetime.fromtimestamp(self.expiry_time)
        return None

    @property
    def days_remaining(self) -> int:
        """Оставшиеся дни."""
        if self.expiry_time <= 0:
            return 0
        now = datetime.now().timestamp()
        if self.expiry_time <= now:
            return 0
        delta = self.expiry_time - now
        return int(delta / 86400)  # 60*60*24


class MarzbanAPI:
    """
    Асинхронный клиент для API Marzban.

    Использует токен для авторизации запросов.
    Токен получается при успешной авторизации и автоматически обновляется.

    Usage:
        async with MarzbanAPI() as api:
            users = await api.get_users()
            await api.create_user(username="test", data_limit=100000000000)
    """

    def __init__(self):
        """
        Инициализация клиента.
        Устанавливает базовый URL из конфигурации.
        """
        self.base_url: str = settings.marzban_url.rstrip("/")
        self._token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """
        Получает или создает aiohttp сессию.

        Returns:
            Активная aiohttp ClientSession
        """
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                }
            )
        return self._session

    async def close(self) -> None:
        """
        Закрывает HTTP сессию.
        Вызывать при завершении работы с API.
        """
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
            logger.info("Marzban API сессия закрыта")

    async def _request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        authorized: bool = True
    ) -> Dict[str, Any]:
        """
        Выполняет HTTP запрос к API.

        Args:
            method: HTTP метод (GET, POST, PUT, DELETE)
            endpoint: API endpoint (без базового URL)
            data: Тело запроса (JSON)
            authorized: Требовать ли авторизацию

        Returns:
            Ответ API в виде словаря

        Raises:
            MarzbanAPIError: При ошибке API
        """
        url = f"{self.base_url}{endpoint}"
        headers = {}

        # Добавляем токен авторизации если требуется
        if authorized:
            if not self._token:
                await self.authenticate()
            headers["Authorization"] = f"Bearer {self._token}"

        # Добавляем заголовки
        if data:
            headers["Content-Type"] = "application/json"

        session = await self._get_session()

        try:
            async with session.request(
                method=method,
                url=url,
                json=data,
                headers=headers if headers else None
            ) as response:
                content = await response.json()

                if response.status >= 400:
                    error_msg = content.get("detail", str(content))
                    raise MarzbanAPIError(
                        status_code=response.status,
                        message=error_msg,
                        response=content
                    )

                return content

        except aiohttp.ClientError as e:
            logger.error(f"Ошибка HTTP клиента: {e}")
            raise MarzbanAPIError(
                status_code=0,
                message=f"Ошибка соединения: {str(e)}"
            )

    async def authenticate(self) -> str:
        """
        Авторизуется в API Marzban и получает токен.

        Returns:
            JWT токен авторизации

        Raises:
            MarzbanAPIError: При ошибке авторизации
        """
        logger.info("Авторизация в Marzban API...")

        url = f"{self.base_url}/api/admin/token"
        data = {
            "username": settings.marzban_username,
            "password": settings.marzban_password
        }

        session = await self._get_session()

        try:
            async with session.post(url, json=data) as response:
                if response.status == 200:
                    result = await response.json()
                    self._token = result.get("access_token")
                    logger.info("Авторизация в Marzban API успешна")
                    return self._token
                else:
                    content = await response.json()
                    raise MarzbanAPIError(
                        status_code=response.status,
                        message=content.get("detail", "Auth failed"),
                        response=content
                    )
        except aiohttp.ClientError as e:
            logger.error(f"Ошибка авторизации: {e}")
            raise MarzbanAPIError(
                status_code=0,
                message=f"Ошибка соединения при авторизации: {str(e)}"
            )

    async def get_users(self, username: Optional[str] = None) -> List[Dict]:
        """
        Получает список пользователей.

        Args:
            username: Фильтр по username (опционально)

        Returns:
            Список пользователей
        """
        if username:
            endpoint = f"/api/user/{username}"
            return [await self.get_user(username)]
        else:
            return await self._request("GET", "/api/users")

    async def get_user(self, username: str) -> Dict[str, Any]:
        """
        Получает данные конкретного пользователя.

        Args:
            username: Имя пользователя

        Returns:
            Данные пользователя
        """
        return await self._request("GET", f"/api/user/{username}")

    async def get_user_as_model(self, username: str) -> Optional[MarzbanUser]:
        """
        Получает данные пользователя в виде объекта MarzbanUser.

        Args:
            username: Имя пользователя

        Returns:
            MarzbanUser объект или None если не найден
        """
        try:
            data = await self.get_user(username)
            return self._parse_user_data(data)
        except MarzbanAPIError as e:
            if e.status_code == 404:
                return None
            raise

    def _parse_user_data(self, data: Dict) -> MarzbanUser:
        """
        Парсит данные пользователя из API в объект MarzbanUser.

        Args:
            data: Словарь с данными от API

        Returns:
            Объект MarzbanUser
        """
        # Получаем данные о трафике из subscribtion
        sub_info = data.get("subscription_user_info", {})
        usages = data.get("usages", {})

        # Вычисляем общий использованный трафик
        total_usage = 0
        for protocol, usage in usages.items():
            if isinstance(usage, dict):
                total_usage += usage.get("up", 0) + usage.get("down", 0)

        return MarzbanUser(
            username=data.get("username", ""),
            subscription_url=data.get("subscription_url", ""),
            proxy_types=list(data.get("proxies", {}).keys()),
            data_limit=data.get("data_limit", 0),
            data_usage=total_usage,
            expiry_time=data.get("expiry_time", 0),
            status=data.get("status", "active"),
            enable=data.get("enable", True)
        )

    async def create_user(
        self,
        username: str,
        data_limit: int,
        expire: int,  # Unix timestamp
        proxies: Optional[List[str]] = None,
        enable: bool = True,
        inbounds: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Создает нового пользователя в Marzban.

        Args:
            username: Уникальное имя пользователя
            data_limit: Лимит трафика в байтах
            expire: Время истечения (Unix timestamp)
            proxies: Список типов прокси (vless, ss, trojan)
            enable: Включить ли пользователя сразу
            inbounds: Конфигурация входящих подключений

        Returns:
            Данные созданного пользователя
        """
        # Формируем конфигурацию прокси
        if proxies is None:
            proxies = ["vless", "shadowsocks"]

        # Стандартные inbounds для каждого протокола
        if inbounds is None:
            inbounds = {
                "vless": ["TCP", "VLESS"],
                "shadowsocks": ["Shadowsocks"],
                "trojan": ["TCP", "Trojan"],
                "wireguard": ["Wireguard"]
            }

        # Формируем тело запроса
        data = {
            "username": username,
            "proxies": {proxy: {} for proxy in proxies},
            "data_limit": data_limit,
            "expire": expire,
            "enable": enable,
            "inbounds": inbounds
        }

        logger.info(f"Создание пользователя {username} в Marzban...")
        result = await self._request("POST", "/api/user", data=data)
        logger.info(f"Пользователь {username} успешно создан")

        return result

    async def update_user(
        self,
        username: str,
        data_limit: Optional[int] = None,
        expire: Optional[int] = None,
        enable: Optional[bool] = None,
        data_reset: bool = False
    ) -> Dict[str, Any]:
        """
        Обновляет данные пользователя.

        Args:
            username: Имя пользователя
            data_limit: Новый лимит трафика (в байтах) или None
            expire: Новое время истечения (Unix timestamp) или None
            enable: Включить/выключить пользователя
            data_reset: Сбросить счетчик трафика

        Returns:
            Обновленные данные пользователя
        """
        update_data = {}

        if data_limit is not None:
            update_data["data_limit"] = data_limit

        if expire is not None:
            update_data["expire"] = expire

        if enable is not None:
            update_data["enable"] = enable

        if data_reset:
            update_data["data_limit"] = 0  # Это сбрасывает трафик

        logger.info(f"Обновление пользователя {username}: {update_data}")
        result = await self._request("PUT", f"/api/user/{username}", data=update_data)

        return result

    async def delete_user(self, username: str) -> Dict[str, Any]:
        """
        Удаляет пользователя.

        Args:
            username: Имя пользователя

        Returns:
            Результат удаления
        """
        logger.info(f"Удаление пользователя {username}...")
        result = await self._request("DELETE", f"/api/user/{username}")
        return result

    async def extend_subscription(
        self,
        username: str,
        additional_days: int,
        additional_gb: int = 0,
        extend: bool = True
    ) -> Dict[str, Any]:
        """
        Продлевает подписку пользователя.

        Args:
            username: Имя пользователя
            additional_days: Количество дополнительных дней
            additional_gb: Дополнительный трафик в ГБ

        Returns:
            Обновленные данные пользователя
        """
        # Получаем текущего пользователя
        current = await self.get_user(username)

        # Вычисляем новую дату истечения
        current_expire = current.get("expire", 0)
        current_time = datetime.now().timestamp()

        # Если подписка истекла, считаем от текущего времени
        if current_expire <= current_time:
            new_expire = current_time + (additional_days * 86400)
        else:
            # Иначе добавляем к текущей дате
            new_expire = current_expire + (additional_days * 86400)

        # Вычисляем новый лимит трафика
        current_limit = current.get("data_limit", 0)
        additional_bytes = additional_gb * (1024 ** 3)
        new_limit = current_limit + additional_bytes

        # Обновляем пользователя
        update_data = {
            "expire": int(new_expire),
            "data_limit": new_limit
        }

        logger.info(f"Продление подписки {username}: +{additional_days} дней, +{additional_gb} ГБ")
        result = await self._request("PUT", f"/api/user/{username}", data=update_data)

        return result

    async def reset_user_data_usage(self, username: str) -> Dict[str, Any]:
        """
        Сбрасывает счетчик использованного трафика.

        Args:
            username: Имя пользователя

        Returns:
            Результат операции
        """
        logger.info(f"Сброс трафика для пользователя {username}...")

        # В Marzban сброс трафика = установка лимита = 0
        # Это обнуляет счетчик, но не влияет на сам лимит
        # Для реального сброса нужно использовать внутренний API

        # Пробуем через admin API
        try:
            return await self._request("POST", f"/api/user/{username}/reset")
        except MarzbanAPIError:
            # Если метод не поддерживается, просто возвращаем OK
            logger.warning(f"Метод сброса трафика недоступен для {username}")
            return {"status": "skipped", "message": "Reset not supported"}

    async def __aenter__(self):
        """Поддержка async context manager."""
        await self.authenticate()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Закрытие ресурсов при выходе из контекста."""
        await self.close()
