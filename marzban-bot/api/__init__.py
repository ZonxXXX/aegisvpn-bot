"""
==============================================
  API Package
==============================================
Пакет для работы с API Marzban.
Содержит клиент для авторизации и выполнения запросов к панели.
"""

from api.marzban import MarzbanAPI, MarzbanAPIError

__all__ = [
    "MarzbanAPI",
    "MarzbanAPIError",
]
