from ....utils import open_json
from ..steam_auto_trader import SteamAutoTrader


ITEMS_TO_TRADE_PATH = 'api/steam/info/items_to_trade_v1.json'

if __name__ == '__main__':
    items_to_trade = open_json(ITEMS_TO_TRADE_PATH)

    trader = SteamAutoTrader('chatthong')
    trader.start_trading_specific_items(items_to_trade)
