"""
This script is used to put non-marketable all items into caskets.
"""
from ..csgo_inventory_manager import CsgoInventoryManager
from ..steam_api import SteamApi
from ..enums.enums import AppIds
from argparse import ArgumentParser


def put_non_marketable_items_into_caskets(nickname: str):
    inventory_manager = CsgoInventoryManager(nickname)
    steam_api = SteamApi(nickname)
    inventory = steam_api.get_user_inventory(AppIds.CSGO.value, 2, filter_options={'marketable': False})
    item_ids = []
    for hash_name in inventory:
        if hash_name == 'app_id' or hash_name == 'context_id':
            continue
        item_ids.extend(inventory[hash_name]['ids'])
    inventory_manager.put_items_into_caskets(item_ids)


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--nickname', default='chatthong', type=str)
    args = parser.parse_args()

    put_non_marketable_items_into_caskets(args.nickname)
