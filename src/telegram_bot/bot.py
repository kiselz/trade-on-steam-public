import logging
import asyncio
import src.telegram_bot.messages as messages
from typing import Optional, Set, Dict, Callable
from telegram import Bot, Update, Message, User
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.error import TelegramError
from datetime import datetime
from ..config import get_config
from ..utils import run_script, is_script_running, kill_script, open_json
from ..db.db import Database

logger = logging.getLogger(__name__)


class TelegramBot:
    def __init__(self):
        """
        Initialize the Telegram bot.
        """
        config = get_config()
        self.bot_token = config["telegram"]["notifier_token"]
        self.authorized_username = config["telegram"]["authorized_username"]  # Your Telegram username
        self.authorized_users: Set[int] = set()  # Store authorized user IDs
        self.bot = Bot(token=self.bot_token)
        self.application = Application.builder().token(self.bot_token).build()
        self.monitoring_tasks: Dict[int, asyncio.Task] = {}  # Store monitoring tasks by user ID
        self.tasks_post_actions: Dict[int, asyncio.Task] = {}  # Store tasks post actions by user ID

        self.db = Database()
        
        # Add command handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("refresh_steam_db", self.refresh_steam_db_command))
        self.application.add_handler(CommandHandler("find_steam_good_items", self.find_steam_good_items_command))
        self.application.add_handler(CommandHandler("auto_buy_lis_skins_tm", self.auto_buy_lis_skins_tm_command))
        
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /start command."""
        if not update.effective_chat or not update.message:
            return
            
        user = update.message.from_user
        if not user:
            await update.message.reply_text("Could not identify user.")
            return
            
        # Check if this is the first interaction
        if user.id not in self.authorized_users:
            # Check if the username matches the authorized one
            if user.username and user.username == self.authorized_username:
                self.authorized_users.add(user.id)
                await update.message.reply_text(
                    messages.WELCOME_NEW_USER
                )
            else:
                logger.warning(f"Unauthorized access attempt from user {user.username} (ID: {user.id})")
                await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
        else:
            # User is already authorized
            await update.message.reply_text(
                    messages.WELCOME
            )
        
    async def refresh_steam_db_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /refresh_steam_db command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return
            
        try:
            await self._start_script(update, "steam_refresh_db.sh", None)
        except Exception as e:
            logger.error(f"Failed to start refresh script: {e}")
            await update.message.reply_text(f"Failed to start refresh script: {str(e)}")

    async def find_steam_good_items_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /find_steam_good_items command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return

        if is_script_running('steam_refresh_db.sh'):
            await update.message.reply_text("Cant start finding good items, refreshing process is still running")
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return

        last_updated_dt = self.db.get_steam_market_last_updated()
        await update.message.reply_text(f"Last Updated Steam Market Table On {last_updated_dt}")

        async def print_good_items(bot: TelegramBot, chat_id: int):
            good_items = open_json('api/steam/info/falling_items.json')
            for item in good_items:
                formatted_msg = messages.GOOD_STEAM_SKIN_INFO.format_map(item)
                await bot.bot.send_message(chat_id, formatted_msg)
        post_task = asyncio.create_task(print_good_items(self, update.message.chat_id))
            
        try:
            await self._start_script(update, "steam_find_good_items.sh", post_task)
        except Exception as e:
            logger.error(f"Failed to start steam_find_good_items script: {e}")
            await update.message.reply_text(f"Failed to start steam_find_good_items: {str(e)}")

    async def auto_buy_lis_skins_tm_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /auto_buy_lis_skins_tm command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return

        if is_script_running('lis_skins_tm_auto_buying.sh'):
            await update.message.reply_text("Cant start auto buying on lis skins, the script is already running")
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return


        # send back to the info about bought items
        async def print_bought_items(bot: TelegramBot, chat_id: int):
            bought_items = open_json('api/lis_skins/info/bought_for_tm_items.json')
            for item in bought_items:
                formatted_msg = messages.BOUGHT_LIS_SKIN_INFO.format_map(item)
                await bot.bot.send_message(chat_id, formatted_msg)
        post_task = asyncio.create_task(print_bought_items(self, update.message.chat_id))

        try:
            await self._start_script(update, "lis_skins_tm_auto_buying.sh", post_task)
        except Exception as e:
            logger.error(f"Failed to start lis_skins_tm_auto_buying script: {e}")
            await update.message.reply_text(f"Failed to start lis_skins_tm_auto_buying: {str(e)}")

    def run(self):
        """Run the bot."""
        self.application.run_polling()
        
    def run_async(self):
        """Run the bot asynchronously."""
        return self.application.run_polling() 
        
    async def _monitor_script_completion(self, user_id: int, chat_id: int, script_name: str) -> None:
        """Monitor the script until it completes and notify the user."""
        try:
            while is_script_running(script_name):
                await asyncio.sleep(10)  # Check every 10 seconds
                
            # Script has completed
            await self.bot.send_message(
                chat_id=chat_id,
                text=f"✅ Script '{script_name}' has completed successfully!"
            )
        except asyncio.CancelledError:
            logger.info(f"Monitoring task cancelled for the script '{script_name}'")
        except Exception as e:
            logger.error(f"Error in monitoring task for the script '{script_name}': {e}")
            try:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=f"❌ An error occurred while monitoring the script '{script_name}'."
                )
            except Exception as send_error:
                logger.error(f"Failed to send error notification: {send_error}")
        finally:
            if user_id in self.monitoring_tasks:
                del self.monitoring_tasks[user_id]

            # do the post actions
            if user_id in self.tasks_post_actions:
                task = self.tasks_post_actions[user_id]
                await task
                del self.tasks_post_actions[user_id]


    async def _start_script(self, update: Update, script_name: str, post_task: Optional[asyncio.Task]) -> bool:
        """Start the script and monitor its completion."""
        if is_script_running(script_name):
            await update.message.reply_text(f"Script '{script_name}' is already running.")
            return False
        
        if not run_script(script_name):
            await update.message.reply_text(f"Failed to start script '{script_name}'.")
            return False
        
        await update.message.reply_text(f"Script '{script_name}' started successfully.")
        
        # Start monitoring the script
        user_id = update.message.from_user.id
        if user_id in self.monitoring_tasks:
            self.monitoring_tasks[user_id].cancel()

        if user_id in self.tasks_post_actions:
            self.tasks_post_actions[user_id].cancel()
            
        self.monitoring_tasks[user_id] = asyncio.create_task(
            self._monitor_script_completion(user_id, update.message.chat_id, script_name)
        )
        if post_task is not None:
            self.tasks_post_actions[user_id] = post_task

        return True

    async def _kill_script(self, update: Update, script_name: str) -> bool:
        """
        Kill the given script if it's running
        """
        if not is_script_running(script_name):
            await update.message.reply_text(f"Script '{script_name}'")
            return False
        
        if kill_script(script_name):
            await update.message.reply_text(f"Script '{script_name}' was successfully killed")
            return True
        else:
            await update.message.reply_text(f"Script '{script_name}' wasn't killed, probably it's not running")
            return False

        
    def _is_authorized(self, user_id: int) -> bool:
        """Check if the user ID is authorized to use the bot."""
        return user_id in self.authorized_users
        
