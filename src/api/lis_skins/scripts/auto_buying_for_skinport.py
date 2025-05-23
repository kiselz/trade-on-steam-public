"""
Buy "good" items for selling them on skinport market
"""
from api.skinport.skinport import Skinport
from ..lis_skins import Lis_Skins
from ...steam.enums import AppIds
from ....utils import save_json, open_json, get_last_modification_date
from ....googledocs.googledocs import update_trading_item


def auto_buy_good_items(app_id: AppIds, min_roi: float):
    good_items_filename = f'api/lis_skins/info/filtered_skinport_api_{app_id.name.lower()}_unlocked.json'
    modif_date = get_last_modification_date(f'src/{good_items_filename}')
    print(f'last modification date: {modif_date}')
    good_items_info = open_json(good_items_filename)

    lis_skins = Lis_Skins()
    total_buy_price = 0
    for hash_name, item_info in good_items_info.items():
        buy_count = max(1, int(item_info['skinport_volume'] / 30))
        curr_buy_count = 0
        for item_listing in item_info['item_listings']:
            if item_listing['roi'] < min_roi:
                continue

            curr_balance = lis_skins.get_balance()
            if curr_balance < item_listing['price']:
                print(f"Cant buy {hash_name} for {item_listing['price']}, current balance = {curr_balance}")
                continue

            lis_skins.buy_item(item_listing['id'])
            curr_buy_count += 1
            total_buy_price += item_listing['price']
            if curr_buy_count == buy_count:
                break

        avg_buy_price = total_buy_price / curr_buy_count
        min_sell_price = avg_buy_price * (1 + (min_roi / 100))
        lis_skins_url = Lis_Skins.get_market_url(hash_name, app_id)
        skinport_url = Skinport.get_market_url(AppIds.CSGO.name.lower(), hash_name)
        update_trading_item(hash_name, app_id, avg_buy_price, lis_skins_url, min_sell_price, skinport_url,
                            'lis_skins-skinport')
        print(f'[{hash_name}] bought this item {curr_buy_count}x')

    print(f'Total buy price: {total_buy_price}')



if __name__ == '__main__':
    auto_buy_good_items(AppIds.CSGO, 25)
