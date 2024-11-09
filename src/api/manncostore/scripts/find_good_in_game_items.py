from ..manncostore import Manncostore
from ...steam.steam_api import SteamApi
from ...steam.enums import AppIds
from ....utils import save_json


def find_good_in_game_items(app_id: AppIds, usd_to_rub_rate: float,
                            currency: str = 'RUB', min_roi: float = 0):

    manncostore = Manncostore()
    steam = SteamApi(refresh_cookies=False)

    in_game_items = steam.scrape_in_game_items(app_id, currency, remove_non_marketable=False)

    items_info = []
    bad_urls_items = []

    for in_game_item in in_game_items:
        hash_name = in_game_item['hash_name']
        item_id = in_game_item['item_id']
        price = in_game_item['price'] * 100

        mannco_url = Manncostore.get_market_url(app_id.value, hash_name)
        steam_buy_url = f'https://store.steampowered.com/buyitem/{app_id.value}/{item_id}/1'


        history = manncostore.get_item_sales(app_id.value, hash_name)
        if history is None:
            bad_urls_items.append({
                'hash_name': hash_name,
                'proposed_url': mannco_url,
            })
            continue

        last_month_history = manncostore.filter_history(history, 'month')
        last_month_avg_price = manncostore.get_avg_price(last_month_history) * usd_to_rub_rate
        last_month_avg_price = manncostore.get_price_with_fee(last_month_avg_price)
        
        if last_month_avg_price == 0:
            print(f'bad item {hash_name}: no sales happened last month')
            continue

        roi = (last_month_avg_price - price) / price * 100

        item_info = {
                'hash_name': hash_name,
                'manncostore_url': mannco_url,
                'steam_buy_url': steam_buy_url,
                'in_game_price': price,
                'mannco_last_month_avg_price': last_month_avg_price,
                'roi': roi,
        }
        if roi >= min_roi:
            print(f'good item {hash_name}: in game price = {price:.2f}, last month avg price = {last_month_avg_price:.2f}, roi = {roi:.2f}')
            items_info.append(item_info)
        else:
            print(f'bad item {hash_name}: roi = {roi:.2f}')
    
    print(f'done, saving data to api/manncostore/info/{app_id.name}_good_in_game_items.json')
    save_json(items_info, f'api/manncostore/info/{app_id.name}_good_in_game_items.json')
    save_json(bad_urls_items, f'api/manncostore/info/{app_id.name}_bad_urls.json')


if __name__ == "__main__":
    find_good_in_game_items(AppIds.TF2, 90)
