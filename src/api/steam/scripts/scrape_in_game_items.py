from ..steam_api import SteamApi
from ...tm_market.tm_market_api import TmMarketApi
from ....db.db import Database
from bs4 import BeautifulSoup
from ....utils import open_json, save_json
from ....browser.browser import Browser
from ....browser.async_browser import AsyncBrowser
from playwright.async_api._generated import Page
from ....googledocs.googledocs import get_in_game_items, add_in_game_item, update_in_game_item_sale_volume 
from datetime import datetime, timedelta
import asyncio
import traceback
import time


class WtfException(Exception):
    pass


async def scrape_in_game_items(app_id: int, start_item_id: int, end_item_id: int):
    """
    Get all item's id that can be bought from the in-game store

    Params:
        `start_item_id (int)`: starting item id
        `end_item_id (int)`: end item id
    """
    
    items_ids_info = open_json('api/steam/info/items_id.json')
    steam = SteamApi()

    url_format = f'https://store.steampowered.com/buyitem/{app_id}'
    url_format += '/{item_id}/{buy_count}'
    try:
        async with AsyncBrowser(headless=True, chrome_user_data_dir='/Users/aleksandr/Projects/steam/TraderSteam/chatthong_data_dir') as browser1, \
             AsyncBrowser(headless=True, chrome_user_data_dir='/Users/aleksandr/Projects/steam/TraderSteam/george_data_dir') as browser2:
            item_id = start_item_id
            browsers = [browser1, browser2]
            account_currencies = ['₽', '₽']
            current_browser_id = 0

            while item_id <= end_item_id:
                browser = browsers[current_browser_id % len(browsers)]

                if items_ids_info.get(str(item_id)) is not None:
                    print(f'[{item_id}] Already in the items_id file')
                    item_id += 1
                    continue

                url = url_format.format(item_id=item_id, buy_count=1)

                page: Page = await browser.context.new_page()
                await page.goto(url, wait_until='networkidle')

                error_texts = await page.locator('span.error').all_inner_texts()
                if len(error_texts) == 1 and 'This item' in error_texts[0]:
                    print(f'[{item_id}] This item can\'t be bought')
                    items_ids_info[item_id] = {
                        'is_buyable': False
                    }
                elif len(error_texts) == 1 and 'Please wait' in error_texts[0]:
                    await page.close()
                    print(f'[{item_id}] Too much requests, changing the browser...')
                    current_browser_id += 1
                    time.sleep(5 * 60)
                    continue
                elif len(error_texts) == 0 and 'checkout' in page.url:
                    price_texts = await page.locator('div.approvetxn_lineitem_price').all_inner_texts()
                    price = int(price_texts[1].split(' ')[0])
                    item_name = await page.locator('div.approvetxn_lineitem_description').inner_text()

                    await page.locator('div.cancel_txn_ctn span').click()
                    await page.wait_for_url('https://store.steampowered.com/')
                    await page.close()
                
                    items_ids_info[item_id] = {
                        'item_name': item_name,
                        'price': price,
                        'is_buyable': True,
                        'currency': account_currencies[current_browser_id] 
                    }
                    print(f'[{item_id}] {item_name}: {price} rubles')
                else:
                    raise WtfException('idk what happened')

                if items_ids_info[item_id]['is_buyable']:
                    time.sleep(30)
                else:
                    time.sleep(3)

                item_id += 1
                await page.close()
                

    except Exception as e:
        traceback.print_exc()
    finally:
        save_json(items_ids_info, 'api/steam/info/items_id.json')

def refresh_tm_montly_sale_volume_in_worksheet():
    tm = TmMarketApi()

    db = Database()

    curr_datetime = datetime.now()
    curr_ts = curr_datetime.timestamp()
    month_ago_datetime = curr_datetime - timedelta(days=30)
    month_ago_ts = month_ago_datetime.timestamp()

    in_game_items = get_in_game_items()
    for index, item in enumerate(in_game_items):
        history = db.get_tm_sell_history(item)
        filtered_history = tm.filter_history(history, 'timestamp', curr_ts, month_ago_ts)
        sale_volume = len(filtered_history)

        to_break = False
        while not to_break:
            try:
                update_in_game_item_sale_volume(index+2, sale_volume)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True

        print(f'[{index}/{len(in_game_items)}] Updated the sale volume of {item} in worksheet')


def add_in_game_items_to_worksheet(app_id: int):
    local_items: dict = open_json('api/steam/info/items_id.json')
    worksheet_items = get_in_game_items()

    for item_id, item in local_items.items():
        if not item['is_buyable']:
            continue

        hash_name, price, currency = item['item_name'], item['price'], item['currency']

        if hash_name in worksheet_items:
            print(f'{hash_name} is already in the worksheet')
            continue

        steam_url = SteamApi.get_market_url(app_id, hash_name)
        tm_url = TmMarketApi.get_market_url(app_id, hash_name)

        to_break = False
        while not to_break:
            try:
                add_in_game_item(app_id, hash_name, item_id, price, currency, steam_url, tm_url)
                to_break = True
            except Exception as e:
                print(e)
                if 'Quota' in str(e):
                    time.sleep(10)
                else:
                    to_break = True

        print(f'Added the information about {hash_name} to worksheet')

if __name__ == '__main__':
    # asyncio.run(scrape_in_game_items(730, 20000, 99999))
    # add_in_game_items_to_worksheet(730)
    refresh_tm_montly_sale_volume_in_worksheet()