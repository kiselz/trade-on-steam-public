from ....db.db import Database
from bs4 import BeautifulSoup
from ....utils import open_json, save_json
from ....browser.browser import Browser
from ....browser.async_browser import AsyncBrowser
from playwright.async_api._generated import Page
from ....googledocs.googledocs import get_in_game_items, add_in_game_item, update_in_game_item_sale_volume, update_in_game_item_avg_price
from ..steam_api import SteamApi
from datetime import datetime, timedelta
import asyncio
import traceback
import time


def scrape_in_game_items(app_id: int, currency: str = 'RUB'):
    steam = SteamApi()
    
    local_arr: dict = open_json('api/steam/info/items_id.json')
    parsed_items_id = list(map(lambda entry: entry['item_id'], local_arr))
    in_game_items = steam.get_asset_prices(app_id, currency=currency)
    try:
        for asset in in_game_items['result']['assets']:
            # i want it in rubles
            asset_price = asset['prices'][currency] / 100
            asset_def_index = asset['class'][0]['value']
            asset_classid = asset['classid']
            
            if asset_def_index in parsed_items_id:
                print(f'item_id: {asset_def_index} already parsed')
                continue
            
            if asset_price == 0:
                print(f'skip the the item with item_id: {asset_def_index} - the price is 0')
                continue
            
            asset_class_info = steam.get_asset_class_info(app_id, [asset_classid])
            market_hash_name = asset_class_info['result'][asset_classid]['market_hash_name']
            is_marketable = int(asset_class_info['result'][asset_classid]['marketable'])

            if not is_marketable:
                print(f'item_id: {asset_def_index} is not marketable')
                continue
                
            local_arr.append({
                'item_id': asset_def_index,
                'class_id': asset_classid,
                'price': asset_price,
                'market_hash_name': market_hash_name
            })
            print(f'item_id: {asset_def_index}, market name: {market_hash_name}, price: {asset_price}')

    except Exception:
        traceback.print_exc()
    finally:
        save_json(local_arr, 'api/steam/info/items_id.json')


def refresh_tm_montly_sale_volume_in_worksheet(worksheet_name: str):
    tm = TmMarketApi()

    db = Database()

    curr_datetime = datetime.now()
    curr_ts = curr_datetime.timestamp()
    month_ago_datetime = curr_datetime - timedelta(days=30)
    month_ago_ts = month_ago_datetime.timestamp()

    in_game_items = get_in_game_items(worksheet_name)
    for index, item in enumerate(in_game_items):
        history = db.get_tm_sell_history(item)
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

        print(f'[{index}/{len(in_game_items)}] Updated the sale volume of {item} in worksheet')

def refresh_steam_sale_info_in_worksheet(app_id: int, worksheet_name: str):
    steam = SteamApi()

    curr_datetime = datetime.now()
    curr_ts = curr_datetime.timestamp()
    month_ago_datetime = curr_datetime - timedelta(days=30)
    month_ago_ts = month_ago_datetime.timestamp()

    hash_names = get_in_game_items(worksheet_name)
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


def add_in_game_items_to_worksheet(app_id: int, worksheet_name: str):
    local_items: list = open_json('api/steam/info/items_id.json')
    worksheet_items = get_in_game_items(worksheet_name)

    for item in local_items:
        item_id = item['item_id']
        hash_name, price, currency = item['market_hash_name'], item['price'], '₽'

        if hash_name is None:
            print(f'[{item_id}] no market hash name for this id')
            continue

        if hash_name in worksheet_items:
            print(f'{hash_name} is already in the worksheet')
            continue

        steam_url = SteamApi.get_market_url(app_id, hash_name)
        tm_url = TmMarketApi.get_market_url(app_id, hash_name)

        to_break = False
        while not to_break:
            try:
                add_in_game_item(worksheet_name, app_id, hash_name, item_id, price, currency, steam_url, tm_url)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True

        print(f'Added the information about {hash_name} to worksheet')

if __name__ == '__main__':
    scrape_in_game_items(730)
    add_in_game_items_to_worksheet(730, 'cs in-game items')
    # refresh_tm_montly_sale_volume_in_worksheet()
    #refresh_steam_sale_info_in_worksheet(570, 'dota2 in-game items')
