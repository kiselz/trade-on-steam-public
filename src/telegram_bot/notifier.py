import logging
import asyncio
from typing import Optional
from telegram import Bot
from telegram.error import TelegramError
from ..config import get_config

logger = logging.getLogger(__name__)

class TelegramNotifier:
    def __init__(self):
        """
        Initialize the Telegram notifier.
        
        Args:
            bot_token (str): The Telegram bot token
            chat_id (str, optional): Default chat ID to send messages to
        """
        config = get_config()
        self.bot_token = config["telegram"]["notifier_token"]
        self.chat_id = config["telegram"]["notifier_chat_id"]
        self.bot = Bot(token=self.bot_token)
        
    def send_message(
        self,
        message: str,
        chat_id: Optional[str] = None,
        parse_mode: str = "HTML"
    ) -> bool:
        """
        Send a message to a Telegram chat synchronously.
        
        Args:
            message (str): The message to send
            chat_id (str, optional): Chat ID to send the message to. If not provided, uses the default chat_id
            parse_mode (str, optional): Message parse mode. Defaults to "HTML"
            
        Returns:
            bool: True if message was sent successfully, False otherwise
        """
        target_chat_id = chat_id or self.chat_id
        
        if not target_chat_id:
            logger.error("No chat_id provided and no default chat_id set")
            return False
            
        try:
            asyncio.run(self.bot.send_message(
                chat_id=target_chat_id,
                text=message,
                parse_mode=parse_mode
            ))
            return True
        except TelegramError as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False

    async def send_message_async(
        self,
        message: str,
        chat_id: Optional[str] = None,
        parse_mode: str = "HTML"
    ) -> bool:
        """
        Send a message to a Telegram chat asynchronously.
        
        Args:
            message (str): The message to send
            chat_id (str, optional): Chat ID to send the message to. If not provided, uses the default chat_id
            parse_mode (str, optional): Message parse mode. Defaults to "HTML"
            
        Returns:
            bool: True if message was sent successfully, False otherwise
        """
        target_chat_id = chat_id or self.chat_id
        
        if not target_chat_id:
            logger.error("No chat_id provided and no default chat_id set")
            return False
            
        try:
            await self.bot.send_message(
                chat_id=target_chat_id,
                text=message,
                parse_mode=parse_mode
            )
            return True
        except TelegramError as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False 