import requests
from requests.exceptions import ConnectionError
from ..steam_api import SteamApi
import time
import math


CSFLOAT_INSPECT_HOST = 'localhost'
CSFLOAT_INSPECT_PORT = '80'


def search_for_float(hash_name: str, max_price: int,
                     min_float: float, max_float: float, buy_amount: int):
    """
    Search for float in the given range on steam marekt for the given item

    Params:
        `hash_name (str)`: market hash name \n
        `max_price (int)`: max price for buying IN KOPECKS \n
        `min_float (float)`: minimum searched float \n
        `max_float (float)`: max searched float \n
        `buy_amount (int)`: how much items to buy \n
    """
    CSFLOAT_INSPECT_URL = f'http://{CSFLOAT_INSPECT_HOST}:{CSFLOAT_INSPECT_PORT}'
    try:
        r = requests.get(url=CSFLOAT_INSPECT_URL)
    except ConnectionError as e:
        print('Start csfloat inspect server.')
        return

    steam = SteamApi()

    r = steam.search_item_listings(hash_name, '', 0, 100, 'RU', 5)
    total_count = r['total_count']
    time.sleep(3)
    
    while buy_amount > 0:
        for start in range(0, total_count, 100):
            while True:
                listings = steam.search_item_listings(hash_name, '', start, 100, 'RU', 5)
                if listings['success']:
                    break
                else:
                    print('No results...')
                    time.sleep(5)

            listings_info = listings['listinginfo'].values()
            listings_info = list(filter(
                lambda listing: listing.get('converted_price') is not None and \
                                listing.get('converted_fee') is not None,
                                listings_info)
            )
            # sorted by price in ascending order
            listings_info.sort(key=lambda entry: entry['converted_price'] + entry['converted_fee'])

            # iterating through listings
            stop_search = False
            for listing in listings_info:
                buy_price = listing['converted_price'] + listing['converted_fee']
                if buy_price > max_price:
                    stop_search = True
                    break
                if buy_amount <= 0:
                    break

                listing_id = listing['listingid']
                asset_id = listing['asset']['id']

                price_without_fee = listing['converted_price']
                fee = listing['converted_fee']

                inspect_link = listing['asset']['market_actions'][0]['link']
                inspect_link = inspect_link.replace('%listingid%', listing_id)
                inspect_link = inspect_link.replace('%assetid%', asset_id)
                float_ = steam.get_item_float(inspect_link)
                
                if float_ >= min_float and float_ <= max_float:
                    r = steam.buy_item(730, hash_name, listing_id, price_without_fee, fee, 5)
                    if r['wallet_info']['success'] == 1:
                        print(f'Bought an item with {float_:2f} float for {buy_price}')
                        buy_amount -= 1
                        time.sleep(10)
                    else:
                        print(f'Buy was not successful')
                
                # time.sleep(1)
            
            if buy_amount <= 0:
                print('Work is done')
                break
            if stop_search:
                print('The price is greater than max price, stopping the search')
                print('Sleeping for 10 mins')
                # 10 mins
                time.sleep(10 * 60) 
                break

            time.sleep(10)                


if __name__ == "__main__":
    search_for_float(
        'Tec-9 | Rebel (Field-Tested)',
        650,
        0.0,
        0.2,
        2
    )


    """Test buying & float inspect"""
    # steam = SteamApi()
    # while True:
    #     listings = steam.search_item_listings('SCAR-20 | Contractor (Field-Tested)', '', 0, 10, 'RU', 5)
    #     if listings['success']:
    #         break
    #     else:
    #         print('No results...')
    #         time.sleep(3)
    # listings_info = listings['listinginfo'].values()
    # listings_info = list(filter(
    #     lambda listing: listing.get('converted_price') is not None and \
    #                     listing.get('converted_fee') is not None,
    #                     listings_info)
    # )
    # print(listings_info)
    # listings_info.sort(key=lambda entry: entry['converted_price'] + entry['converted_fee'])

    # listing_id = listings_info[0]['listingid']
    # price = listings_info[0]['converted_price']
    # fee = listings_info[0]['converted_fee']

    # inspect_link = listings_info[0]['asset']['market_actions'][0]['link']
    # asset_id = listings_info[0]['asset']['id']
    # inspect_link = inspect_link.replace('%listingid%', listing_id)
    # inspect_link = inspect_link.replace('%assetid%', asset_id)

    # float_ = steam.get_item_float(inspect_link)
    # print(f'Float = {float_}')

    # r = steam.buy_item(730, 'SCAR-20 | Contractor (Field-Tested)', listing_id, price, fee, 5)
    # print(r)
