"""
Get all market listings
"""
from ..gamerpay import GamerPayMarket
from ....utils import save_json
from ....db.db import Database

def get_hash_name(item_info: dict):
    """
    item_info – js object obtained by the search function
    """
    
    if item_info['wearName'] is None:
        return item_info['name']
    else:
        return f'{item_info["name"]} ({item_info["wearName"]})'

def collect_info():
    gamerpay = GamerPayMarket(None)
    db = Database()
    db_hash_names = db.get_hash_names()

    items_info = []
    hash_names = []
    page_count = 1
    while True:
        r = gamerpay.search_by_discount('', page_count)
        for item in r['items']:
            hash_name = get_hash_name(item)
            if hash_name not in db_hash_names:
                print(f'No {hash_name} in db')
            
            if hash_name not in hash_names:
                listing_page_count = 1
                listings_list = []
                while True:
                    item_listings = gamerpay.search_by_discount(hash_name, listing_page_count)
                    for listing in item_listings['items']:
                        listing_hash_name = get_hash_name(listing)

                        if listing_hash_name != hash_name:
                            continue

                        if len(listings_list) == 0 or listings_list[-1]['price'] != listing['price']:
                            listings_list.append({
                                'price': listing['price'],
                                'amount': 1 if listing['tradable'] else 0
                            })
                        else:
                            listings_list[-1]['amount'] += 1 if listing['tradable'] else 0
                    if item_listings['hasMore']:
                        listing_page_count += 1
                    else:
                        break
                
                items_info.append({
                    'market_hash_name': hash_name,
                    'gamerpay_link': GamerPayMarket.get_market_url(hash_name),
                    'item_listings': listings_list,
                })
                hash_names.append(hash_name)
                
                save_json(items_info, 'api/gamerpay/info/items_info.json')
                print(f'Added info about {hash_name}')
        if r['hasMore']:
            page_count += 1
        else:
            print('Work is done')
            break

if __name__ == "__main__":
    collect_info()
