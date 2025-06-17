import logging
import asyncio
import src.telegram_bot.messages as messages
from typing import Optional, Set, Dict, Callable
from telegram import Bot, Update, Message, User, MenuButtonDefault
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.error import TelegramError
from datetime import datetime
from ..config import get_config
from ..utils import run_script, is_script_running, kill_script, open_json
from ..db.db import Database
from .monitor_script_task import MonitorTask, PostAction
from pathlib import Path
from ..test_strategies.test_strategy import create_item_info
from ..test_strategies.models import ItemInfo
from datetime import datetime, timedelta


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
        self.monitoring_tasks: Dict[int, Dict[str, asyncio.Task]] = {}  # Store monitoring tasks by user ID

        self.db = Database()
        
        # Add command handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("refresh_steam_db", self.refresh_steam_db_command))
        self.application.add_handler(CommandHandler("find_steam_low_valued_skins", self.find_steam_low_valued_skins_command))
        self.application.add_handler(CommandHandler("find_steam_good_items", self.find_steam_good_items_command))
        self.application.add_handler(CommandHandler("auto_buy_lis_skins_tm", self.auto_buy_lis_skins_tm_command))
        self.application.add_handler(CommandHandler("restart_tm_auto_selling", self.restart_tm_auto_selling_command))
        self.application.add_handler(CommandHandler("supplies_overview", self.supplies_overview_command)) 
        self.commands = [
            ('/start', 'Show the welcome message'),
            ('/refresh_steam_db', 'Start refreshing steam market table'),
            ('/find_steam_low_valued_skins', 'Find low valued steam items'),
            ('/find_steam_good_items', 'Find good steam items'),
            ('/auto_buy_lis_skins_tm', 'Auto buy skins on lis skins for selling on tm'),
            ('/restart_tm_auto_selling', 'Restart tm auto selling'),
            ('/supplies_overview', 'Get overview of supplies'),
        ]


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
                await self._set_menu_commands()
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

        if is_script_running('steam_refresh_db.sh') or is_script_running('src.api.steam.scripts.refresh_db'):
            await update.message.reply_text("Cant start refreshing of stea market table, refreshing process is still running")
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

        if is_script_running('steam_find_good_items.sh') or is_script_running('src.api.steam.scripts.find_good_items'):
            await update.message.reply_text("Cant start finding good items, refreshing process is still running")
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return

        last_updated_dt = self.db.get_steam_market_last_updated()
        await update.message.reply_text(f"Last Updated Steam Market Table On {last_updated_dt}")

        async def print_good_items(bot: Bot, chat_id: int):
            good_items = open_json('api/steam/info/falling_items.json')
            for item in good_items:
                formatted_msg = messages.GOOD_STEAM_SKIN_INFO.format_map(item)
                await bot.send_message(chat_id, formatted_msg)
            
        try:
            await self._start_script(update, "steam_find_good_items.sh", print_good_items)
        except Exception as e:
            logger.error(f"Failed to start steam_find_good_items script: {e}")
            await update.message.reply_text(f"Failed to start steam_find_good_items: {str(e)}")


    async def auto_buy_lis_skins_tm_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /auto_buy_lis_skins_tm command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return

        if is_script_running('lis_skins_tm_auto_buying.sh') or is_script_running('src.api.lis_skins.scripts.auto_buying_for_tm'):
            await update.message.reply_text("Cant start auto buying on lis skins, the script is already running")
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return


        # send back to the info about bought items
        async def print_bought_items(bot: Bot, chat_id: int):
            bought_items = open_json('api/lis_skins/info/bought_for_tm_items.json')
            for item in bought_items:
                formatted_msg = messages.BOUGHT_LIS_SKIN_INFO.format_map(item)
                await bot.send_message(chat_id, formatted_msg)

        try:
            await self._start_script(update, "lis_skins_tm_auto_buying.sh", print_bought_items)
        except Exception as e:
            logger.error(f"Failed to start lis_skins_tm_auto_buying script: {e}")
            await update.message.reply_text(f"Failed to start lis_skins_tm_auto_buying: {str(e)}")


    async def restart_tm_auto_selling_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /restart_tm_auto_selling command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return
            
        try:
            await self._kill_script(update, "tm_market_auto_selling.sh")
            # if i started the script by myself, the first kill will not work,
            # as there will be only 2 processes: uv run -m ... and python3 -m ...,
            # while if i run it with self._start_script there are 3 processes: 
            # /bin/bash -c ... + 2 same mentioned above processes
            await self._kill_script(update, "src.api.tm_market.scripts.auto_selling")
            await self._start_script(update, "tm_market_auto_selling.sh", None, False)
        except Exception as e:
            logger.error(f"Failed to restart tm auto selling script: {e}")
            await update.message.reply_text(f"Failed to restart tm auto selling script: {str(e)}")

    async def supplies_overview_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /supplies_overview command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return
        
        msg = update.message.text
        # get rid of the command /supply_overview
        splitted_msg = msg.split()[1:]
        if len(splitted_msg) == 0:
            await update.message.reply_text("Expected usage: /supplies_overview <market_hash_name>")
            return
        # hash name contains spaces, so construct the string again
        hash_name = " ".join(splitted_msg)

        if not self.db.is_hash_name_in_table(hash_name, 'market_hash_names'):
            await update.message.reply_text(f"{hash_name} is not in the database!")
            return

        now = datetime.now()
        now = now.replace(hour=0, minute=0, second=0, microsecond=0)
        items: list[ItemInfo] = []
        for day_delta in range(0, 8):
            curr_dt = now - timedelta(days=day_delta)

            item_info = create_item_info(self.db, curr_dt, hash_name)
            items.append(item_info)

        return_msg = ''
        for index, item in enumerate(items):
            curr_dt = now - timedelta(days=index)

            if item.tm_market_info is None:
                continue

            return_msg += f'{curr_dt.strftime("%d-%m-%Y")}\n'
            return_msg += f'Supply 24h: {item.tm_market_info.tm_market_supply_24h}\n'
            return_msg += f'Supply 24h Dates: {item.tm_market_info.tm_market_dates_24h}\n'
            return_msg += '\n'
            return_msg += f'Supply 72h: {item.tm_market_info.tm_market_supply_72h}\n'
            return_msg += f'Supply 72h Dates: {item.tm_market_info.tm_market_dates_72h}\n'
            return_msg += '\n'
            return_msg += f'Supply 7d: {item.tm_market_info.tm_market_supply_7d}\n'
            return_msg += f'Supply 7d Dates: {item.tm_market_info.tm_market_dates_7d}\n'
            if index != len(items) - 1:
                return_msg += '\n'
        
        await update.message.reply_text(return_msg)


    async def find_steam_low_valued_skins_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /find_steam_low_valued_skins command."""
        if not update.effective_chat or not update.message or not update.message.from_user:
            return
            
        if not self._is_authorized(update.message.from_user.id):
            await update.message.reply_text(messages.UNAUTHORIZED_ACCESS)
            return

        if is_script_running('steam_find_low_valued_skins.sh'):
            await update.message.reply_text("Cant start finding low valued skins, the script is already running")
            return

        # send back found skins as a document
        async def send_low_valued_skins(bot: Bot, chat_id: int):
            low_valued_skins_path = Path('src/api/steam/info/low_valued_skins.json')
            await bot.send_document(chat_id, low_valued_skins_path)

        try:
            await self._start_script(update, "steam_find_low_valued_skins.sh", send_low_valued_skins)
        except Exception as e:
            logger.error(f"Failed to start steam_find_low_valued_skins script: {e}")
            await update.message.reply_text(f"Failed to start steam_find_low_valued_skins: {str(e)}")


    def run(self):
        """Run the bot."""
        self.application.run_polling()
        
    def run_async(self):
        """Run the bot asynchronously."""
        return self.application.run_polling() 
        
    async def _set_menu_commands(self):
        await self.bot.set_my_commands(self.commands)


    async def _start_script(self, 
                            update: Update, script_name: str, 
                            post_action: Optional[PostAction],
                            monitor_completion: bool = True
                            ) -> bool:
        """Start the script and monitor its completion."""
        if is_script_running(script_name):
            await update.message.reply_text(f"Script '{script_name}' is already running, no need to start it")
            return False
        
        if not run_script(script_name):
            await update.message.reply_text(f"Failed to start script '{script_name}'.")
            return False
        
        await update.message.reply_text(f"Script '{script_name}' started successfully.")
        
        # Start monitoring the script
        user_id = update.message.from_user.id
        if user_id not in self.monitoring_tasks:
            self.monitoring_tasks[user_id] = {}

        if script_name in self.monitoring_tasks[user_id]:
            self.monitoring_tasks[user_id][script_name].cancel()

        if monitor_completion:
            task = MonitorTask(self.bot, script_name, post_action).create_task(update.message.chat_id)
            self.monitoring_tasks[user_id][script_name] = task

        return True

    async def _kill_script(self, update: Update, script_name: str) -> bool:
        """
        Kill the given script if it's running
        """
        if not is_script_running(script_name):
            logger.info(f"Script '{script_name}' is not running, cant kill it")
            return False
        
        if kill_script(script_name):
            logger.info(f"Script '{script_name}' was successfully killed")
            return True
        else:
            logger.info(f"Script '{script_name}' wasn't killed, probably it's not running")
            return False

        
    def _is_authorized(self, user_id: int) -> bool:
        """Check if the user ID is authorized to use the bot."""
        return user_id in self.authorized_users
        
