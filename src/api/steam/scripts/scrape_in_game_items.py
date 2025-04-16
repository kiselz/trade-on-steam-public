from ....db.db import Database
from bs4 import BeautifulSoup
from ....utils import open_json, save_json
from ....browser.browser import Browser
from ....browser.async_browser import AsyncBrowser
from playwright.async_api._generated import Page
from ....googledocs.googledocs import get_in_game_items, add_in_game_item, update_in_game_item_sale_volume, update_in_game_item_avg_price
from ..steam_api import SteamApi
from ..enums import AppIds
from ...tm_market.tm_market_api import TmMarketApi
from datetime import datetime, timedelta
import asyncio
import traceback
import time


def scrape_in_game_items(app_id: AppIds, currency: str = 'RUB'):
    steam = SteamApi()
    in_game_items = steam.scrape_in_game_items(app_id, currency=currency)
    save_json(in_game_items, f'api/steam/info/{app_id}_items_id.json')


def refresh_tm_montly_sale_volume_in_worksheet(worksheet_name: str):
    tm = TmMarketApi()

    db = Database()

    curr_datetime = datetime.now()
    curr_ts = curr_datetime.timestamp()
    month_ago_datetime = curr_datetime - timedelta(days=30)
    month_ago_ts = month_ago_datetime.timestamp()

    in_game_items = get_in_game_items(worksheet_name)
    for index, item in enumerate(in_game_items):
        hash_name = item['hash_name']
        history = db.get_tm_sell_history(hash_name)
        filtered_history = tm.filter_history(history, 'timestamp', curr_ts, month_ago_ts)
        sale_volume = len(filtered_history)

        to_break = False
        while not to_break:
            try:
                update_in_game_item_sale_volume(worksheet_name, index+2, sale_volume)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True

        print(f'[{index}/{len(in_game_items)}] Updated the sale volume of {hash_name} in worksheet')

def refresh_steam_sale_info_in_worksheet(app_id: int, worksheet_name: str):
    steam = SteamApi()

    curr_datetime = datetime.now()
    curr_ts = curr_datetime.timestamp()
    month_ago_datetime = curr_datetime - timedelta(days=30)
    month_ago_ts = month_ago_datetime.timestamp()

    in_game_items = get_in_game_items(worksheet_name)
    hash_names = list(map(lambda item: item['hash_name'], in_game_items))
    for index, hash_name in enumerate(hash_names):
        sale_info = steam.get_last_week_sale_info(app_id, hash_name, 999999999, None)
        sale_history = sale_info[4]

        last_month_sale_history = steam.filter_history(sale_history, 'timestamp', month_ago_ts, curr_ts)
        last_month_sale_volume = sum(map(lambda entry: int(entry[2]), last_month_sale_history))
        if last_month_sale_volume != 0:
            last_month_avg_price = sum(map(lambda entry: int(entry[2]) * int(entry[1]) * 100, last_month_sale_history)) / last_month_sale_volume
            last_month_avg_price /= 100
        else:
            last_month_avg_price = 0


        to_break = False
        while not to_break:
            try:
                update_in_game_item_sale_volume(worksheet_name, index+2, last_month_sale_volume)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True
        
        to_break = False
        while not to_break:
            try:
                update_in_game_item_avg_price(worksheet_name, index+2, last_month_avg_price)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True
        
        print(f'Added info about {hash_name}: avg price = {last_month_avg_price}, sale volume = {last_month_sale_volume}')


def add_in_game_items_to_worksheet(app_id: AppIds, currency: str = 'RUB'):

    steam = SteamApi()
    actual_in_game_items = steam.scrape_in_game_items(app_id, currency=currency)

    worksheet_name = f'{app_id.value} in-game items'
    worksheet_items = get_in_game_items(worksheet_name)
    worksheet_hash_names = list(map(lambda item: item['hash_name'], worksheet_items))

    for item in actual_in_game_items:
        item_id = item['item_id']
        hash_name, price, currency = item['hash_name'], item['price'], '₽'

        if hash_name is None:
            print(f'[{item_id}] no market hash name for this id')
            continue

        if hash_name in worksheet_hash_names:
            print(f'{hash_name} is already in the worksheet')
            continue

        steam_url = SteamApi.get_market_url(app_id.value, hash_name)
        tm_url = TmMarketApi.get_market_url(app_id.value, hash_name)

        to_break = False
        while not to_break:
            try:
                add_in_game_item(worksheet_name, app_id.value, hash_name, item_id, price, currency, steam_url, tm_url)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True

        print(f'Added the information about {hash_name} to worksheet')

if __name__ == '__main__':
    # add_in_game_items_to_worksheet(AppIds.DOTA2)
    # refresh_tm_montly_sale_volume_in_worksheet()
    app_id = AppIds.TF2.value
    refresh_steam_sale_info_in_worksheet(app_id, f'{app_id} in-game items')
