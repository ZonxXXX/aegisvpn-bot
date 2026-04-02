"""
==============================================
  Help Handler
==============================================
Обработчик помощи и дополнительной информации.
"""

import logging

from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.enums import ParseMode

from keyboards.inline import get_back_to_menu_keyboard
from texts.messages import HELP_MESSAGE

logger = logging.getLogger(__name__)

router = Router()


@router.callback_query(F.data == "help")
async def callback_help(callback: CallbackQuery):
    """
    Обработчик кнопки 'Помощь'.
    Показывает информацию о боте и инструкции.
    """
    try:
        await callback.message.edit_text(
            HELP_MESSAGE,
            parse_mode=ParseMode.HTML,
            reply_markup=get_back_to_menu_keyboard()
        )
    except Exception:
        pass

    await callback.answer()
