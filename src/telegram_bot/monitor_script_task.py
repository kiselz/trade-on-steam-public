import asyncio
import logging
from typing import Optional, Awaitable, Callable
from telegram import Bot
from ..utils import is_script_running

logger = logging.getLogger(__name__)
# 2nd argument:  chat_id
PostAction = Callable[[Bot, int], Awaitable[None]]

class MonitorTask:
    """
    Monitor for completion of the given script from "scripts/" directory.
    """
    def __init__(self, bot: Bot, script_name: str, post_action: Optional[PostAction] = None):
        self._script_name = script_name
        self._bot = bot
        self._post_action = post_action

    async def start_polling(self, chat_id: int) -> None:
        """Monitor the script until it completes and notify the user."""
        try:
            while is_script_running(self._script_name):
                await asyncio.sleep(10)  # Check every 10 seconds
                
            # Script has completed
            await self._bot.send_message(
                chat_id=chat_id,
                text=f"✅ Script '{self._script_name}' has completed successfully!"
            )
        except asyncio.CancelledError:
            logger.info(f"Monitoring task cancelled for the script '{self._script_name}'")
        except Exception as e:
            logger.error(f"Error in monitoring task for the script '{self._script_name}': {e}")
            try:
                await self._bot.send_message(
                    chat_id=chat_id,
                    text=f"❌ An error occurred while monitoring the script '{self._script_name}'."
                )
            except Exception as send_error:
                logger.error(f"Failed to send error notification: {send_error}")
        finally:
            # do the post action if defined
            if self._post_action is not None:
                await self._post_action(self._bot, chat_id)
    
    def create_task(self, chat_id: int) -> asyncio.Task:
        return asyncio.create_task(self.start_polling(chat_id))

