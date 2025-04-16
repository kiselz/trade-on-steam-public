"""
Buy items from buff163 to sell them on steam
"""
from ...steam.steam_api import SteamApi
from ...steam.enums import AppIds
from ..buff163 import Buff163
from ....utils import save_json
import traceback


YUAN_TO_RUB_RATE = 13.00


def auto_buy():
    buff = Buff163()
    steam = SteamApi()

    # TODO: get price tables asynchronously to save time
    buff_price_table = buff.get_price_table('csgo')
    steam_price_table = steam.get_price_table(AppIds.CSGO.value)

    rois = []

    try:
        for hash_name, buff_price in buff_price_table.items():
            if hash_name not in steam_price_table:
                continue

            steam_price = steam_price_table[hash_name]
            steam_price = SteamApi.get_seller_receive_price(steam_price)
            buff_price *= YUAN_TO_RUB_RATE

            roi = (steam_price - buff_price) / buff_price * 100
            
            rois.append({
                'roi': roi,
                'hash_name': hash_name,
                'steam_url': SteamApi.get_market_url(AppIds.CSGO.value, hash_name),
            })
            print(f'[{hash_name}] roi: {roi:.2f}')
    except Exception as e:
        traceback.print_exc()

    rois.sort(key=lambda entry: entry['roi'], reverse=True)
    save_json(rois, 'api/buff163/rois.json')
    print(f'saved rois to api/buff163/rois.json')


if __name__ == '__main__':
    auto_buy()
