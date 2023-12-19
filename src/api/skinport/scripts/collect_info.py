from ..skinport import Skinport
from ....utils import save_json, open_json


def collect_info():
    skinport = Skinport()

    items = skinport.get_items(730, 'EUR', True, False)

    items_info = []
    hash_names = []
    for item in items:
        hash_name = item['market_hash_name']
        if hash_name not in hash_names:
            hash_names.append(hash_name)
            
            listings = []
            last_listings_short_ids = []
            for page_listings in range(20000):
                listings_resp = skinport.search(730, hash_name, page_listings, lock=0)

                if len(listings_resp['items']) == 0:
                    break

                listings_short_ids = list(map(lambda entry: entry['shortId'], listings_resp['items']))
                if listings_short_ids == last_listings_short_ids:
                    break

                last_listings_short_ids = listings_short_ids
                
                for listing in listings_resp['items']:
                    price = listing['salePrice']
                    if len(listings) == 0 or listings[-1]['price'] != price:
                        listings.append({
                            'price': price,
                            'amount': 1 if listing['lock'] is None else 0
                        })
                    else:
                        listings[-1]['amount'] += 1 if listing['lock'] is None else 0
            
            items_info.append({
                'market_hash_name': hash_name,
                'skinport_link': item['market_page'],
                'item_listings': listings
            })
            print(f'Added info about {hash_name}')
            save_json(items_info, 'api/skinport/info/items_info.json')

if __name__ == "__main__":
    collect_info()