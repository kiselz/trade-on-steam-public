from ..steam_api import SteamApi
from ..enums import AppIds
import time


# if count of items in the inventory is greater than this constant
# put all items on the sale
MAX_ITEMS_COUNT = 950

CHECKING_PAUSE_MINUTES = 10

# at which price put all items (in kopecks!)
LISTINGS_PRICE = 666666


def check_inventory_limit(app_id: AppIds):
    steam = SteamApi()

    while True:
        inventory = steam.get_user_inventory(app_id.value, 2)
        # print(f'inventory: {inventory}')
        items_count = 0
        for _, entry in inventory.items():
            if type(entry) is not dict:
                continue
            items_count += entry['amount']

        if items_count < MAX_ITEMS_COUNT:
            print(f'current items count = {items_count}, max items count = {MAX_ITEMS_COUNT}: no need to list all items')
            time.sleep(60 * CHECKING_PAUSE_MINUTES)
            continue

        print(f'Putting all items from {app_id.name.lower()} inventory on sale for {LISTINGS_PRICE}')
        for hash_name, entry in inventory.items():
            for id_ in entry['ids']:
                steam.sell_item(app_id.value, 2, id_, 1, LISTINGS_PRICE)

        time.sleep(60 * CHECKING_PAUSE_MINUTES)


if __name__ == "__main__":
    check_inventory_limit(AppIds.CSGO)
