from ..lis_skins import Lis_Skins
from ....utils import save_json, open_json
import time


def collect_info():
    lis_skins = Lis_Skins()
    
    items_info = []
    for page in range(1, 20000):
        items = lis_skins.get_items_with_most_discount('csgo', page)
        items_info.extend(items)
        save_json(items_info, 'api/lis_skins/info/items_info.json')

if __name__ == "__main__":
    collect_info()