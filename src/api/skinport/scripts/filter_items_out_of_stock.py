from typing import Callable
from ...steam.enums.enums import AppIds
from ....utils import open_json, save_json


def filter_items_out_of_stock(app_id: AppIds, filter_func: Callable):
    app_id_int = app_id.value
    items = open_json(f'api/skinport/info/items_out_of_stock_{app_id_int}.json')
    items = list(filter(filter_func, items))
    save_json(items, f'api/skinport/info/filtered_items_out_of_stock_{app_id_int}.json')

if __name__ == '__main__':
    filter_func = lambda item: item['sales_last_90d'] >= 60 and \
                               item['suggested_price'] >= 0.1
    filter_items_out_of_stock(AppIds.CSGO, filter_func)
